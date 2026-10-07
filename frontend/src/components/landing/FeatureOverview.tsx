import { useScrollReveal } from '../../lib/useScrollReveal';
import { InputIcon, SearchLawIcon, VerifyIcon2 } from './icons';
import styles from './FeatureOverview.module.css';

export default function FeatureOverview() {
  const { ref, visible } = useScrollReveal<HTMLElement>();

  return (
    <section ref={ref} className={`${styles.section} ${visible ? styles.visible : ''}`}>
      <p className={styles.eyebrow}>CiteGuard 핵심 기능</p>

      <div className={styles.orbit}>
        <div className={styles.ringWrap}>
          <svg className={styles.ringSvg} viewBox="0 0 400 400">
            <defs>
              <linearGradient id="overview-ring-grad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stopColor="#1f3a63" />
                <stop offset="55%" stopColor="#4a6fa1" />
                <stop offset="100%" stopColor="#c9a227" />
              </linearGradient>
            </defs>
            <circle
              cx="200"
              cy="200"
              r="188"
              fill="none"
              stroke="url(#overview-ring-grad)"
              strokeWidth="2.5"
            />
          </svg>
        </div>

        <div className={styles.center}>
          <p className={styles.centerEyebrow}>CiteGuard를 선택하는 이유</p>
          <p className={styles.centerHeading}>
            사고 상황 입력부터
            <br />
            법령·판례 분석,
            <br />
            진위 검증까지 한 번에
          </p>
        </div>

        <div className={`${styles.node} ${styles.nodeTop}`}>
          <span className={`${styles.caption} ${styles.captionTop}`}>
            사고 직후 몇 가지 질문으로
            <br />
            상황을 빠르게 파악
          </span>
          <div className={styles.bubble}>
            <InputIcon className={styles.bubbleIcon} />
          </div>
        </div>

        <div className={`${styles.node} ${styles.nodeLeft}`}>
          <div className={styles.bubble}>
            <SearchLawIcon className={styles.bubbleIcon} />
          </div>
          <span className={`${styles.caption} ${styles.captionLeft}`}>
            AI가 유사 판례와
            <br />
            관련 법령을 자동 정리
          </span>
        </div>

        <div className={`${styles.node} ${styles.nodeRight}`}>
          <div className={styles.bubble}>
            <VerifyIcon2 className={styles.bubbleIcon} />
          </div>
          <span className={`${styles.caption} ${styles.captionRight}`}>
            실존 여부와 원문 일치까지
            <br />
            확인하는 판례 팩트체크
          </span>
        </div>
      </div>
    </section>
  );
}
