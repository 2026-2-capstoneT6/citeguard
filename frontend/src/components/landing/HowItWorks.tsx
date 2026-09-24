import { useScrollReveal } from '../../lib/useScrollReveal';
import styles from './HowItWorks.module.css';

const STEPS = [
  {
    num: '01',
    title: '사고 상황 입력',
    desc: '사고 후 구체적인 교통 사고 상황을 파악하기 어렵습니다. 저희 CiteGuard를 통해 신속하게 몇 가지 질문에 답하면 현재 상황을 쉽게 파악할 수 있습니다. ',
  },
  {
    num: '02',
    title: '관련 법령 분석 및 판례 검색',
    desc: '입력하신 상황과 유사한 판례와 관련 법령을 AI가 찾아서 정리해드립니다.',
  },
  {
    num: '03',
    title: '진위 · 원문 일치 검증',
    desc: '찾아낸 판례가 실제로 존재하는지, 답변 내용이 판시 내용과 일치하는지까지 확인해서 보여드립니다.',
  },
];

export default function HowItWorks() {
  const { ref, visible } = useScrollReveal<HTMLElement>();

  return (
    <section
      id="how-it-works"
      ref={ref}
      className={`${styles.section} ${visible ? styles.visible : ''}`}
    >
      <h2 className={styles.heading}>주요 기능 안내</h2>
      <div className={styles.grid}>
        {STEPS.map((step) => (
          <div key={step.num} className={styles.card}>
            <div className={styles.num}>{step.num}</div>
            <h3 className={styles.title}>{step.title}</h3>
            <p className={styles.desc}>{step.desc}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
