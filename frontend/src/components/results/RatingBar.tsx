import { useState } from 'react';
import { sendFeedback } from '../../lib/api';
import type { FeedbackRating } from '../../types/api';
import styles from './RatingBar.module.css';

const RATING_LABELS: Record<FeedbackRating, string> = {
  1: '많이 아쉬워요',
  2: '아쉬워요',
  3: '보통이에요',
  4: '도움이 됐어요',
  5: '아주 도움이 됐어요',
};

const STARS: FeedbackRating[] = [1, 2, 3, 4, 5];

type Status = 'idle' | 'sending' | 'done' | 'error';

/** 답변 별점(1~5). 별을 고르면 의견·환각 제보를 선택적으로 적어 함께 보낸다. */
export default function RatingBar({ consultationId }: { consultationId: string }) {
  const [rating, setRating] = useState<FeedbackRating | null>(null);
  const [hover, setHover] = useState<FeedbackRating | null>(null);
  const [reason, setReason] = useState('');
  const [isHallucination, setIsHallucination] = useState(false);
  const [status, setStatus] = useState<Status>('idle');

  const locked = status === 'done' || status === 'sending';
  const shown = hover ?? rating ?? 0;

  const submit = async () => {
    if (rating === null || locked) return;
    setStatus('sending');
    try {
      await sendFeedback(consultationId, { rating, reason: reason.trim(), is_hallucination: isHallucination });
      setStatus('done');
    } catch {
      setStatus('error');
    }
  };

  return (
    <div className={styles.rating}>
      <div className={styles.head}>
        <span className={styles.title}>이 답변은 도움이 되었나요?</span>
        <div
          className={styles.stars}
          role="radiogroup"
          aria-label="답변 별점"
          onMouseLeave={() => setHover(null)}
        >
          {STARS.map((n) => (
            <button
              key={n}
              type="button"
              role="radio"
              aria-checked={rating === n}
              aria-label={`${n}점 · ${RATING_LABELS[n]}`}
              disabled={locked}
              className={`${styles.star} ${n <= shown ? styles.on : ''}`}
              onMouseEnter={() => !locked && setHover(n)}
              onFocus={() => !locked && setHover(n)}
              onBlur={() => setHover(null)}
              onClick={() => {
                setRating(n);
                if (status === 'error') setStatus('idle');
              }}
            >
              ★
            </button>
          ))}
        </div>
        {shown > 0 && <span className={styles.caption}>{RATING_LABELS[shown as FeedbackRating]}</span>}
      </div>

      {rating !== null && status !== 'done' && (
        <div className={styles.form}>
          <textarea
            className={styles.reason}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="아쉬웠던 점이나 의견을 남겨 주세요 (선택)"
            maxLength={500}
            disabled={locked}
          />
          <label className={styles.check}>
            <input
              type="checkbox"
              checked={isHallucination}
              onChange={(e) => setIsHallucination(e.target.checked)}
              disabled={locked}
            />
            존재하지 않거나 상황과 맞지 않는 판례가 있었어요
          </label>
          <div className={styles.actions}>
            {status === 'error' && <span className={styles.error}>전송하지 못했어요. 잠시 후 다시 시도해 주세요.</span>}
            <button type="button" className={styles.send} onClick={submit} disabled={locked}>
              {status === 'sending' ? '보내는 중…' : '보내기'}
            </button>
          </div>
        </div>
      )}

      {status === 'done' && (
        <p className={styles.thanks}>의견을 보내 주셔서 감사해요. 더 정확한 답변을 만드는 데 쓸게요.</p>
      )}
    </div>
  );
}
