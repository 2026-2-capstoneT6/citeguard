import { VerifyBox } from '../results/VerifyBadge';
import { useScrollReveal } from '../../lib/useScrollReveal';
import type { Citation } from '../../types/api';
import styles from './TrustSection.module.css';

type GradeSample = Pick<Citation, 'verification' | 'consistency' | 'in_context'>;

const SAMPLES: GradeSample[] = [
  { verification: 'verified_exists', consistency: 'entailment', in_context: true },
  { verification: 'unverifiable', consistency: 'not_checked', in_context: true },
  { verification: 'verified_exists', consistency: 'contradiction', in_context: true },
  { verification: 'not_found', consistency: 'not_checked', in_context: true },
];

export default function TrustSection() {
  const { ref, visible } = useScrollReveal<HTMLElement>();

  return (
    <section ref={ref} className={`${styles.section} ${visible ? styles.visible : ''}`}>
      <div className={styles.inner}>
        <h2 className={styles.heading}>판례의 진위 여부 분석</h2>
        <p className={styles.sub}>
          AI는 존재하지 않는 판례를 그럴듯하게 지어낼 수 있습니다.<br /> 저희 CiteGuard는 모든 인용을 공공 법률 데이터베이스와 대조해서 실존 여부와 내용 일치 여부를 4단계 등급으로 구분하여 신뢰성을 높입니다.
        </p>
        <div className={styles.grid}>
          {SAMPLES.map((sample, i) => (
            <VerifyBox key={i} citation={sample} />
          ))}
        </div>
      </div>
    </section>
  );
}
