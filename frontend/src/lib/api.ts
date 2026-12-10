import * as mock from './mockApi';
import { findCaseByNo } from '../data/cases';
import { mockFollowUp } from '../data/mockFollowUps';
import {
  ConsultationError,
  type ApiErrorBody,
  type ConsultationStreamHandlers,
} from './consultationError';
import type { ApiErrorCode, CaseDetail, Citation, ConsultationFlag, ConsultationRequest, FeedbackRequest, Statute, TrustBand } from '../types/api';

export { ConsultationError } from './consultationError';
export type {
  ApiErrorBody,
  ConsultationCitationsPayload,
  ConsultationStreamHandlers,
} from './consultationError';

// Real client for docs/api.md's two-step streaming flow:
//   POST /api/consultations (stream:true) -> 202 { consultation_id }
//   GET  /api/consultations/{id}/stream   -> SSE: token / citations / done / error
// Requests go to the same origin; Vite proxies /api to the backend in dev
// (vite.config.ts). Set USE_MOCK = true to run on the fake data in mockApi.ts
// without a backend; false calls the real backend.
const USE_MOCK = false;

const DEFAULT_MESSAGES: Record<ApiErrorCode, string> = {
  VALIDATION_ERROR: '입력하신 내용을 서버에서 처리하지 못했어요. 입력을 확인해주세요.',
  NOT_FOUND: '요청하신 정보를 찾을 수 없어요.',
  LLM_UNAVAILABLE: 'AI 모델 응답을 가져오는 데 실패했어요.',
  INTERNAL_ERROR: '서버에서 오류가 발생했어요. 잠시 후 다시 시도해주세요.',
};

function codeFromStatus(status: number): ApiErrorCode {
  if (status === 400 || status === 422) return 'VALIDATION_ERROR';
  if (status === 404) return 'NOT_FOUND';
  if (status === 502) return 'LLM_UNAVAILABLE';
  return 'INTERNAL_ERROR';
}

// The contract's error shape is { error: { code, message, detail } }, but the
// backend may still answer with FastAPI's default { detail } (string or, for
// 422, an array) — accept both so the UI works either way.
async function toApiError(res: Response): Promise<ApiErrorBody> {
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    // non-JSON body — fall through to status-based defaults
  }

  const contract = (body as { error?: Partial<ApiErrorBody> } | null)?.error;
  if (contract && typeof contract.code === 'string') {
    const code = contract.code as ApiErrorCode;
    return { code, message: contract.message ?? DEFAULT_MESSAGES[code] ?? DEFAULT_MESSAGES.INTERNAL_ERROR, detail: contract.detail ?? null };
  }

  const code = codeFromStatus(res.status);
  const detail = (body as { detail?: unknown } | null)?.detail ?? null;
  return { code, message: DEFAULT_MESSAGES[code], detail };
}

async function realInitiateConsultation(request: ConsultationRequest): Promise<{ consultationId: string }> {
  let res: Response;
  try {
    res = await fetch('/api/consultations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...request, stream: true }),
    });
  } catch {
    throw new ConsultationError({
      code: 'INTERNAL_ERROR',
      message: '서버에 연결하지 못했어요. 잠시 후 다시 시도해주세요.',
      detail: null,
    });
  }

  if (res.status !== 202) throw new ConsultationError(await toApiError(res));

  const body = (await res.json()) as { consultation_id: string };
  return { consultationId: body.consultation_id };
}

function parseData<T>(e: Event): T {
  return JSON.parse((e as MessageEvent<string>).data) as T;
}

