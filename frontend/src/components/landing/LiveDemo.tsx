import { useEffect, useMemo, useRef, useState } from 'react';
import ChatPanel from '../results/ChatPanel';
import { mockConsultationResponse } from '../../data/consultationResponse';
import type { ConsultationResponse } from '../../types/api';
import styles from './LiveDemo.module.css';

// Shortened for the landing-page demo — the full mock answer (used on the real
// results page) is too long to type out in a scroll-triggered preview.
const FULL_ANSWER =
  '입력하신 내용을 종합하면, 신호가 있는 교차로에서 직진 중이던 귀하의 차량과 좌회전하던 상대 차량이 충돌한 사고로 보여요. 이런 유형의 사고는 신호 및 진행방향에 따라 과실비율이 크게 달라지는 경향이 있어요.\n\n' +
  '유사한 사고 유형에서는 대법원 2021다12345 판결과 같이 신호를 위반한 차량에 90% 이상의 과실이 인정된 사례가 많습니다.\n\n' +
  '다만 정확한 비율은 블랙박스 등 증거에 따라 달라질 수 있고, 관련 조문인 도로교통법 제19조도 안전거리 확보 의무를 별도로 규정하고 있으니 함께 참고해보세요.';

const DEMO_CITATIONS = mockConsultationResponse.citations.filter((c) =>
  ['2021다12345', '도로교통법제19조'].includes(c.ref_no),
);

const TYPE_SPEED_MS = 14;
const REVEAL_DELAY_MS = 300;

function noop() {}

export default function LiveDemo() {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [runId, setRunId] = useState(0);
  const [charCount, setCharCount] = useState(0);
  const [revealed, setRevealed] = useState(false);

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setRunId((id) => id + 1);
        }
      },
      { threshold: 0.35 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    if (runId === 0) return;
    setCharCount(0);
    setRevealed(false);
    let i = 0;
    const timer = setInterval(() => {
      i += 1;
      setCharCount(i);
      if (i >= FULL_ANSWER.length) {
        clearInterval(timer);
        setTimeout(() => setRevealed(true), REVEAL_DELAY_MS);
      }
    }, TYPE_SPEED_MS);
    return () => clearInterval(timer);
  }, [runId]);

  const response: ConsultationResponse = useMemo(
    () => ({
      ...mockConsultationResponse,
      answer: FULL_ANSWER.slice(0, charCount),
      citations: revealed ? DEMO_CITATIONS : [],
      flags: revealed ? mockConsultationResponse.flags : [],
      disclaimer: revealed ? mockConsultationResponse.disclaimer : '',
    }),
    [charCount, revealed],
  );

  return (
    <div ref={wrapRef} className={styles.window}>
      <div className={styles.titlebar}>
        <span className={`${styles.dot} ${styles.dotRed}`} />
        <span className={`${styles.dot} ${styles.dotYellow}`} />
        <span className={`${styles.dot} ${styles.dotGreen}`} />
        <span className={styles.titlebarLabel}>CiteGuard — AI 법률 상담</span>
      </div>
      <div className={styles.body}>
        <ChatPanel response={response} onCitationClick={noop} />
      </div>
    </div>
  );
}
