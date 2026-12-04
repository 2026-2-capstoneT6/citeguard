import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { CoachStep } from '../../data/coachSteps';
import styles from './Coachmark.module.css';

interface CoachmarkProps {
  steps: CoachStep[];
  open: boolean;
  onClose: () => void;
}

const PAD = 6; // 스포트라이트가 대상보다 넓은 정도
const GAP = 12; // 말풍선과 대상 사이
const MARGIN = 12; // 말풍선과 화면 가장자리 사이
const TIP_W = 300;

const findTarget = (key: string) => document.querySelector<HTMLElement>(`[data-coach="${key}"]`);

/** 화면 요소를 하나씩 강조하며 사용법을 알려 주는 코치마크. */
export default function Coachmark({ steps, open, onClose }: CoachmarkProps) {
  const [idx, setIdx] = useState(0);
  const [rect, setRect] = useState<DOMRect | null>(null);
  const [active, setActive] = useState<CoachStep[]>([]);
  const nextRef = useRef<HTMLButtonElement>(null);
  const tipRef = useRef<HTMLDivElement>(null);
  const [tipH, setTipH] = useState(150);

  // 열릴 때, 지금 화면에 실제로 있는 대상만 단계로 쓴다.
  useLayoutEffect(() => {
    if (!open) return;
    setActive(steps.filter((s) => findTarget(s.target)));
    setIdx(0);
  }, [open, steps]);

  const step = active[idx];

  const measure = useCallback(() => {
    const el = step ? findTarget(step.target) : null;
    setRect(el ? el.getBoundingClientRect() : null);
  }, [step]);

  // 단계가 바뀌면 대상을 화면 안으로 가져온 뒤 위치를 잰다.
  useLayoutEffect(() => {
    if (!open || !step) return;
    findTarget(step.target)?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    measure();
    nextRef.current?.focus();
  }, [open, step, measure]);

  useLayoutEffect(() => {
    if (tipRef.current) setTipH(tipRef.current.offsetHeight);
  }, [idx, rect]);

  useEffect(() => {
    if (!open) return;
    window.addEventListener('resize', measure);
    window.addEventListener('scroll', measure, true);
    return () => {
      window.removeEventListener('resize', measure);
      window.removeEventListener('scroll', measure, true);
    };
  }, [open, measure]);

  const last = idx >= active.length - 1;
  const next = useCallback(() => (last ? onClose() : setIdx((i) => i + 1)), [last, onClose]);
  const prev = useCallback(() => setIdx((i) => Math.max(0, i - 1)), []);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      else if (e.key === 'ArrowRight') next();
      else if (e.key === 'ArrowLeft') prev();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose, next, prev]);

  if (!open || !step || !rect) return null;

  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const width = Math.min(TIP_W, vw - 2 * MARGIN);
  const spot = { top: rect.top - PAD, left: rect.left - PAD, width: rect.width + 2 * PAD, height: rect.height + 2 * PAD };

  // 말풍선: 아래 → 위 순으로 공간을 찾고, 대상이 너무 크면 대상 안쪽 위에 둔다.
  let top: number;
  const below = spot.top + spot.height + GAP;
  const above = spot.top - GAP - tipH;
  if (below + tipH <= vh - MARGIN) top = below;
  else if (above >= MARGIN) top = above;
  else top = Math.max(MARGIN, Math.min(spot.top + GAP * 2, vh - tipH - MARGIN));
  const left = Math.max(MARGIN, Math.min(spot.left, vw - width - MARGIN));

  return createPortal(
    <div className={styles.root}>
      <div className={styles.shield} onClick={onClose} />
      <div className={styles.spot} style={spot} aria-hidden="true" />
      <div
        ref={tipRef}
        className={styles.tip}
        style={{ top, left, width }}
        role="dialog"
        aria-modal="true"
        aria-label={`도움말 ${idx + 1}/${active.length}: ${step.title}`}
      >
        <div className={styles.step}>
          {idx + 1} / {active.length}
        </div>
        <div className={styles.title}>{step.title}</div>
        <p className={styles.text}>{step.text}</p>
        <div className={styles.actions}>
          <button type="button" className={styles.skip} onClick={onClose}>
            건너뛰기
          </button>
          <span className={styles.spacer} />
          {idx > 0 && (
            <button type="button" className={styles.prev} onClick={prev}>
              이전
            </button>
          )}
          <button ref={nextRef} type="button" className={styles.next} onClick={next}>
            {last ? '완료' : '다음'}
          </button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
