import ReactMarkdown from 'react-markdown';
import type { CaseDetail, Citation, Statute } from '../../types/api';
import { consistencyLabel, verificationLabel } from '../../lib/labels';
import { VerifyBox } from './VerifyBadge';
import styles from './CaseDrawer.module.css';

interface CaseDrawerProps {
  citation: Citation | null;
  caseDetail?: CaseDetail;
  statute?: Statute;
  checkedAt: string;
  onClose: () => void;
}

export default function CaseDrawer({ citation, caseDetail, statute, checkedAt, onClose }: CaseDrawerProps) {
  const open = citation !== null;
  const title = caseDetail?.title ?? (statute ? `${statute.law_name} ${statute.article_no}` : citation?.raw);

  return (
    <>
      <div className={`${styles.overlay} ${open ? styles.open : ''}`} onClick={onClose} />
      <div className={`${styles.drawer} ${open ? styles.open : ''}`}>
        {citation && (
          <>
            <div className={styles.head}>
              <div>
                <div className={styles.caseNo}>{citation.ref_no}</div>
                <h3>{title}</h3>
              </div>
              <button type="button" className={styles.close} onClick={onClose} aria-label="닫기">
                ✕
              </button>
            </div>

            <div className={styles.body}>
              <section className={styles.section}>
                <h4>출처 확인</h4>
                <VerifyBox citation={citation} />
                <div className={styles.rows}>
                  <div className={styles.row}>
                    <span>① 실존 검증</span>
                    <b>{verificationLabel[citation.verification]}</b>
                  </div>
                  <div className={styles.row}>
                    <span>② 정합성 검증</span>
                    <b>
                      {consistencyLabel[citation.consistency]}
                      {citation.consistency_score !== null && ` (${citation.consistency_score.toFixed(2)})`}
                    </b>
                  </div>
                  <div className={styles.row}>
                    <span>③ 문맥 일치</span>
                    <b>{citation.in_context ? '일치' : '불일치'}</b>
                  </div>
                  <div className={styles.row}>
                    <span>확인 시각</span>
                    <b>{new Date(checkedAt).toLocaleString('ko-KR')}</b>
                  </div>
                </div>
              </section>

              <section className={styles.section}>
                <h4>인용된 원문</h4>
                <p className={styles.raw}>{citation.raw}</p>
                {citation.claim_text && <p className={styles.claim}>"{citation.claim_text}"</p>}
              </section>

              {caseDetail && (
                <>
                  <section className={styles.section}>
                    <h4>사건 개요</h4>
                    <p>
                      {caseDetail.court} · {caseDetail.decided_at} · {caseDetail.case_type} {caseDetail.instance}
                    </p>
                  </section>
                  <section className={styles.section}>
                    <h4>판시사항</h4>
                    <ReactMarkdown>{caseDetail.holding}</ReactMarkdown>
                  </section>
                  <section className={styles.section}>
                    <h4>판결요지</h4>
                    <ReactMarkdown>{caseDetail.summary}</ReactMarkdown>
                  </section>
                  <section className={styles.section}>
                    <h4>관련 법령</h4>
                    <p>{caseDetail.referenced}</p>
                  </section>
                  <section className={styles.section}>
                    <h4>전문</h4>
                    {caseDetail.full_text ? (
                      <ReactMarkdown>{caseDetail.full_text}</ReactMarkdown>
                    ) : (
                      <p>전문은 아직 제공되지 않아요.</p>
                    )}
                  </section>
                  {caseDetail.source_url && (
                    <a className={styles.sourceLink} href={caseDetail.source_url} target="_blank" rel="noreferrer">
                      원문 보기 ↗
                    </a>
                  )}
                </>
              )}

              {statute && (
                <>
                  <section className={styles.section}>
                    <h4>조문 개요</h4>
                    <p>
                      {statute.law_name} {statute.article_no} {statute.paragraph_no} · 시행일 {statute.effective_date}
                    </p>
                  </section>
                  <section className={styles.section}>
                    <h4>조문 내용</h4>
                    <ReactMarkdown>{statute.content}</ReactMarkdown>
                  </section>
                  {statute.source_url && (
                    <a className={styles.sourceLink} href={statute.source_url} target="_blank" rel="noreferrer">
                      원문 보기 ↗
                    </a>
                  )}
                </>
              )}

              {!caseDetail && !statute && (
                <section className={styles.section}>
                  <h4>사건 정보</h4>
                  <p>공공 법률 데이터베이스에서 이 인용을 확인할 수 없어요. AI가 존재하지 않는 판례나 조문을 지어냈을 가능성이 있어요.</p>
                </section>
              )}
            </div>
          </>
        )}
      </div>
    </>
  );
}
