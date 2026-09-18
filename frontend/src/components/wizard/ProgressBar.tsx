import styles from './ProgressBar.module.css';

export default function ProgressBar({ total, current }: { total: number; current: number }) {
  return (
    <div className={styles.progress}>
      {Array.from({ length: total }, (_, i) => (
        <i
          key={i}
          className={[styles.seg, i < current && styles.done, i === current && styles.current]
            .filter(Boolean)
            .join(' ')}
        />
      ))}
    </div>
  );
}
