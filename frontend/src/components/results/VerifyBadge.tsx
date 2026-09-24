import { citationGrade, type GradeKey } from '../../lib/citationGrade';
import type { Citation } from '../../types/api';
import styles from './VerifyBadge.module.css';

type GradeInput = Pick<Citation, 'verification' | 'consistency' | 'in_context'>;

const statusClass: Record<GradeKey, string> = {
  verified: styles.ok,
  partial: styles.neutral,
  contradict: styles.warn,
  halluc: styles.danger,
};

export function VerifyIcon({ citation }: { citation: GradeInput }) {
  const grade = citationGrade(citation);
  return (
    <span className={`${styles.icon} ${statusClass[grade.key]}`} title={`${grade.label} · ${grade.description}`}>
      {grade.icon}
    </span>
  );
}

export function VerifyChip({ citation, label }: { citation: GradeInput; label: string }) {
  const grade = citationGrade(citation);
  return (
    <span className={styles.chip}>
      <span className={styles.chipNo}>{label}</span>
      <span className={`${styles.icon} ${statusClass[grade.key]}`}>{grade.icon}</span>
    </span>
  );
}

export function VerifyBox({ citation }: { citation: GradeInput }) {
  const grade = citationGrade(citation);
  return (
    <div className={`${styles.box} ${statusClass[grade.key]}`}>
      <div className={styles.boxHead}>
        {grade.icon} {grade.label}
      </div>
      <p className={styles.boxSub}>{grade.description}</p>
    </div>
  );
}
