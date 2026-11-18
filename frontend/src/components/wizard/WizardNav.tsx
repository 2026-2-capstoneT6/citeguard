import Button from '../ui/Button';
import styles from './WizardNav.module.css';

interface WizardNavProps {
  onPrev: () => void;
  onNext: () => void;
  prevDisabled: boolean;
  nextDisabled: boolean;
  nextLabel: string;
  /** 마지막 단계에서는 오른쪽 요약 패널의 '이 정보로 판례 찾기'를 쓰므로 다음 버튼을 숨긴다. */
  hideNext?: boolean;
}

export default function WizardNav({ onPrev, onNext, prevDisabled, nextDisabled, nextLabel, hideNext = false }: WizardNavProps) {
  return (
    <div className={styles.nav}>
      <Button variant="ghost" onClick={onPrev} disabled={prevDisabled} type="button">
        이전
      </Button>
      {!hideNext && (
        <Button variant="primary" onClick={onNext} disabled={nextDisabled} type="button">
          {nextLabel}
        </Button>
      )}
    </div>
  );
}
