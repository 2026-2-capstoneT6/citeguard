import type { TrustBand } from '../../types/api';
import { trustBandLabel } from '../../lib/labels';
import styles from './TrustBadge.module.css';

const bandClass: Record<TrustBand, string> = {
  high: styles.ok,
  medium: styles.neutral,
  low: styles.warn,
  unverified: styles.danger,
};

export default function TrustBadge({ score, band }: { score: number; band: TrustBand }) {
  return (
    <span className={`${styles.badge} ${bandClass[band]}`}>
      {trustBandLabel[band]} · {score.toFixed(2)}
    </span>
  );
}
