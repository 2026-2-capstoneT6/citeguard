import FeatureOverview from '../components/landing/FeatureOverview';
import Hero from '../components/landing/Hero';
import HowItWorks from '../components/landing/HowItWorks';
import TrustSection from '../components/landing/TrustSection';
import SiteFooter from '../components/layout/SiteFooter';
import Button from '../components/ui/Button';
import styles from './LandingPage.module.css';

export default function LandingPage() {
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
      <FeatureOverview />
      <HowItWorks />
      <TrustSection />

      <SiteFooter />
    </div>
  );
}
