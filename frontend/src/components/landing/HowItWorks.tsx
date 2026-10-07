import { useScrollReveal } from '../../lib/useScrollReveal';
import { useScrollRotate } from '../../lib/useScrollRotate';
import { CheckBadgeIcon, DocMatchIcon, InputIcon, SearchLawIcon, VerifyIcon2 } from './icons';
import styles from './HowItWorks.module.css';

const STEPS = [
  {
    num: '01',
    title: '사고 상황 입력',
    points: [
      '사고 직후 몇 가지 질문에 답변만으로 상황 입력 완료',
      '운전자 · 보행자, 신호 위반 여부 등 핵심 쟁점 자동 체크',
      '복잡한 법률 용어 없이 누구나 쉽게 작성 가능',
    ],
    ringLabel: '몇 가지 질문만으로\n상황 입력 완료',
    Icon: InputIcon,
  },
  {
    num: '02',
    title: '관련 법령 분석 및 판례 검색',
    points: [
      '입력한 사고 상황과 유사한 판례를 AI가 자동으로 검색',
      '쟁점별 관련 법령을 함께 정리해서 제공',
      '과실 비율 · 책임 소재 판단에 참고할 자료 제공',
    ],
    ringLabel: 'AI가 찾아주는\n맞춤 판례와 법령',
    Icon: SearchLawIcon,
  },
  {
    num: '03',
    title: '진위 · 원문 일치 검증',
    points: [
      "AI가 지어낸 '가짜 판례'인지 공공 법률 데이터베이스로 실존 여부 확인",
      '답변 내용과 실제 판시 원문이 일치하는지 교차 검증',
      '4단계 신뢰도 등급으로 결과를 한눈에 확인',
    ],
    ringLabel: '실존 여부부터\n원문 일치까지 한 번에',
    Icon: VerifyIcon2,
  },
];

function FeatureRow({ step, index }: { step: (typeof STEPS)[number]; index: number }) {
  const { ref, visible } = useScrollReveal<HTMLDivElement>();
  const reversed = index % 2 === 1;
  const ringRef = useScrollRotate<SVGSVGElement>(reversed ? -0.1 : 0.1);
  const { Icon } = step;

  return (
    <div
      ref={ref}
      className={`${styles.row} ${reversed ? styles.reverse : ''} ${visible ? styles.visible : ''}`}
    >
      <div className={styles.content}>
        <div className={styles.num}>{step.num}</div>
        <h3 className={styles.title}>{step.title}</h3>
        <ul className={styles.points}>
          {step.points.map((point) => (
            <li key={point}>{point}</li>
          ))}
        </ul>
      </div>

      <div className={styles.connector} aria-hidden="true">
        <span className={styles.connectorDot} />
        <span className={styles.connectorLine} />
      </div>

      <div className={styles.media}>
        <div className={styles.ringWrap}>
          <svg ref={ringRef} className={styles.ringSvg} viewBox="0 0 220 220">
            <defs>
              <linearGradient id={`ring-grad-${step.num}`} x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stopColor="#1f3a63" />
                <stop offset="55%" stopColor="#4a6fa1" />
                <stop offset="100%" stopColor="#c9a227" />
              </linearGradient>
            </defs>
            <circle
              cx="110"
              cy="110"
              r="98"
              fill="none"
              stroke={`url(#ring-grad-${step.num})`}
              strokeWidth="3"
              strokeDasharray="2 10"
              strokeLinecap="round"
            />
          </svg>
          <div className={styles.ringLabel}>
            {step.ringLabel.split('\n').map((line) => (
              <span key={line}>{line}</span>
            ))}
          </div>
          <div className={`${styles.badge} ${styles.badgeA}`}>
            <Icon className={styles.badgeIcon} />
          </div>
          <div className={`${styles.badge} ${styles.badgeB}`}>
            <DocMatchIcon className={styles.badgeIcon} />
          </div>
          <div className={`${styles.badge} ${styles.badgeC}`}>
            <CheckBadgeIcon className={styles.badgeIcon} />
          </div>
        </div>
      </div>
    </div>
  );
}

export default function HowItWorks() {
  const { ref, visible } = useScrollReveal<HTMLElement>();

  return (
    <section
      id="how-it-works"
      ref={ref}
      className={`${styles.section} ${visible ? styles.visible : ''}`}
    >
      <h2 className={styles.heading}>주요 기능 안내</h2>
      <div className={styles.list}>
        {STEPS.map((step, index) => (
          <FeatureRow key={step.num} step={step} index={index} />
        ))}
      </div>
    </section>
  );
}
