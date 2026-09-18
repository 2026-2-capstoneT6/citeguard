import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import AppShell from '../components/layout/AppShell';
import LoadSteps from '../components/loading/LoadSteps';
import { useWizard } from '../context/WizardContext';
import { mockConsultationResponse } from '../data/consultationResponse';
import styles from './LoadingPage.module.css';

const STEPS = [
  { text: '사용자의 입력을 가져오는 중...', durationMs: 900 },
  { text: '판례를 찾아보는 중...', durationMs: 1300 },
  { text: '인용 검증을 확인하는 중...', durationMs: 1000 },
  { text: '검색 완료!', durationMs: 500 },
];

export default function LoadingPage() {
  const navigate = useNavigate();
  const { isComplete, setResult } = useWizard();
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    if (!isComplete) {
      navigate('/wizard', { replace: true });
      return;
    }

    const timers: ReturnType<typeof setTimeout>[] = [];
    let cumulative = 0;

    STEPS.forEach((step, i) => {
      cumulative += step.durationMs;
      timers.push(
        setTimeout(() => {
          setActiveIndex(i + 1);
        }, cumulative),
      );
    });

    timers.push(
      setTimeout(() => {
        setResult(mockConsultationResponse);
        navigate('/results');
      }, cumulative + 450),
    );

    return () => timers.forEach(clearTimeout);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <AppShell variant="dark">
      <div className={styles.loading}>
        <div className={styles.title}>입력하신 상황을 분석하고 있어요</div>
        <div className={styles.sub}>보통 몇 초 정도 걸려요. 잠시만 기다려주세요.</div>
        <LoadSteps steps={STEPS} activeIndex={activeIndex} />
      </div>
    </AppShell>
  );
}
