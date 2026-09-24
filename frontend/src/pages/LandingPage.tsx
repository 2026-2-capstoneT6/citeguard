import Hero from '../components/landing/Hero';
import HowItWorks from '../components/landing/HowItWorks';
import TrustSection from '../components/landing/TrustSection';
import Button from '../components/ui/Button';
import { useScrollReveal } from '../lib/useScrollReveal';
import styles from './LandingPage.module.css';

export default function LandingPage() {
  const { ref: footerRef, visible: footerVisible } = useScrollReveal<HTMLElement>();

  return (
    <div className={styles.page}>
      <div className={styles.heroDark}>
        <nav className={styles.nav}>
          <img src="/favicon.png" alt="CiteGuard" className={styles.logoMark} />
          <a href="#how-it-works">
            <Button variant="outline">활용사례</Button>
          </a>
        </nav>

        <Hero />
      </div>
      <HowItWorks />
      <TrustSection />

      <footer ref={footerRef} className={`${styles.footer} ${footerVisible ? styles.visible : ''}`}>
        <div className={styles.footerInner}>
          <div className={styles.footerBrand}>
            <img src="/favicon.png" alt="" className={styles.footerLogo} />
            <span>CiteGuard</span>
          </div>
          <p className={styles.footerTagline}>교통사고 상황 기반 법률·판례 안내 서비스</p>
        </div>
      </footer>
    </div>
  );
}
