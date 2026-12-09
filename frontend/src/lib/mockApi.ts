import { mockConsultationResponse } from '../data/consultationResponse';
import type { ConsultationRequest } from '../types/api';
import { ConsultationError, type ConsultationStreamHandlers } from './consultationError';
import { newId } from './newId';

// Mirrors the real backend's two-step streaming flow (see its FastAPI source):
// POST /api/consultations with stream:true returns 202 + a bare consultation_id
// almost instantly (no generation happens yet), then GET
// /api/consultations/{id}/stream does the actual work and emits SSE events:
//   event: token      data: { text: "word " }   -- one per word, in order
//   event: citations  data: { citations, trust_score, trust_band, flags }
//   event: done       data: { consultation_id }
// No network call is made here — the free-text description doubles as a manual
// test trigger: "오류" simulates the handshake failing, "스트림오류" an SSE error
// mid-stream, "근거부족" a stream that completes with no usable citations.
// (Only used when VITE_USE_MOCK=true — see api.ts.)

export function initiateConsultation(request: ConsultationRequest): Promise<{ consultationId: string }> {
  return new Promise((resolve, reject) => {
    setTimeout(() => {
      if (request.description.includes('오류')) {
        reject(
          new ConsultationError({
            code: 'LLM_UNAVAILABLE',
            message: 'AI 모델 응답을 가져오는 데 실패했어요.',
            detail: null,
          }),
        );
        return;
      }
      resolve({ consultationId: newId() });
    }, 500);
  });
}

const TOKEN_INTERVAL_MS = 90;

export function streamConsultationTokens(
  consultationId: string,
  request: ConsultationRequest,
  handlers: ConsultationStreamHandlers,
): () => void {
  let cancelled = false;
  const timers: ReturnType<typeof setTimeout>[] = [];
  const schedule = (fn: () => void, delay: number) => {
    timers.push(
      setTimeout(() => {
        if (!cancelled) fn();
      }, delay),
    );
  };

  // Same tokenization as the backend: a word plus its trailing whitespace (incl. newlines),
  // so markdown paragraph/list breaks survive the stream.
  const words = mockConsultationResponse.answer.match(/\S+\s*/g) ?? [];
  words.forEach((word, i) => {
    schedule(() => handlers.onToken(word), TOKEN_INTERVAL_MS * (i + 1));
  });

  // "스트림오류" simulates the SSE `error` event arriving partway through the answer.
  if (request.description.includes('스트림오류')) {
    schedule(
      () => handlers.onError({ code: 'LLM_UNAVAILABLE', message: 'AI 모델 응답을 가져오는 데 실패했어요.', detail: null }),
      TOKEN_INTERVAL_MS * 6,
    );
    return () => {
      cancelled = true;
      timers.forEach(clearTimeout);
    };
  }

  const afterTokens = TOKEN_INTERVAL_MS * words.length + 200;
  const insufficientEvidence = request.description.includes('근거부족');

  schedule(() => {
    handlers.onCitations(
      insufficientEvidence
        ? { citations: [], trust_score: 0.1, trust_band: 'unverified', flags: ['insufficient_evidence'] }
        : {
            citations: mockConsultationResponse.citations,
            trust_score: mockConsultationResponse.trust_score,
            trust_band: mockConsultationResponse.trust_band,
            flags: mockConsultationResponse.flags,
          },
    );
  }, afterTokens);

  schedule(() => handlers.onDone(consultationId), afterTokens + 200);

  return () => {
    cancelled = true;
    timers.forEach(clearTimeout);
  };
}
