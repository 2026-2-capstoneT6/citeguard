import { useEffect, useRef } from 'react';
import type { CaseDetail as CaseDetailData, Citation } from '../../types/api';
import { formatStatuteRef } from '../../lib/formatRefNo';
import { uniqueCourtCases } from '../../lib/citationIndex';
import CaseRow from './CaseRow';
import CaseDetail from './CaseDetail';
import { MESSENGER_STYLE } from './messengerStyle';
import styles from './CaseList.module.css';

/** 어느 쪽에서 강조가 시작됐는지: 본문 칩이면 카드를 보이는 곳으로 스크롤해 준다. */
export interface CiteHover {
  ref: string;
  from: 'chat' | 'list';
}

/** 목록에서 한 묶음: 처음 상담 또는 추가 질문 하나가 인용한 판례들 */
export interface CaseGroup {
  /** 처음 상담이면 '처음 상담', 추가 질문이면 질문 내용 */
  label: string;
  citations: Citation[];
  /** 몇 번째 답변인지 (0 = 처음 상담). 카드의 '인용된 위치 보기'가 이 답변으로 이동한다. */
  answerNo: number;
  /** 이 답변 본문에서의 인용 횟수 (ref_no 별) */
  mentions: Record<string, number>;
}

interface CaseListProps {
  citations: Citation[];
  /** 질문별 묶음. 각 판례의 '인용된 위치 보기'가 어느 답변으로 갈지 찾는 데 쓴다. */
  groups?: CaseGroup[];
  /** ref_no 별 판례 원문. 아직 못 가져온 판례는 없다. */
  caseDetails?: Record<string, CaseDetailData>;
  /** 본문 칩과 같은 번호 */
  numbers: Map<string, number>;
  /** 답변 본문에서의 인용 횟수 (ref_no 별) */
  mentions: Record<string, number>;
  /** 열려 있는 판례/조문. 있으면 [상세 | 전체 목록] 두 패널(2열·3열)로 보여준다. */
  selected: Citation | null;
  hover: CiteHover | null;
  onHover: (refNo: string | null) => void;
  onSelect: (citation: Citation) => void;
  onBack: () => void;
  onJump: (refNo: string, answerNo?: number) => void;
  /** True while the citations are still being verified — not yet known to be empty. */
  loading?: boolean;
}

