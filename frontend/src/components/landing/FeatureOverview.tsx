import { useScrollReveal } from '../../lib/useScrollReveal';
import { InputIcon, SearchLawIcon, VerifyIcon2 } from './icons';
import styles from './FeatureOverview.module.css';

const CARDS = [
  {
    Icon: InputIcon,
    title: '상황을 빠르게 파악',
    text: '사고 직후 몇 가지 질문에 답하면 상황 입력이 끝납니다. 채팅으로 바로 적어도 됩니다.',
  },
  {
    Icon: SearchLawIcon,
    title: '판례와 법령을 자동 정리',
    text: 'AI가 입력한 상황과 비슷한 판례, 관련 법령을 찾아 한 번에 정리합니다.',
  },
  {
    Icon: VerifyIcon2,
    title: '판례 팩트체크',
    text: '인용한 판례가 실제로 존재하는지, 답변이 원문과 맞는지까지 확인합니다.',
  },
];

export default function FeatureOverview() {
  const { ref, visible } = useScrollReveal<HTMLElement>();

  return (
    <section ref={ref} className={`${styles.section} ${visible ? styles.visible : ''}`}>
      <p className={styles.eyebrow}>CiteGuard를 선택하는 이유</p>
      <h2 className={styles.heading}>
        사고 상황 입력부터 판례 분석,
        <br />
        진위 검증까지 한 번에
      </h2>

      <div className={styles.grid}>
        {CARDS.map(({ Icon, title, text }, i) => (
          <article key={title} className={styles.card} style={{ '--i': i } as React.CSSProperties}>
            <span className={styles.iconTile}>
              <Icon className={styles.icon} />
            </span>
            <h3 className={styles.cardTitle}>{title}</h3>
            <p className={styles.cardText}>{text}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