function realStreamConsultationTokens(
  consultationId: string,
  _request: ConsultationRequest,
  handlers: ConsultationStreamHandlers,
): () => void {
  let source: EventSource | null = null;
  let finished = false;

  const fail = (error: ApiErrorBody) => {
    if (finished) return;
    finished = true;
    source?.close();
    handlers.onError(error);
  };

  // Open on the next tick: the backend lets a stream id be consumed only once,
  // and React StrictMode mounts, unmounts and re-mounts effects immediately in
  // dev. Deferring means the first (discarded) mount's cleanup cancels the timer
  // before it ever connects, so only the real mount spends the id.
  const timer = setTimeout(() => {
    source = new EventSource(`/api/consultations/${consultationId}/stream`);

    source.addEventListener('token', (e) => handlers.onToken(parseData<{ text: string }>(e).text));
    source.addEventListener('citations', (e) => handlers.onCitations(parseData(e)));
    source.addEventListener('done', (e) => {
      finished = true;
      source?.close(); // stop EventSource from auto-reconnecting after the server closes
      handlers.onDone(parseData<{ consultation_id: string }>(e).consultation_id);
    });

    // Named `error` events from the server carry { code, message } in `data`;
    // a dropped/refused connection fires the same event type with no data.
    source.addEventListener('error', (e) => {
      if (finished) return;
      let code: ApiErrorCode = 'INTERNAL_ERROR';
      let message = '답변을 받아오는 중 연결이 끊겼어요. 다시 시도해주세요.';
      if (e instanceof MessageEvent && typeof e.data === 'string') {
        try {
          const payload = JSON.parse(e.data) as { code?: ApiErrorCode; message?: string };
          code = payload.code ?? code;
          message = payload.message ?? DEFAULT_MESSAGES[code];
        } catch {
          // malformed error payload — keep the generic message
        }
      }
      fail({ code, message, detail: null });
    });
  }, 0);

  return () => {
    finished = true;
    clearTimeout(timer);
    source?.close();
  };
}

export interface FollowUpTurn {
  role: 'user' | 'ai';
  text: string;
}

export interface FollowUpResponse {
  answer: string;
  citations: Citation[];
  trust_score: number;
  trust_band: TrustBand;
  flags: ConsultationFlag[];
  retrieved_count: number;
  /** 이어서 물어볼 만한 질문 (서버가 주면 답변 아래 칩으로 보여준다) */
  suggestions?: string[];
}

// POST /api/consultations/{id}/messages: 후속 질문. 첫 답변과 같은 Citation Gate 를 거쳐 인용이 검증돼 온다.
// history 는 이번 질문 이전의 후속 대화(서버는 대화를 저장하지 않으므로 프론트가 보낸다).
export async function sendFollowUp(
  consultationId: string,
  message: string,
  history: FollowUpTurn[],
): Promise<FollowUpResponse> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 900));
    return mockFollowUp(message);
  }
  let res: Response;
  try {
    res = await fetch(`/api/consultations/${consultationId}/messages`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, history }),
    });
  } catch {
    throw new ConsultationError({
      code: 'INTERNAL_ERROR',
      message: '서버에 연결하지 못했어요. 잠시 후 다시 시도해주세요.',
      detail: null,
    });
  }
  if (!res.ok) throw new ConsultationError(await toApiError(res));
  return (await res.json()) as FollowUpResponse;
}

// POST /api/consultations/{id}/feedback: 답변 별점(1~5)·의견·환각 제보. 성공하면 204 (본문 없음).
export async function sendFeedback(consultationId: string, feedback: FeedbackRequest): Promise<void> {
  if (USE_MOCK) return;
  let res: Response;
  try {
    res = await fetch(`/api/consultations/${consultationId}/feedback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(feedback),
    });
  } catch {
    throw new ConsultationError({
      code: 'INTERNAL_ERROR',
      message: '서버에 연결하지 못했어요. 잠시 후 다시 시도해주세요.',
      detail: null,
    });
  }
  if (!res.ok) throw new ConsultationError(await toApiError(res));
}

// GET /api/cases/{case_no}: 판례 원문. 없으면(404) 또는 실패하면 null.
// 합쳐진 사건번호('93가합2387, 25779')도 조회되도록, 호출하는 쪽에서 DB의 실제 case_no를 넘긴다.
async function realFetchCase(caseNo: string): Promise<CaseDetail | null> {
  try {
    const res = await fetch(`/api/cases/${encodeURIComponent(caseNo)}`);
    if (!res.ok) return null;
    return (await res.json()) as CaseDetail;
  } catch {
    return null;
  }
}

export const fetchCase: (caseNo: string) => Promise<CaseDetail | null> = USE_MOCK
  ? async (caseNo) => findCaseByNo(caseNo) ?? null
  : realFetchCase;

// GET /api/statutes/{ref_key}: 법령 조문 원문. 적재하지 않은 조문(404)이거나 실패하면 null.
export async function fetchStatute(refKey: string): Promise<Statute | null> {
  try {
    const res = await fetch(`/api/statutes/${encodeURIComponent(refKey)}`);
    if (!res.ok) return null;
    return (await res.json()) as Statute;
  } catch {
    return null;
  }
}

export const initiateConsultation = USE_MOCK ? mock.initiateConsultation : realInitiateConsultation;
export const streamConsultationTokens = USE_MOCK ? mock.streamConsultationTokens : realStreamConsultationTokens;
