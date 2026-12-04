import type { CaseDetail, Citation } from '../../types/api';
import { VerifyLabel } from './VerifyBadge';
import LocateIcon from './LocateIcon';
import { MESSENGER_STYLE } from './messengerStyle';
import styles from './CaseRow.module.css';

interface CaseRowProps {
  citation: Citation;
  caseDetail?: CaseDetail;
  /** 본문의 번호 칩과 같은 번호 */
  number?: number;
  /** 본문 칩에 마우스가 올라가 있거나 이 카드에 올라가 있을 때 강조 */
  active?: boolean;
  /** 지금 상세로 열려 있는 판례 */
  selected?: boolean;
  /** 좁은 목록(3열)용: 요약·위치 보기 없이 번호·제목·검증 상태만 */
  compact?: boolean;
  /** 답변 본문에서 이 판례가 인용된 횟수 */
  mentions?: number;
  onClick: () => void;
  onHover?: (refNo: string | null) => void;
  onJump?: () => void;
}

export default function CaseRow({
  citation,
  caseDetail,
  number,
  active = false,
  selected = false,
  compact = false,
  mentions = 0,
  onClick,
  onHover,
  onJump,
}: CaseRowProps) {
  const sourceCourt = citation.source && 'court' in citation.source ? citation.source.court : undefined;

  return (
    <div
      className={`${styles.row} ${active ? styles.active : ''} ${selected ? styles.selected : ''} ${compact ? styles.compact : ''} ${MESSENGER_STYLE ? styles.messenger : ''}`}
      data-case-ref={citation.ref_no}
      onMouseEnter={() => onHover?.(citation.ref_no)}
      onMouseLeave={() => onHover?.(null)}
    >
      <button
        type="button"
        className={styles.mainBtn}
        onClick={onClick}
        aria-current={selected ? 'true' : undefined}
        onFocus={() => onHover?.(citation.ref_no)}
        onBlur={() => onHover?.(null)}
      >
        {number && (
          <span className={styles.badge} aria-label={`${number}번`}>
            {number}
          </span>
        )}
        <span className={styles.main}>
          <span className={styles.caseNo}>
            {citation.ref_no} · {caseDetail?.court || sourceCourt || '법원 미상'}
          </span>
          <span className={styles.title}>{caseDetail?.title ?? citation.raw}</span>
          {!compact && <span className={styles.summary}>
            {caseDetail?.summary ||
              caseDetail?.holding ||
              (citation.verification === 'unverifiable'
                ? '수집한 판례 범위 밖이라 내용을 확인하지 못했어요. 존재하지 않는다는 뜻은 아니에요.'
                : citation.verification === 'not_found'
                  ? '공공 법률 데이터베이스에서 이 판례 정보를 찾을 수 없어요.'
                  : '판례 내용을 불러오는 중이에요...')}
          </span>}
        </span>
        {!compact && <VerifyLabel citation={citation} />}
        {!compact && <span className={styles.arrow}>›</span>}
      </button>
      {compact && (
        <div className={styles.compactVerify}>
          <VerifyLabel citation={citation} />
        </div>
      )}
      {!compact && mentions > 0 && onJump && (
        <button
          type="button"
          className={styles.jump}
          onClick={onJump}
          title="답변에서 인용된 위치 보기"
          aria-label="답변에서 인용된 위치 보기"
        >
          <LocateIcon />
        </button>
      )}
    </div>
  );
}
