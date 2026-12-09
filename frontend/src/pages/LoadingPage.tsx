import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import AppShell from '../components/layout/AppShell';
import SiteFooter from '../components/layout/SiteFooter';
import ErrorState from '../components/loading/ErrorState';
import LoadSteps from '../components/loading/LoadSteps';
import { useWizard } from '../context/WizardContext';
import { ConsultationError, initiateConsultation } from '../lib/api';
import type { ApiErrorResponse } from '../types/api';
import styles from './LoadingPage.module.css';

// Cosmetic only: the real backend's POST /api/consultations (stream:true)
// returns its 202 + id almost instantly, before generate()/verify() ever run —
// those happen later, inside the SSE stream on the results page. This 4-step
// animation doesn't track real backend state; it's just a nicer wait than a
// bare spinner while the (near-instant) handshake completes.
const STEPS = [
  { text: '사용자의 입력을 가져오는 중...', durationMs: 900 },
  { text: '판례를 찾아보는 중...', durationMs: 1300 },
  { text: '인용 검증을 확인하는 중...', durationMs: 1000 },
  { text: '검색 완료!', durationMs: 500 },
];

export default function LoadingPage() {
  const navigate = useNavigate();
  const { isComplete, asRequest, setConsultationId } = useWizard();
  const [activeIndex, setActiveIndex] = useState(0);
  const [error, setError] = useState<ApiErrorResponse['error'] | null>(null);
  const [retryKey, setRetryKey] = useState(0);
  // 면책 안내는 위저드 마지막에서 이미 확인했으므로, 상담 ID 가 준비되면 바로 결과 화면으로 간다.
  const [readyId, setReadyId] = useState<string | null>(null);

  useEffect(() => {
    if (readyId) {
      setConsultationId(readyId);
      navigate('/results');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readyId]);

  useEffect(() => {
    if (!isComplete) {
      navigate('/wizard', { replace: true });
      return;
    }

    setError(null);
    setActiveIndex(0);
    setReadyId(null);

    const timers: ReturnType<typeof setTimeout>[] = [];
    let cumulative = 0;
    STEPS.forEach((step, i) => {
      cumulative += step.durationMs;
      timers.push(setTimeout(() => setActiveIndex(i + 1), cumulative));
    });

    let cancelled = false;
    const request = asRequest();
    initiateConsultation(request!)
      .then(({ consultationId }) => {
        timers.push(
          setTimeout(() => {
            if (cancelled) return;
            setReadyId(consultationId);
          }, cumulative + 200),
        );
      })
      .catch((err: unknown) => {
        const apiError =
          err instanceof ConsultationError
            ? err.apiError
            : { code: 'INTERNAL_ERROR' as const, message: '알 수 없는 오류가 발생했어요.', detail: null };
        timers.push(setTimeout(() => setError(apiError), cumulative + 200));
      });

    return () => {
      cancelled = true;
      timers.forEach(clearTimeout);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [retryKey]);

  if (error) {
    return (
      <AppShell variant="dark" hideSituation>
        <ErrorState
          code={error.code}
          message={error.message}
          onRetry={() => setRetryKey((k) => k + 1)}
          onBack={() => navigate('/wizard')}
        />
        <SiteFooter />
      </AppShell>
    );
  }

  return (
    <AppShell variant="dark" hideSituation>
      <div className={styles.loading}>
        <div className={styles.title}>입력하신 상황을 분석하고 있어요</div>
        <div className={styles.sub}>보통 몇 초 정도 걸려요. 잠시만 기다려주세요.</div>
        <LoadSteps steps={STEPS} activeIndex={activeIndex} />

      </div>

      <SiteFooter />
    </AppShell>
  );
}
