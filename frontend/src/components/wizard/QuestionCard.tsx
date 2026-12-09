import { useEffect, useState } from 'react';
import type { WizardOption } from '../../data/wizardOptions';
import styles from './QuestionCard.module.css';

interface QuestionCardProps {
  eyebrow: string;
  question: string;
  options: WizardOption<string>[];
  selected: string | undefined;
  onSelect: (value: string) => void;
  /** Called only when a preset option is clicked (not when typing a custom note). */
  onChoose?: () => void;
  notePlaceholder?: string;
}

export default function QuestionCard({
  eyebrow,
  question,
  options,
  selected,
  onSelect,
  onChoose,
  notePlaceholder,
}: QuestionCardProps) {
  const isCustom = selected !== undefined && !options.some((o) => o.value === selected);
  const dense = options.length > 6;

  // 모바일: 큰 입력칸 대신 선택지 맨 끝에 '직접 입력할게요'를 두고, 누르면 입력칸을 연다.
  const [isMobile, setIsMobile] = useState(
    () => typeof window !== 'undefined' && window.matchMedia('(max-width: 640px)').matches,
  );
  useEffect(() => {
    const mq = window.matchMedia('(max-width: 640px)');
    const onChange = (e: MediaQueryListEvent) => setIsMobile(e.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  const [customOpen, setCustomOpen] = useState(isCustom);
  const customActive = customOpen || isCustom;

  return (
    <div className={styles.root}>
      <div className={styles.eyebrow}>{eyebrow}</div>
      <h2 className={styles.question}>{question}</h2>
      <div className={styles.scroll}>
      <div className={`${styles.options} ${dense ? styles.dense : ''}`}>
        {options.map((opt, i) => (
          <button
            key={opt.value}
            type="button"
            className={`${styles.opt} ${selected === opt.value ? styles.selected : ''}`}
            onClick={() => {
              setCustomOpen(false);
              onSelect(opt.value);
              onChoose?.();
            }}
          >
            <span className={styles.optNum}>{String(i + 1).padStart(2, '0')}</span>
            <span className={styles.optLabel}>
              {opt.label}
            </span>
          </button>
        ))}
        {isMobile && (
          <button
            type="button"
            className={`${styles.opt} ${customActive ? styles.selected : ''}`}
            onClick={() => {
              setCustomOpen(true);
              if (!isCustom) onSelect('');
            }}
          >
            <span className={styles.optNum}>{String(options.length + 1).padStart(2, '0')}</span>
            <span className={styles.optLabel}>직접 입력할게요</span>
          </button>
        )}
      </div>
      {isMobile && customActive && (
        <textarea
          className={`${styles.noteTextarea} ${styles.noteTextareaActive}`}
          style={{ marginTop: 'var(--space-sm)', minHeight: 64 }}
          value={isCustom ? selected : ''}
          onChange={(e) => onSelect(e.target.value)}
          placeholder={notePlaceholder ?? '예) 선택지에 없는 상황을 적어주세요'}
          autoFocus
        />
      )}
      </div>
      {!isMobile && (
        <div className={styles.note}>
          <label className={styles.noteLabel} htmlFor={`note-${eyebrow}`}>
            해당하는 선택지가 없나요? 자유롭게 적어주세요
          </label>
          <textarea
            id={`note-${eyebrow}`}
            className={`${styles.noteTextarea} ${isCustom ? styles.noteTextareaActive : ''}`}
            value={isCustom ? selected : ''}
            onChange={(e) => onSelect(e.target.value)}
            placeholder={notePlaceholder ?? '예) 선택지에 없는 상황을 적어주세요'}
          />
        </div>
      )}
    </div>
  );
}
