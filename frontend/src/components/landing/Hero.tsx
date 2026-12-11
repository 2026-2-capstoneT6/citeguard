import { useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import AccidentDiagram from '../diagram/AccidentDiagram';
import type { WizardAnswers } from '../../context/WizardContext';
import styles from './Hero.module.css';

// 떠 있는 카드에 넣는 예시 사고 그림용 입력값 (화면 장식용, 서버로 보내지 않는다)
const SAMPLE: WizardAnswers = {
  road_group: 'intersection',
  road_type: 'intersection_signal',
  signal: 'green',
  accident_type: 'side_impact',
  my_vehicle: 'car',
  my_movement: 'straight',
  other_vehicle: 'car',
  other_movement: 'left_turn',
};

// 제목·설명을 단어 단위로 나눠 하나씩 나타나게 한다. start 는 앞 줄에서 이어지는 순번이다.
function Words({ text, start = 0 }: { text: string; start?: number }) {
  return (
    <>
      {text.split(' ').map((w, i) => (
        <span key={i} className={styles.word} style={{ '--i': start + i } as React.CSSProperties}>
          {w}{' '}
        </span>
      ))}
    </>
  );
}

const LINE1 = '내 사고에 맞는 판례,';
const LINE2 = '검증까지 한 번에';
const SUB = 'AI가 지어낸 판례는 걸러내고, 실제로 존재하는 판례만 안내합니다.';
const N1 = LINE1.split(' ').length;
const N2 = LINE2.split(' ').length;

export default function Hero() {
  // 아래로 스크롤하면 카드가 저마다 다른 속도로 살짝 위로 올라간다(스크롤 양을 CSS 변수로 넘긴다).
  const floatsRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let frame = 0;
    const onScroll = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => floatsRef.current?.style.setProperty('--sy', String(window.scrollY)));
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <section className={styles.hero}>
      {/* 주변에 떠 있는 카드: 실제 화면 조각(사고 그림, 출처 칩, 검증 배지, 판례 카드). 좁은 화면에서는 숨긴다. */}
      <div className={styles.floats} ref={floatsRef} aria-hidden="true">
        <div className={`${styles.float} ${styles.fDiagram}`}>
          <AccidentDiagram answers={SAMPLE} />
        </div>

        <div className={`${styles.float} ${styles.fLogo}`}>
          <img src="/logo.png" alt="" />
        </div>

        <div className={`${styles.float} ${styles.fBadge}`}>
          <span className={styles.badgeOk}>✓ 검증 완료</span>
          <span className={styles.badgeLine}>실존 여부 확인됨</span>
          <span className={styles.badgeLine}>내용 일치 확인됨</span>
        </div>

        <div className={`${styles.float} ${styles.fAnswer}`}>
          <span className={styles.answerTitle}>당신의 경우</span>
          <span className={styles.bar} style={{ width: '92%' }} />
          <span className={styles.bar} style={{ width: '78%' }} />
          <span className={styles.chips}>
            <span className={`${styles.chip} ${styles.chipOk}`}>판례 1</span>
            <span className={styles.chip}>판례 2</span>
          </span>
          <span className={styles.bar} style={{ width: '85%' }} />
          <span className={styles.bar} style={{ width: '60%' }} />
        </div>

        <div className={`${styles.float} ${styles.fCase}`}>
          <span className={styles.caseHead}>
            <span className={styles.caseNo}>1</span>관련 판례
          </span>
          <span className={styles.caseLabel}>판시사항</span>
          <span className={`${styles.bar} ${styles.barDark}`} style={{ width: '94%' }} />
          <span className={`${styles.bar} ${styles.barDark}`} style={{ width: '70%' }} />
          <span className={styles.caseLabel}>판결요지</span>
          <span className={`${styles.bar} ${styles.barDark}`} style={{ width: '88%' }} />
        </div>
      </div>

      <div className={styles.center}>
        <h1 className={styles.headline} aria-label={`${LINE1} ${LINE2}`}>
          <span aria-hidden="true">
            <Words text={LINE1} />
            <br />
            <Words text={LINE2} start={N1} />
          </span>
        </h1>
        <p className={styles.sub}>
          <span className={styles.srOnly}>{SUB}</span>
          <span aria-hidden="true">
            <Words text={SUB} start={N1 + N2 + 1} />
          </span>
        </p>
        <Link to="/wizard" className={styles.cta}>
          CiteGuard 사용해 보기
        </Link>
      </div>
    </section>
  );
}
