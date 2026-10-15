import type { CaseDetail, Citation } from '../../types/api';
import CaseRow from './CaseRow';
import styles from './CaseList.module.css';

interface CaseListProps {
  citations: Citation[];
  /** ref_no 별 판례 원문. 아직 못 가져온 판례는 없다. */
  caseDetails?: Record<string, CaseDetail>;
  onSelect: (citation: Citation) => void;
  /** True while the citations are still being verified — not yet known to be empty. */
  loading?: boolean;
}

export default function CaseList({ citations, caseDetails = {}, onSelect, loading = false }: CaseListProps) {
  const seen = new Set<string>();
  const courtCitations = citations.filter((c) => {
    if (c.ref_type !== 'court_case') return false;
    if (seen.has(c.ref_no)) return false;
    seen.add(c.ref_no);
    return true;
  });

  return (
    <div className={styles.panel}>
      <div className={styles.panelHead}>
        <h2>관련 판례</h2>
        <div className={styles.count}>{loading ? '검색 중...' : `유사 사건 ${courtCitations.length}건`}</div>
      </div>
      <div className={styles.list}>
        {loading ? (
          <div className={styles.empty}>
            <p>관련 판례를 찾는 중이에요...</p>
          </div>
        ) : courtCitations.length === 0 ? (
          <div className={styles.empty}>
            <p>관련 판례를 찾지 못했어요.</p>
            <p className={styles.emptySub}>
              입력하신 상황을 조금 더 구체적으로 설명해주시면 더 정확한 판례를 찾는 데 도움이 돼요.
            </p>
          </div>
        ) : (
          courtCitations.map((citation) => (
            <CaseRow
              key={citation.ref_no}
              citation={citation}
              caseDetail={caseDetails[citation.ref_no]}
              onClick={() => onSelect(citation)}
            />
          ))
        )}
      </div>
    </div>
  );
}
