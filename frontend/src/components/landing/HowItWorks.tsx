import type { ReactNode } from 'react';
import { useScrollReveal } from '../../lib/useScrollReveal';
import styles from './HowItWorks.module.css';

// 각 단계 옆에 붙는 작은 화면 조각 (장식용 예시, 실제 데이터가 아니다)
const WizardMock = (
  <div className={styles.mock}>
    <span className={styles.mockEyebrow}>질문 1 · 신호 상태</span>
    <span className={styles.mockTitle}>내 차량 진행 방향의 신호는?</span>
    <span className={`${styles.opt} ${styles.optOn}`}>
      <i>01</i>초록불이었어요
    </span>
    <span className={styles.opt}>
      <i>02</i>노란불이었어요
    </span>
    <span className={styles.opt}>
      <i>03</i>빨간불이었어요
    </span>
  </div>
);

const AnswerMock = (
  <div className={styles.mock}>
    <span className={styles.mockTitle}>판례와 법령을 종합하면</span>
    <span className={styles.bar} style={{ width: '94%' }} />
    <span className={styles.bar} style={{ width: '80%' }} />
    <span className={styles.chips}>
      <span className={`${styles.chip} ${styles.chipOk}`}>판례 1</span>
      <span className={styles.chip}>판례 2</span>
      <span className={styles.chip}>도로교통법</span>
    </span>
    <span className={styles.bar} style={{ width: '88%' }} />
    <span className={styles.bar} style={{ width: '56%' }} />
  </div>
);

const VerifyMock = (
  <div className={styles.mock}>
    <span className={styles.verifyRow}>
      <span className={`${styles.no} ${styles.noOk}`}>1</span>
      <span className={styles.verifyText}>
        <b className={styles.ok}>✓ 검증 완료</b>
        <small>실존 확인 · 내용 일치</small>
      </span>
    </span>
    <span className={styles.verifyRow}>
      <span className={styles.no}>2</span>
      <span className={styles.verifyText}>
        <b>– 부분 검증</b>
        <small>실존 확인 · 내용 미확인</small>
      </span>
    </span>
    <span className={`${styles.verifyRow} ${styles.verifyGone}`}>
      <span className={styles.no}>✕</span>
      <span className={styles.verifyText}>
        <b>확인되지 않는 판례</b>
        <small>화면에 보여 주지 않음</small>
      </span>
    </span>
  </div>
);

const STEPS: { num: string; title: string; points: string[]; mock: ReactNode }[] = [
  {
    num: '01',
    title: '사고 상황 입력',
    points: [
      '사고 직후 몇 가지 질문에 답하는 것만으로 상황 입력 완료',
      '운전자 · 보행자, 신호 위반 여부 등 핵심 쟁점을 함께 확인',
      '복잡한 법률 용어 없이 누구나 쉽게 작성',
    ],
    mock: WizardMock,
  },
  {
    num: '02',
    title: '관련 법령 분석 및 판례 검색',
    points: [
      '입력한 사고 상황과 비슷한 판례를 AI가 자동으로 검색',
      '쟁점별 관련 법령을 함께 정리해서 제공',
      '답변 문장마다 근거가 된 판례를 바로 열어 볼 수 있음',
    ],
    mock: AnswerMock,
  },
  {
    num: '03',
    title: '진위 · 원문 일치 검증',
    points: [
      "AI가 지어낸 '가짜 판례'인지 공공 법률 데이터베이스로 실존 여부 확인",
      '답변 내용과 실제 판시 원문이 일치하는지 교차 검증',
      '검증 결과를 등급으로 표시해 한눈에 확인',
    ],
    mock: VerifyMock,
  },
];

function Row({ step, index }: { step: (typeof STEPS)[number]; index: number }) {
  const { ref, visible } = useScrollReveal<HTMLDivElement>();
  return (
    <div ref={ref} className={`${styles.row} ${index % 2 === 1 ? styles.reverse : ''} ${visible ? styles.visible : ''}`}>
      <div className={styles.content}>
        <div className={styles.num}>{step.num}</div>
        <h3 className={styles.title}>{step.title}</h3>
        <ul className={styles.points}>
          {step.points.map((point) => (
            <li key={point}>{point}</li>
          ))}
        </ul>
      </div>
      <div className={styles.media} aria-hidden="true">
        {step.mock}
      </div>
    </div>
  );
}

export default function HowItWorks() {
  return (
    <section id="how-it-works" className={styles.section}>
      <p className={styles.eyebrow}>활용사례</p>
      <h2 className={styles.heading}>이렇게 사용합니다</h2>
      <div className={styles.list}>
        {STEPS.map((step, index) => (
          <Row key={step.num} step={step} index={index} />
        ))}
      </div>
    </section>
  );
}
