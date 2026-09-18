import styles from './LoadSteps.module.css';

export interface LoadStepInfo {
  text: string;
}

export default function LoadSteps({ steps, activeIndex }: { steps: LoadStepInfo[]; activeIndex: number }) {
  return (
    <div className={styles.steps}>
      {steps.map((step, i) => {
        const state = i < activeIndex ? 'done' : i === activeIndex ? 'active' : '';
        return (
          <div key={step.text} className={`${styles.step} ${state ? styles[state] : ''}`}>
            <span className={styles.dot}>
              {i < activeIndex ? (
                <span className={styles.check}>✓</span>
              ) : i === activeIndex ? (
                <span className={styles.spinner} />
              ) : null}
            </span>
            <span className={styles.text}>{step.text}</span>
          </div>
        );
      })}
    </div>
  );
}
