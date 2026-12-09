import { useScrollReveal } from '../../lib/useScrollReveal';
import styles from './SiteFooter.module.css';

export default function SiteFooter({ hideDisclaimer = false }: { hideDisclaimer?: boolean }) {
  const { ref, visible } = useScrollReveal<HTMLElement>();

  return (
    <footer ref={ref} className={`${styles.footer} ${visible ? styles.visible : ''}`}>
      <div className={styles.inner}>
        <div className={styles.brand}>
          <img src="/favicon.png" alt="" className={styles.logo} />
          <span>CiteGuard</span>
        </div>
        <p className={styles.tagline}>교통사고 상황 기반 법률·판례 안내 서비스</p>
        {!hideDisclaimer && (
          <p className={styles.disclaimer}>
            본 서비스는 법률 정보 제공을 위한 참고용이며 변호사의 법률 자문을 대체하지 않습니다.
            <br />
            소송·합의·보험 처리 등 중요한 결정 전에는 변호사 등 전문가와 상담하시기 바랍니다.
          </p>
        )}
      </div>
    </footer>
  );
}
