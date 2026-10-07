import type { ApiErrorCode } from '../../types/api';
import Button from '../ui/Button';
import styles from './ErrorState.module.css';

const TITLES: Record<ApiErrorCode, string> = {
  LLM_UNAVAILABLE: '일시적으로 AI 서비스에 연결할 수 없어요',
  VALIDATION_ERROR: '입력하신 내용을 다시 확인해주세요',
  NOT_FOUND: '요청하신 정보를 찾을 수 없어요',
  INTERNAL_ERROR: '일시적인 오류가 발생했어요',
};

interface ErrorStateProps {
  code: ApiErrorCode;
  message?: string;
  onRetry: () => void;
  onBack: () => void;
}

export default function ErrorState({ code, message, onRetry, onBack }: ErrorStateProps) {
  return (
    <div className={styles.wrap}>
      <div className={styles.icon} aria-hidden="true">
        ⚠
      </div>
      <h1 className={styles.title}>{TITLES[code] ?? TITLES.INTERNAL_ERROR}</h1>
      <p className={styles.sub}>{message ?? '잠시 후 다시 시도해주세요. 문제가 계속되면 입력 내용을 확인해보세요.'}</p>
      <div className={styles.actions}>
        <Button variant="outline" className={styles.backBtn} onClick={onBack}>
          처음부터 다시 입력하기
        </Button>
        <Button variant="outline" onClick={onRetry}>
          다시 시도
        </Button>
      </div>
    </div>
  );
}
