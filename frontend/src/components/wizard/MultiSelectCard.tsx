import type { WizardOption } from '../../data/wizardOptions';
import styles from './QuestionCard.module.css';

interface MultiSelectCardProps {
  eyebrow: string;
  question: string;
  hint?: string;
  options: WizardOption<string>[];
  selected: string[];
  onToggle: (value: string) => void;
}

/** 여러 개를 고를 수 있는 질문. 자동으로 넘어가지 않고 '다음'으로 확정한다. */
export default function MultiSelectCard({ eyebrow, question, hint, options, selected, onToggle }: MultiSelectCardProps) {
  return (
    <div className={styles.root}>
      <div className={styles.eyebrow}>{eyebrow}</div>
      <h2 className={styles.question}>{question}</h2>
      {hint && <p className={styles.noteLabel}>{hint}</p>}
      <div className={styles.scroll}>
      <div className={`${styles.options} ${options.length > 6 ? styles.dense : ''}`}>
        {options.map((opt, i) => {
          const on = selected.includes(opt.value);
          return (
            <button
              key={opt.value}
              type="button"
              aria-pressed={on}
              className={`${styles.opt} ${on ? styles.selected : ''}`}
              onClick={() => onToggle(opt.value)}
            >
              <span className={styles.optNum}>{String(i + 1).padStart(2, '0')}</span>
              <span className={styles.optLabel}>{opt.label}</span>
            </button>
          );
        })}
      </div>
      </div>
    </div>
  );
}
