import ReactMarkdown from 'react-markdown';
import type { CaseDetail, Citation, Statute } from '../../types/api';
import { formatStatuteRef } from '../../lib/formatRefNo';
import { consistencyLabel, verificationLabel } from '../../lib/labels';
import { VerifyBox } from './VerifyBadge';
import styles from './CaseDrawer.module.css';

interface CaseDrawerProps {
  citation: Citation | null;
  caseDetail?: CaseDetail;
  statute?: Statute;
  checkedAt: string;
  onClose: () => void;
  /** 왼쪽 목록에 보여줄 판례들. 하나를 누르면 이 창이 그 판례로 바뀐다. */
  cases?: Citation[];
  caseDetails?: Record<string, CaseDetail>;
  onSelect?: (citation: Citation) => void;
}

export default function CaseDrawer({
  citation,
  caseDetail,
  statute,
  checkedAt,
  onClose,
  cases = [],
  caseDetails = {},
  onSelect,
}: CaseDrawerProps) {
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
                <div className={styles.caseNo}>
                  {citation.ref_type === 'statute' ? formatStatuteRef(citation.ref_no) : citation.ref_no}
                </div>
                <h3>{title}</h3>
              </div>
              <button type="button" className={styles.close} onClick={onClose} aria-label="닫기">
                ✕
              </button>
            </div>

            <div className={styles.content}>
            {cases.length > 0 && (
              <aside className={styles.sidebar} aria-label="다른 판례 보기">
                <div className={styles.sidebarTitle}>관련 판례</div>
                {cases.map((c) => {
                  const active = c.ref_type === citation.ref_type && c.ref_no === citation.ref_no;
                  return (
                    <button
                      key={c.ref_no}
                      type="button"
                      className={`${styles.caseItem} ${active ? styles.caseItemActive : ''}`}
                      aria-current={active ? 'true' : undefined}
                      onClick={() => onSelect?.(c)}
                    >
                      <span className={styles.caseItemNo}>{c.ref_no}</span>
                      <span className={styles.caseItemTitle}>{caseDetails[c.ref_no]?.title ?? c.raw}</span>
                    </button>
                  );
                })}
              </aside>
            )}

            <div className={styles.body}>
              <section className={styles.section}>
                <h4>출처 확인</h4>
                <VerifyBox citation={citation} />
                <div className={styles.rows}>
                  <div className={styles.row}>
                    <span>① 판례 실존 여부</span>
                    <b>{verificationLabel[citation.verification]}</b>
                  </div>
                  <div className={styles.row}>
                    <span>② 상담 내용과 판결 내용의 일치 여부</span>
                    <b>{consistencyLabel[citation.consistency]}</b>
                  </div>
                  <div className={styles.row}>
                    <span>③ 상담에 인용된 판례의 검색 자료 포함 여부</span>
                    <b>{citation.in_context ? '확인됨' : '확인되지 않음'}</b>
                  </div>
                  <div className={styles.row}>
                    <span>확인 시각</span>
                    <b>{new Date(checkedAt).toLocaleString('ko-KR')}</b>
                  </div>
                </div>
              </section>

              <section className={styles.section}>
                <h4>AI 상담에 인용된 원문 내용</h4>
                <p className={styles.raw}>{citation.raw}</p>
                {citation.claim_text && <p className={styles.claim}>"{citation.claim_text}"</p>}
              </section>

              {caseDetail && (
                <>
                  <section className={styles.section}>
                    <h4>사건 개요</h4>
                    <p>
                      {[caseDetail.court, caseDetail.decided_at, [caseDetail.case_type, caseDetail.instance].filter(Boolean).join(' ')]
                        .filter(Boolean)
                        .join(' · ')}
                    </p>
                  </section>
                  {caseDetail.holding && (
                    <section className={styles.section}>
                      <h4>판시사항</h4>
                      <ReactMarkdown>{caseDetail.holding}</ReactMarkdown>
                    </section>
                  )}
                  {caseDetail.summary && (
                    <section className={styles.section}>
                      <h4>판결요지</h4>
                      <ReactMarkdown>{caseDetail.summary}</ReactMarkdown>
                    </section>
                  )}
                  {!caseDetail.holding && !caseDetail.summary && (
                    <section className={styles.section}>
                      <h4>판시사항 · 판결요지</h4>
                      <p>이 판례는 판시사항과 판결요지가 따로 제공되지 않아요. 아래 원문에서 확인해주세요.</p>
                    </section>
                  )}
                  {caseDetail.referenced && (
                    <section className={styles.section}>
                      <h4>관련 법령</h4>
                      <p>{caseDetail.referenced}</p>
                    </section>
                  )}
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
                  <h4>{citation.ref_type === 'statute' ? '조문 정보' : '사건 정보'}</h4>
                  {citation.verification === 'not_found' ? (
                    <p>
                      공공 법률 데이터베이스에서 이 인용을 확인할 수 없어요. AI가 존재하지 않는 판례나 조문을 지어냈을
                      가능성이 있어요.
                    </p>
                  ) : citation.verification === 'unverifiable' ? (
                    <p>
                      저희가 수집한 판례 범위 밖이라 이 인용의 실재 여부를 확인하지 못했어요. 존재하지 않는다는 뜻은
                      아니에요. 사건번호로 직접 검색해 확인해보세요.
                    </p>
                  ) : citation.ref_type === 'statute' ? (
                    <p>
                      검색된 판례의 참조조문에 나온 조문이에요. 조문 원문은 아직 연결되지 않아서 법제처 국가법령정보센터에서
                      확인해주세요.
                    </p>
                  ) : (
                    <p>판례 원문을 불러오는 중이거나 불러오지 못했어요. 잠시 후 다시 열어보세요.</p>
                  )}
                </section>
              )}
            </div>
            </div>
          </>
        )}
      </div>
    </>
  );
}
