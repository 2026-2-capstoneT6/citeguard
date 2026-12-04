import styles from './QuestionCard.module.css';

interface YesNoCardProps {
  eyebrow: string;
  question: string;
  selected: boolean | undefined;
  onSelect: (value: boolean) => void;
  onChoose?: () => void;
}

export default function YesNoCard({ eyebrow, question, selected, onSelect, onChoose }: YesNoCardProps) {
  const options: { value: boolean; label: string }[] = [
    { value: true, label: '예' },
    { value: false, label: '아니오' },
  ];

  return (
    <div className={styles.root}>
      <div className={styles.eyebrow}>{eyebrow}</div>
      <h2 className={styles.question}>{question}</h2>
      <div className={`${styles.options} ${styles.dense}`}>
        {options.map((opt, i) => (
          <button
            key={String(opt.value)}
            type="button"
            className={`${styles.opt} ${selected === opt.value ? styles.selected : ''}`}
            onClick={() => {
              onSelect(opt.value);
              onChoose?.();
            }}
          >
            <span className={styles.optNum}>{String(i + 1).padStart(2, '0')}</span>
            <span className={styles.optLabel}>{opt.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
