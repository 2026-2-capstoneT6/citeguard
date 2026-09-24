import { Link } from 'react-router-dom';
import Button from '../ui/Button';
import LiveDemo from './LiveDemo';
import styles from './Hero.module.css';

export default function Hero() {
  return (
    <section className={styles.hero}>
      <p className={styles.eyebrow}>사고 직후, 어떻게 대응하시겠어요?</p>
      <h1 className={styles.headline}>CiteGuard</h1>
      <p className={styles.sub}>
       가짜 판례 걱정 없는, 교통사고 맞춤 판례 팩트체크<br />
       허위 판례 없이 내 사고 상황에 맞는 실제 존재하는 판례만 안내합니다<br />
       지금 시작해보세요
      </p>
      <Link to="/wizard">
        <Button variant="outline" className={styles.cta}>
          시작하기
        </Button>
      </Link>
      <div className={styles.demo}>
        <LiveDemo />
      </div>
    </section>
  );
}
