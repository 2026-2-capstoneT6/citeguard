import { useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import type { CaseDetail as CaseDetailData, Citation, Statute } from '../../types/api';
import { consistencyLabel, verificationLabel } from '../../lib/labels';
import { fetchStatute } from '../../lib/api';
import { VerifyBox } from './VerifyBadge';
import { MESSENGER_STYLE } from './messengerStyle';
import styles from './CaseDetail.module.css';

interface CaseDetailProps {
  citation: Citation;
  caseDetail?: CaseDetailData;
  statute?: Statute;
  /** 본문에서 이 판례가 인용된 곳으로 이동 (본문에 없으면 undefined) */
  onJump?: () => void;
}

/** 새 창으로 이동한다는 뜻의 아이콘 */
function ExternalIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M14 4h6v6" />
      <path d="M20 4l-9 9" />
      <path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />
    </svg>
  );
}

/** '관련 판례' 패널 안의 판례 상세. 검증 배지 → 인용 원문 → 판례 설명 순으로 한 줄로 쭉 스크롤한다. */
export default function CaseDetail({ citation, caseDetail, statute: statuteProp, onJump }: CaseDetailProps) {
  // 조문 인용이면 조문 원문을 서버에서 가져온다 (판례 원문은 부모가 넘겨준다).
  const isStatute = citation.ref_type === 'statute';
  const [fetched, setFetched] = useState<Statute | null>(null);
  useEffect(() => {
    if (!isStatute || statuteProp) return;
    let alive = true;
    fetchStatute(citation.ref_no).then((s) => {
      if (alive) setFetched(s);
    });
    return () => {
      alive = false;
    };
  }, [isStatute, statuteProp, citation.ref_no]);
  const statute = statuteProp ?? fetched ?? undefined;
  const statuteOk = isStatute && citation.verification === 'verified_exists';

  // 다른 판례로 바뀌면 본문을 맨 위로 되돌린다.
  const bodyRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    bodyRef.current?.scrollTo({ top: 0 });
  }, [citation.ref_type, citation.ref_no]);

  return (
    <div className={`${styles.body} ${MESSENGER_STYLE ? styles.messenger : ''}`} ref={bodyRef}>
      {/* 검증 배지: 실존 여부와 내용 일치 여부를 배지 안에서 바로 보여준다 */}
      <VerifyBox citation={citation} heading={statuteOk ? '조문 확인' : undefined}>
        <div className={styles.rows}>
          <div className={styles.row}>
            <span>{isStatute ? '① 조문 실존 여부' : '① 판례 실존 여부'}</span>
            <b>{verificationLabel[citation.verification]}</b>
          </div>
          {isStatute ? (
            <div className={styles.row}>
              <span>② 조문 원문</span>
              <b>{statute ? '아래에 표시' : '불러오는 중'}</b>
            </div>
          ) : (
            <div className={styles.row}>
              <span>② 상담 내용과 판결 내용의 일치 여부</span>
              <b>{consistencyLabel[citation.consistency === 'contradiction' ? 'neutral' : citation.consistency]}</b>
            </div>
          )}
        </div>
      </VerifyBox>

      <section className={styles.section}>
        <h4>AI 상담에 인용된 원문 내용</h4>
        <p className={styles.raw}>{citation.raw}</p>
        {/* 인용된 문장을 누르면 왼쪽 답변에서 이 판례가 인용된 위치로 이동한다 */}
        {citation.claim_text &&
          (onJump ? (
            <button
              type="button"
              className={`${styles.claim} ${styles.quoteBtn}`}
              onClick={onJump}
              title="누르면 답변에서 인용된 위치로 이동해요"
            >
              <span className={styles.quoteBody}>
                <span className={styles.quoteText}>{citation.claim_text}</span>
                <span className={styles.quoteGo}>답변에서 인용된 위치 보기 ›</span>
              </span>
            </button>
          ) : (
            <p className={styles.claim}>"{citation.claim_text}"</p>
          ))}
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
            <section className={styles.section}>
              <h4>원문 보기</h4>
              <a className={styles.sourceLink} href={caseDetail.source_url} target="_blank" rel="noreferrer">
                판례 원문 보기
                <ExternalIcon />
              </a>
            </section>
          )}
        </>
      )}

      {statute && (
        <>
          <section className={styles.section}>
            <h4>조문 개요</h4>
            <p>
              {statute.law_name} {statute.article_no} {statute.paragraph_no ?? ''}
              {statute.effective_date ? ` · 시행일 ${statute.effective_date}` : ''}
            </p>
          </section>
          <section className={styles.section}>
            <h4>조문 내용</h4>
            <ReactMarkdown>{statute.content}</ReactMarkdown>
          </section>
          {statute.source_url && (
            <section className={styles.section}>
              <h4>원문 보기</h4>
              <a className={styles.sourceLink} href={statute.source_url} target="_blank" rel="noreferrer">
                조문 원문 보기
                <ExternalIcon />
              </a>
            </section>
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
              조문 원문을 불러오는 중이거나, 저희가 적재한 법령 범위 밖의 조문이에요. 법제처 국가법령정보센터에서
              확인해주세요.
            </p>
          ) : (
            <p>판례 원문을 불러오는 중이거나 불러오지 못했어요. 잠시 후 다시 열어보세요.</p>
          )}
        </section>
      )}
    </div>
  );
}
