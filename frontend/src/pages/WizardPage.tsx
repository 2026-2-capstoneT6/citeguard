import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import AppShell from '../components/layout/AppShell';
import SiteFooter from '../components/layout/SiteFooter';
import ProgressBar from '../components/wizard/ProgressBar';
import QuestionCard from '../components/wizard/QuestionCard';
import YesNoCard from '../components/wizard/YesNoCard';
import DescriptionStep from '../components/wizard/DescriptionStep';
import WizardNav from '../components/wizard/WizardNav';
import { useWizard } from '../context/WizardContext';
import { wizardSteps } from '../data/wizardSteps';
import styles from './WizardPage.module.css';

export default function WizardPage() {
  const navigate = useNavigate();
  const { answers, setAnswer } = useWizard();
  const [step, setStep] = useState(0);

  const config = wizardSteps[step];
  const isLast = step === wizardSteps.length - 1;
  const currentValue = answers[config.key];

  // The free-text step is optional, so "next" is always enabled there.
  const nextDisabled =
    config.type === 'text'
      ? false
      : config.type === 'yesno'
        ? currentValue === undefined
        : !currentValue || String(currentValue).trim() === '';

  const autoTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const cancelAutoAdvance = () => clearTimeout(autoTimer.current);
  useEffect(() => () => clearTimeout(autoTimer.current), []);

  const handleNext = () => {
    if (nextDisabled) return;
    cancelAutoAdvance();
    if (isLast) {
      navigate('/loading');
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

      if (/^[1-9]$/.test(e.key)) {
        const idx = Number(e.key) - 1;
        if (config.type === 'choice') {
          const opt = config.options?.[idx];
          if (opt) choose(opt.value);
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
    <AppShell variant="dark">
      <div className={styles.wizard}>
        <div className={styles.card}>
          <ProgressBar total={wizardSteps.length} current={step} />

          {config.type === 'choice' && (
            <QuestionCard
              eyebrow={config.eyebrow}
              question={config.question}
              options={config.options ?? []}
              selected={currentValue as string | undefined}
              onSelect={(value) => setAnswer(config.key, value as never)}
              onChoose={advanceAfterChoice}
              notePlaceholder={config.notePlaceholder}
            />
          )}

          {config.type === 'yesno' && (
            <YesNoCard
              eyebrow={config.eyebrow}
              question={config.question}
              selected={currentValue as boolean | undefined}
              onSelect={(value) => setAnswer(config.key, value as never)}
              onChoose={advanceAfterChoice}
            />
          )}

          {config.type === 'text' && (
            <DescriptionStep
              eyebrow={config.eyebrow}
              question={config.question}
              value={(currentValue as string | undefined) ?? ''}
              onChange={(value) => setAnswer(config.key, value as never)}
            />
          )}

          <WizardNav
            onPrev={handlePrev}
            onNext={handleNext}
            prevDisabled={step === 0}
            nextDisabled={nextDisabled}
            nextLabel={isLast ? '결과 보기' : '다음'}
          />
        </div>
      </div>

      <SiteFooter />
    </AppShell>
  );
}
