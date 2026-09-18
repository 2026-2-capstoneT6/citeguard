import { findCaseByNo } from '../../data/cases';
import type { Citation } from '../../types/api';
import CaseRow from './CaseRow';
import styles from './CaseList.module.css';

interface CaseListProps {
  citations: Citation[];
  onSelect: (citation: Citation) => void;
}

export default function CaseList({ citations, onSelect }: CaseListProps) {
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
        <div className={styles.count}>유사 사건 {courtCitations.length}건</div>
      </div>
      <div className={styles.list}>
        {courtCitations.map((citation) => (
          <CaseRow
            key={citation.ref_no}
            citation={citation}
            caseDetail={findCaseByNo(citation.ref_no)}
            onClick={() => onSelect(citation)}
          />
        ))}
      </div>
    </div>
  );
}
