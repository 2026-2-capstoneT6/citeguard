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
      </div>
      </div>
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
    </div>
  );
}
