import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import AppShell from '../components/layout/AppShell';
import SiteFooter from '../components/layout/SiteFooter';
import ProgressBar from '../components/wizard/ProgressBar';
import QuestionCard from '../components/wizard/QuestionCard';
import YesNoCard from '../components/wizard/YesNoCard';
import MultiSelectCard from '../components/wizard/MultiSelectCard';
import SummaryPanel from '../components/wizard/SummaryPanel';
import DescriptionStep from '../components/wizard/DescriptionStep';
import WizardNav from '../components/wizard/WizardNav';
import NoticeCard from '../components/wizard/NoticeCard';
import { useWizard } from '../context/WizardContext';
import { resolveStep, visibleSteps } from '../data/wizardSteps';
import styles from './WizardPage.module.css';

export default function WizardPage() {
  const navigate = useNavigate();
  const { answers, setAnswer } = useWizard();
  const location = useLocation();
  // 현재 답변 기준으로 실제 보이는 단계들 (번외 질문은 조건이 맞을 때만 포함된다).
  const wizardSteps = visibleSteps(answers);
  // 상단 '입력한 상황' 칩을 눌러 들어오면 해당 질문부터 시작한다.
  const requestedKey = (location.state as { stepKey?: string } | null)?.stepKey;
  // 교차로가 아니면 '교차로 종류' 단계가 숨겨지므로, 도로 형태 칩은 큰 분류 질문으로 이동한다.
  const stepIndex = (key: string | undefined) => {
    const i = wizardSteps.findIndex((st) => st.key === key);
    if (i >= 0) return i;
    return key === 'road_type' ? wizardSteps.findIndex((st) => st.key === 'road_group') : -1;
  };
  const indexOfKey = (key: string | undefined) => Math.max(0, stepIndex(key));
  const [step, setStep] = useState(() => indexOfKey(requestedKey));
  // 처음 들어오면 면책 안내를 먼저 확인받는다. 이미 입력한 답이 있거나 칩으로 특정 질문에 들어온 경우는 건너뛴다.
  const alreadyAcknowledged = (location.state as { acknowledged?: boolean } | null)?.acknowledged === true;
  const [acknowledged, setAcknowledged] = useState(
    () => alreadyAcknowledged || requestedKey != null || Object.keys(answers).length > 0,
  );

  // 이미 위저드 화면에 있을 때 칩을 눌러도 이동하도록 location 변화를 따라간다.
  useEffect(() => {
    if (requestedKey) {
      setAcknowledged(true);
      clearTimeout(autoTimer.current);
      setStep(indexOfKey(requestedKey));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.key]);

  const config = wizardSteps[Math.min(step, wizardSteps.length - 1)];
  const isLast = step >= wizardSteps.length - 1;
  const { options: stepOptions, question: stepQuestion } = resolveStep(config, answers);
  const currentValue = answers[config.key];

  // The free-text step is optional, so "next" is always enabled there.
  const nextDisabled =
    config.type === 'text'
      ? false
      : config.type === 'yesno'
        ? currentValue === undefined
        : config.type === 'multi'
          ? !Array.isArray(currentValue) || currentValue.length === 0
          : !currentValue || String(currentValue).trim() === '';

  const autoTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const cancelAutoAdvance = () => clearTimeout(autoTimer.current);
  useEffect(() => () => clearTimeout(autoTimer.current), []);

  // 모바일: 요약 패널이 카드 아래로 쌓이므로, 마지막 단계의 '다음'은 그쪽으로 스크롤한다.
  const [isMobile, setIsMobile] = useState(
    () => window.matchMedia('(max-width: 1000px)').matches,
  );
  useEffect(() => {
    const mq = window.matchMedia('(max-width: 1000px)');
    const onChange = (e: MediaQueryListEvent) => setIsMobile(e.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  const summaryRef = useRef<HTMLDivElement>(null);
  const scrollToSummary = () =>
    summaryRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });

  const handleNext = () => {
    if (nextDisabled) return;
    cancelAutoAdvance();
    if (isLast) {
      if (isMobile) scrollToSummary();
      else navigate('/loading');
      return;
    }
    setStep((s) => s + 1);
  };

  const handlePrev = () => {
    cancelAutoAdvance();
    if (step > 0) setStep((s) => s - 1);
  };

  // Auto-advance shortly after a preset option is picked (never on the last step).
  const advanceAfterChoice = useCallback(() => {
    if (isLast) return;
    clearTimeout(autoTimer.current);
    autoTimer.current = setTimeout(() => setStep((s) => s + 1), 200);
  }, [isLast]);

  // 복수 선택: '해당 없음/모름'(none)은 다른 항목과 함께 고를 수 없다.
  const toggleMulti = (value: string) => {
    const prev = Array.isArray(currentValue) ? (currentValue as string[]) : [];
    let next: string[];
    if (value === 'none') {
      next = prev.includes('none') ? [] : ['none'];
    } else {
      const without = prev.filter((v) => v !== 'none');
      next = without.includes(value) ? without.filter((v) => v !== value) : [...without, value];
    }
    setAnswer(config.key, next as never);
  };

  const choose = (value: string | boolean) => {
    setAnswer(config.key, value as never);
    advanceAfterChoice();
  };

  // Keyboard: 1-9 picks an option, Enter goes next, ArrowLeft goes back.
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || e.isComposing) return;
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === 'TEXTAREA' || target.tagName === 'INPUT')) return;

      // 안내 확인 전에는 Enter 로 확인만 받고, 숫자·방향키는 아직 보이지 않는 질문에 닿지 않게 막는다.
      if (!acknowledged) {
        if (e.key === 'Enter' && target?.tagName !== 'BUTTON') setAcknowledged(true);
        return;
      }

      if (/^[1-9]$/.test(e.key)) {
        const idx = Number(e.key) - 1;
        if (config.type === 'choice') {
          const opt = stepOptions[idx];
          if (opt) choose(opt.value);
        } else if (config.type === 'multi') {
          const opt = stepOptions[idx];
          if (opt) toggleMulti(opt.value);
        } else if (config.type === 'yesno' && idx < 2) {
          choose(idx === 0);
        }
      } else if (e.key === 'Enter') {
        if (target?.tagName === 'BUTTON') return; // the focused button handles it
        handleNext();
      } else if (e.key === 'ArrowLeft') {
        handlePrev();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  });

  return (
    <AppShell variant="dark" hideSituation>
      <div className={styles.wizard}>
        <div className={styles.layout}>
        <div className={styles.card}>
          <ProgressBar total={wizardSteps.length} current={step} />

          {config.type === 'choice' && (
            <QuestionCard
              key={config.key}
              eyebrow={config.eyebrow}
              question={stepQuestion}
              options={stepOptions}
              selected={currentValue as string | undefined}
              onSelect={(value) => setAnswer(config.key, value as never)}
              onChoose={advanceAfterChoice}
              notePlaceholder={config.notePlaceholder}
            />
          )}

          {config.type === 'yesno' && (
            <YesNoCard
              eyebrow={config.eyebrow}
              question={stepQuestion}
              selected={currentValue as boolean | undefined}
              onSelect={(value) => setAnswer(config.key, value as never)}
              onChoose={advanceAfterChoice}
            />
          )}

          {config.type === 'multi' && (
            <MultiSelectCard
              eyebrow={config.eyebrow}
              question={stepQuestion}
              hint={config.hint}
              options={stepOptions}
              selected={Array.isArray(currentValue) ? (currentValue as string[]) : []}
              onToggle={toggleMulti}
            />
          )}

          {config.type === 'text' && (
            <DescriptionStep
              eyebrow={config.eyebrow}
              question={stepQuestion}
              value={(currentValue as string | undefined) ?? ''}
              onChange={(value) => setAnswer(config.key, value as never)}
            />
          )}

          <WizardNav
            onPrev={handlePrev}
            onNext={handleNext}
            prevDisabled={step === 0}
            nextDisabled={nextDisabled}
            nextLabel="다음"
            hideNext={isLast && !isMobile}
          />
        </div>

        <div ref={summaryRef}>
          <SummaryPanel
            onJump={(key) => {
              cancelAutoAdvance();
              const i = stepIndex(key);
              if (i >= 0) {
                setStep(i);
                if (isMobile) window.scrollTo({ top: 0, behavior: 'smooth' });
              }
            }}
            onSubmit={() => navigate('/loading')}
          />
        </div>
        </div>
      </div>

      {!acknowledged && <NoticeCard onConfirm={() => setAcknowledged(true)} />}

      <SiteFooter />
    </AppShell>
  );
}
