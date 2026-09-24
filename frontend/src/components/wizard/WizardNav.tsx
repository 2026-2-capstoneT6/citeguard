import Button from '../ui/Button';
import styles from './WizardNav.module.css';

interface WizardNavProps {
  onPrev: () => void;
  onNext: () => void;
  prevDisabled: boolean;
  nextDisabled: boolean;
  nextLabel: string;
}

export default function WizardNav({ onPrev, onNext, prevDisabled, nextDisabled, nextLabel }: WizardNavProps) {
  return (
    <div className={styles.nav}>
      <Button variant="ghost" onClick={onPrev} disabled={prevDisabled} type="button">
        이전
      </Button>
      <Button variant="primary" onClick={onNext} disabled={nextDisabled} type="button">
        {nextLabel}
      </Button>
    </div>
  );
}
