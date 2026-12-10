import type { ReactNode } from 'react';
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

// 결과 화면에서는 '검증 완료' / '부분 검증'만 보여준다. '인용 오류 의심'은 '부분 검증'으로 합쳐 표시한다.
// full 이면 4단계 등급을 그대로 쓴다(랜딩 페이지의 등급 설명용).
const PARTIAL_INPUT: GradeInput = { verification: 'verified_exists', consistency: 'neutral', in_context: true };
const displayGrade = (citation: GradeInput, full?: boolean) => {
  const grade = citationGrade(citation);
  return !full && grade.key === 'contradict' ? citationGrade(PARTIAL_INPUT) : grade;
};

export function VerifyLabel({ citation, full }: { citation: GradeInput; full?: boolean }) {
  const grade = displayGrade(citation, full);
  return (
    <span className={`${styles.label} ${statusClass[grade.key]}`} title={grade.description}>
      {grade.label}
    </span>
  );
}

export function VerifyChip({ citation, label, full }: { citation: GradeInput; label: string; full?: boolean }) {
  return (
    <span className={styles.chip}>
      <span className={styles.chipNo}>{label}</span>
      <VerifyLabel citation={citation} full={full} />
    </span>
  );
}

/** children 이 있으면 설명 문장 대신 그 내용을 박스 안에 보여준다. */
/** heading 을 주면 등급 대신 그 제목과 초록 상자를 쓴다(조문처럼 실존만 확인하는 인용용). */
export function VerifyBox({ citation, full, children, heading }: { citation: GradeInput; full?: boolean; children?: ReactNode; heading?: string }) {
  const base = displayGrade(citation, full);
  const grade = heading ? { ...base, key: 'verified' as GradeKey, icon: '✓', label: heading } : base;
  return (
    <div className={`${styles.box} ${statusClass[grade.key]}`}>
      <div className={styles.boxHead}>
        {grade.icon} {grade.label}
      </div>
      {children ?? <p className={styles.boxSub}>{grade.description}</p>}
    </div>
  );
}
