import type { CaseDetail, Citation } from '../../types/api';
import { VerifyLabel } from './VerifyBadge';
import styles from './CaseRow.module.css';

interface CaseRowProps {
  citation: Citation;
  caseDetail?: CaseDetail;
  onClick: () => void;
}

export default function CaseRow({ citation, caseDetail, onClick }: CaseRowProps) {
  const sourceCourt = citation.source && 'court' in citation.source ? citation.source.court : undefined;

  return (
    <button type="button" className={styles.row} onClick={onClick}>
      <span className={styles.main}>
        <span className={styles.caseNo}>
          {citation.ref_no} · {caseDetail?.court || sourceCourt || '법원 미상'}
        </span>
        <span className={styles.title}>{caseDetail?.title ?? citation.raw}</span>
        <span className={styles.summary}>
          {caseDetail?.summary ?? '공공 법률 데이터베이스에서 이 판례 정보를 찾을 수 없어요.'}
        </span>
      </span>
      <VerifyLabel citation={citation} />
      <span className={styles.arrow}>›</span>
    </button>
  );
}
