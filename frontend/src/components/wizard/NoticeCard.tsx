import { createPortal } from 'react-dom';
import styles from './NoticeCard.module.css';

interface NoticeCardProps {
  onConfirm: () => void;
}

/**
 * 위저드 시작 전 면책 안내. 도움말 코치마크와 같은 모양(어두운 배경 + 흰 말풍선)으로 화면 가운데에 띄운다.
 * 확인해야만 아래 질문을 시작할 수 있어서, 바깥을 눌러도 닫히지 않는다.
 */
export default function NoticeCard({ onConfirm }: NoticeCardProps) {
  return createPortal(
    <div className={styles.root}>
      <div
        className={styles.tip}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="notice-title"
        aria-describedby="notice-text"
      >
        <div id="notice-title" className={styles.title}>
          시작하기 전에 확인해 주세요
        </div>
        <p id="notice-text" className={styles.text}>
          <span className={styles.line}>본 서비스는 법률 정보 제공을 위한 참고용이며, 변호사의 법률 자문을 대체하지 않습니다.</span>
          <span className={styles.line}>소송·합의·보험 처리 등 중요한 결정을 내리기 전에는 반드시 변호사 등 전문가와 상담하시기 바랍니다.</span>
        </p>
        <div className={styles.actions}>
          <button type="button" className={styles.confirm} onClick={onConfirm} autoFocus>
            확인했습니다
          </button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
