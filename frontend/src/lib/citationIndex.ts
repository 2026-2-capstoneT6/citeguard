import type { Citation } from '../types/api';

/** 판례 번호 칩(①②…)과 오른쪽 '관련 판례' 카드를 이어 주는 공용 규칙. */

const escapeRe = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** "도로교통법제19조" 와 "도로교통법 제19조" 를 같은 것으로 보는 느슨한 패턴. */
export const flexPattern = (ref: string) => [...ref].map(escapeRe).join('\\s*');

/** '관련 판례' 목록과 같은 순서·같은 중복 제거 규칙으로 판례만 추린다. */
export function uniqueCourtCases(citations: Citation[]): Citation[] {
  const seen = new Set<string>();
  return citations.filter((c) => {
    if (c.ref_type !== 'court_case' || seen.has(c.ref_no)) return false;
    seen.add(c.ref_no);
    return true;
  });
}

/** ref_no → 번호(1부터). 본문 칩과 오른쪽 카드가 항상 같은 번호를 쓰도록 한 곳에서 만든다. */
export function buildCaseNumbers(citations: Citation[]): Map<string, number> {
  return new Map(uniqueCourtCases(citations).map((c, i) => [c.ref_no, i + 1]));
}

/** 본문(마크다운 원문)에서 해당 사건번호가 몇 번 나오는지. */
export function countMentions(text: string, refNo: string): number {
  if (!text || !refNo) return 0;
  return (text.match(new RegExp(flexPattern(refNo), 'g')) ?? []).length;
}

const selectorFor = (refNo: string, answer?: number) =>
  `[data-chat-log] ${answer === undefined ? '' : `[data-answer="${answer}"] `}[data-cite-ref="${CSS.escape(refNo)}"]`;

/**
 * 본문에서 해당 판례가 인용된 곳으로 스크롤하고 잠깐 깜빡여 알려 준다.
 * answer: 0 = 처음 상담 답변, 1 이상 = n번째 추가 질문의 답변. 생략하면 어디서든 처음 나온 곳.
 */
export function jumpToCitation(refNo: string, answer?: number): boolean {
  const el =
    document.querySelector<HTMLElement>(selectorFor(refNo, answer)) ??
    document.querySelector<HTMLElement>(selectorFor(refNo));
  if (!el) return false;
  el.scrollIntoView({ behavior: 'smooth', block: 'center' });
  el.setAttribute('data-flash', 'true');
  window.setTimeout(() => el.removeAttribute('data-flash'), 1600);
  return true;
}
