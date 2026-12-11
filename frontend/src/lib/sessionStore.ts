// 지난 상담을 이 브라우저(localStorage)에 저장해 두고 사이드바 '상담 내역'에서 다시 연다.
// 서버로는 보내지 않는다. 저장소를 못 쓰는 환경(시크릿 창 등)에서는 조용히 아무것도 하지 않는다.
import type { WizardAnswers } from '../context/WizardContext';
import type { Citation, ConsultationResponse } from '../types/api';
import { describeAnswers } from './describeAnswer';

const KEY = 'citeguard-sessions-v1';
/** 이 개수를 넘으면 오래된 상담부터 지운다. */
const MAX_SESSIONS = 20;

/** 추가 질문·답변 한 줄 (ChatPanel 의 말 한 덩이와 같은 모양) */
export interface SavedMessage {
  id: string;
  role: 'user' | 'ai';
  text: string;
  time: string;
  citations?: Citation[];
  suggestions?: string[];
  avatar?: string;
}

export interface SavedSession {
  /** 서버가 준 상담 번호 */
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  answers: WizardAnswers;
  /** 처음 답변 */
  answer: string;
  /** 처음 답변 + 추가 질문에서 나온 인용 전체 (번호 순서) */
  citations: Citation[];
  /** 처음 답변의 인용 */
  baseCitations: Citation[];
  trust_score: number;
  trust_band: ConsultationResponse['trust_band'];
  flags: ConsultationResponse['flags'];
  followUps: SavedMessage[];
  followSets: { question: string; answer: string; citations: Citation[] }[];
}

/** 상담 제목: 도로 형태 · 사고 유형 (괄호 설명은 뺀다) */
export function sessionTitleOf(answers: WizardAnswers): string {
  // 채팅으로 바로 시작한 상담은 적은 문장의 앞부분을 제목으로 쓴다.
  if (answers.direct) {
    const text = (answers.description ?? '').replace(/\s+/g, ' ').trim();
    return text.length > 18 ? `${text.slice(0, 18)}…` : text || '교통사고 상담';
  }
  const chips = describeAnswers(answers);
  const pick = (...keys: string[]) =>
    chips
      .find((c) => keys.includes(c.key))
      ?.text.replace(/\s*\(.*?\)/g, '')
      .trim();
  const parts = [pick('road_type', 'road_group'), pick('accident_type')].filter(Boolean);
  return parts.length > 0 ? parts.join(' · ') : '교통사고 상담';
}

/** 최근에 만든 상담이 위로 오게 돌려준다. */
export function loadSessions(): SavedSession[] {
  try {
    const raw = localStorage.getItem(KEY);
    const list: unknown = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(list)) return [];
    return (list as SavedSession[])
      .filter((s) => s && typeof s.id === 'string' && typeof s.answer === 'string' && s.answers)
      .sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1));
  } catch {
    return [];
  }
}

export function getSession(id: string): SavedSession | undefined {
  return loadSessions().find((s) => s.id === id);
}

function write(list: SavedSession[]) {
  try {
    localStorage.setItem(KEY, JSON.stringify(list.slice(0, MAX_SESSIONS)));
  } catch {
    /* 용량 초과·저장 불가: 저장만 건너뛴다 */
  }
}

/** 같은 상담 번호가 있으면 덮어쓴다(처음 만든 시각은 유지). */
export function saveSession(session: Omit<SavedSession, 'createdAt' | 'updatedAt'>) {
  const now = new Date().toISOString();
  const list = loadSessions();
  const prev = list.find((s) => s.id === session.id);
  const next: SavedSession = { ...session, createdAt: prev?.createdAt ?? now, updatedAt: now };
  write([next, ...list.filter((s) => s.id !== session.id)].sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1)));
}

export function deleteSession(id: string) {
  write(loadSessions().filter((s) => s.id !== id));
}
