import FeatureOverview from '../components/landing/FeatureOverview';
import Hero from '../components/landing/Hero';
import HowItWorks from '../components/landing/HowItWorks';
import LiveDemo from '../components/landing/LiveDemo';
import TrustSection from '../components/landing/TrustSection';
import SiteFooter from '../components/layout/SiteFooter';
import styles from './LandingPage.module.css';

export default function LandingPage() {
  return (
    <div className={styles.page}>
      <div className={styles.heroDark}>
        <nav className={styles.nav}>
          <span className={styles.navBrand}>
            <img src="/logo.png" alt="" className={styles.navLogo} />
            CiteGuard
          </span>
          <span className={styles.navLinks}>
            <a href="#demo" className={styles.navLink}>
              미리 보기
            </a>
            <a href="#how-it-works" className={styles.navLink}>
              활용사례
            </a>
          </span>
        </nav>

        <Hero />
      </div>

      <section id="demo" className={styles.demoBand}>
        <div className={styles.demoHead}>
          <p className={styles.demoEyebrow}>미리 보기</p>
          <h2 className={styles.demoTitle}>답변 문장마다 근거 판례가 붙습니다</h2>
        </div>
        <LiveDemo />
      </section>

      <FeatureOverview />
      <HowItWorks />
      <TrustSection />

      <SiteFooter />
    </div>
  );
}