export default function CaseList({
  citations,
  groups = [],
  caseDetails = {},
  numbers,
  mentions,
  selected,
  hover,
  onHover,
  onSelect,
  onBack,
  onJump,
  loading = false,
}: CaseListProps) {
  const courtCitations = uniqueCourtCases(citations);
  const listRef = useRef<HTMLDivElement>(null);
  // 추가 질문에서 새 판례가 붙으면 목록 맨 아래(새 판례)로 내려 보여준다.
  const caseCount = courtCitations.length;
  const prevCount = useRef(caseCount);
  useEffect(() => {
    if (caseCount > prevCount.current && prevCount.current > 0) {
      listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' });
    }
    prevCount.current = caseCount;
  }, [caseCount]);

  // 본문 칩에 올리면 해당 카드를 목록에서 보이는 곳으로 가져온다.
  useEffect(() => {
    if (!hover || hover.from !== 'chat') return;
    const card = listRef.current?.querySelector<HTMLElement>(`[data-case-ref="${CSS.escape(hover.ref)}"]`);
    card?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }, [hover]);

  const selectedNo = selected ? (selected.ref_type === 'statute' ? formatStatuteRef(selected.ref_no) : selected.ref_no) : '';
  const detailTitle = selected ? (caseDetails[selected.ref_no]?.title ?? (selected.ref_type === 'statute' ? selectedNo : selected.raw)) : '';

  // 상세 모드: 같은 패널에서 위쪽 번호 탭으로 다른 판례로 넘어간다 (본문의 번호 칩과 같은 번호)
  if (selected) {
    const idx = courtCitations.findIndex((c) => c.ref_no === selected.ref_no);
    const go = (step: number) => {
      const next = courtCitations[idx + step];
      if (next) onSelect(next);
    };
    return (
      <div key="detail" className={`${styles.panel} ${MESSENGER_STYLE ? styles.messenger : ''}`} data-coach="cases">
        <div className={`${styles.panelHead} ${styles.detailHead}`}>
          <button type="button" className={styles.back} onClick={onBack} aria-label="판례 목록으로" title="판례 목록으로">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M15 5l-7 7 7 7" />
            </svg>
          </button>
          <div className={styles.detailTitleBox}>
            <div className={styles.count}>{selectedNo}</div>
            <h2 className={styles.detailTitle}>{detailTitle}</h2>
          </div>
        </div>

        {courtCitations.length > 0 && (
          <nav className={styles.tabs} aria-label="관련 판례 바로가기">
            <button type="button" className={styles.tabArrow} onClick={() => go(-1)} disabled={idx <= 0} aria-label="이전 판례">
              ◀
            </button>
            <div className={styles.tabList}>
              {courtCitations.map((c) => {
                const isSel = c.ref_no === selected.ref_no;
                const isHover = hover?.ref === c.ref_no;
                return (
                  <button
                    key={c.ref_no}
                    type="button"
                    className={`${styles.tab} ${isSel ? styles.tabSel : ''} ${isHover ? styles.tabHover : ''}`}
                    title={`${c.ref_no} · ${caseDetails[c.ref_no]?.title ?? c.raw}`}
                    aria-label={`${numbers.get(c.ref_no)}번 ${caseDetails[c.ref_no]?.title ?? c.ref_no}`}
                    aria-current={isSel ? 'true' : undefined}
                    onClick={() => onSelect(c)}
                    onMouseEnter={() => onHover(c.ref_no)}
                    onMouseLeave={() => onHover(null)}
                  >
                    {numbers.get(c.ref_no)}
                  </button>
                );
              })}
            </div>
            <button
              type="button"
              className={styles.tabArrow}
              onClick={() => go(1)}
              disabled={idx < 0 || idx >= courtCitations.length - 1}
              aria-label="다음 판례"
            >
              ▶
            </button>
            {idx >= 0 && (
              <span className={styles.tabCount}>
                {idx + 1} / {courtCitations.length}
              </span>
            )}
          </nav>
        )}

        <CaseDetail
          key={`${selected.ref_type}:${selected.ref_no}`}
          citation={selected}
          caseDetail={selected.ref_type === 'court_case' ? caseDetails[selected.ref_no] : undefined}
          onJump={
            selected.ref_type === 'court_case' && (mentions[selected.ref_no] ?? 0) > 0
              ? () => onJump(selected.ref_no)
              : undefined
          }
        />
      </div>
    );
  }

  // 처음 상담부터 추가 질문까지, 나온 판례를 번호 순서대로 한 목록에 이어 붙인다.
  const rows = courtCitations;
  // 판례가 인용된 답변(가장 먼저 나온 것)을 찾아 '인용된 위치 보기'가 그 답변으로 가게 한다.
  const homeOf = (refNo: string) => groups.find((g) => (g.mentions[refNo] ?? 0) > 0);

  return (
    <div key="list" className={`${styles.panel} ${MESSENGER_STYLE ? styles.messenger : ''}`} data-coach="cases">
      <div className={styles.panelHead}>
        <div className={styles.headText}>
          <h2>관련 판례</h2>
          <div className={styles.count}>
            {loading
              ? '검색 중...'
              : rows.length > 0
                ? groups.length > 1
                  ? `추가 질문까지 판례 ${rows.length}건을 찾았어요.`
                  : `입력하신 상황과 유사한 판례 ${rows.length}건을 찾았어요.`
                : '입력하신 상황과 유사한 판례를 찾지 못했어요.'}
          </div>
        </div>
      </div>
      <div className={styles.list} ref={listRef}>
        {loading ? (
          <div className={styles.empty}>
            <p>관련 판례를 찾는 중이에요...</p>
          </div>
        ) : rows.length === 0 ? (
          <div className={styles.empty}>
            <p>관련 판례를 찾지 못했어요.</p>
            <p className={styles.emptySub}>
              입력하신 상황을 조금 더 구체적으로 설명해주시면 더 정확한 판례를 찾는 데 도움이 돼요.
            </p>
          </div>
        ) : (
          rows.map((citation) => {
            const home = homeOf(citation.ref_no);
            return (
              <CaseRow
                key={citation.ref_no}
                citation={citation}
                caseDetail={caseDetails[citation.ref_no]}
                number={numbers.get(citation.ref_no)}
                active={hover?.ref === citation.ref_no}
                mentions={home ? home.mentions[citation.ref_no] : (mentions[citation.ref_no] ?? 0)}
                onClick={() => onSelect(citation)}
                onHover={onHover}
                onJump={() => onJump(citation.ref_no, home?.answerNo)}
              />
            );
          })
        )}
      </div>
    </div>
  );
}
