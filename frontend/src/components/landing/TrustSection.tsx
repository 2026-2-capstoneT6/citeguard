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
          AI는 존재하지 않는 판례를 그럴듯하게 지어낼 수 있습니다.
          <br />
          CiteGuard는 인용된 판례가 공공 법률 데이터베이스에 실제로 존재하는지, 그리고 입력하신 사고 상황에 맞는 판례인지를
          확인해서, 확인된 정도에 따라 '검증 완료'와 '부분 검증'으로 구분해 알려 드립니다.
        </p>
        <div className={styles.grid}>
          {SAMPLES.map((sample, i) => (
            <VerifyBox key={i} citation={sample} full />
          ))}
        </div>
      </div>
    </section>
  );
}
