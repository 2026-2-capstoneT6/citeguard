import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import AppShell from '../components/layout/AppShell';
import SideNav from '../components/layout/SideNav';
import ProgressBar from '../components/wizard/ProgressBar';
import QuestionCard from '../components/wizard/QuestionCard';
import YesNoCard from '../components/wizard/YesNoCard';
import MultiSelectCard from '../components/wizard/MultiSelectCard';
import DescriptionStep from '../components/wizard/DescriptionStep';
import WizardNav from '../components/wizard/WizardNav';
import NoticeCard from '../components/wizard/NoticeCard';
import { useWizard } from '../context/WizardContext';
import { ConsultationError, initiateConsultation } from '../lib/api';
import { directRequest } from '../lib/directChat';
import type { ConsultationRequest } from '../types/api';
import { resolveStep, visibleSteps } from '../data/wizardSteps';
import styles from './WizardPage.module.css';

export default function WizardPage() {
  const navigate = useNavigate();
  const { answers, setAnswer, isComplete, asRequest, setConsultationId, reset, restore } = useWizard();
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

  const handleNext = () => {
    if (nextDisabled) return;
    cancelAutoAdvance();
    if (isLast) {
      // 입력 요약 패널을 없앴으므로 마지막 단계의 버튼이 곧 제출이다. 빠진 답이 있으면 그 질문으로 돌아간다.
      if (isComplete) void submitWizard();
      else {
        const missing = wizardSteps.findIndex((st) => {
          const v = answers[st.key];
          return st.type !== 'text' && (v === undefined || v === '' || (Array.isArray(v) && v.length === 0));
        });
        if (missing >= 0) setStep(missing);
      }
      return;
    }
    setStep((s) => s + 1);
  };

  // 위저드 없이 채팅으로 바로 시작: 적은 문장만으로 상담을 만들고 곧장 결과(채팅) 화면으로 간다.
  const [chatText, setChatText] = useState('');
  const [chatBusy, setChatBusy] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  // 화면이 위로 사라지는 동안(LEAVE_MS) 상담을 만들고, 둘 다 끝나면 채팅 화면으로 넘어간다. 로딩 화면은 거치지 않는다.
  const [leaving, setLeaving] = useState(false);
  const LEAVE_MS = 380;
  const begin = async (request: ConsultationRequest, onReady: (id: string) => void) => {
    if (chatBusy) return;
    setChatBusy(true);
    setChatError(null);
    setLeaving(true);
    try {
      const [{ consultationId }] = await Promise.all([
        initiateConsultation(request),
        new Promise((r) => setTimeout(r, LEAVE_MS)),
      ]);
      onReady(consultationId);
      navigate('/results');
    } catch (err) {
      setChatError(err instanceof ConsultationError ? err.apiError.message : '상담을 시작하지 못했어요. 잠시 후 다시 시도해 주세요.');
      setChatBusy(false);
      setLeaving(false);
    }
  };

  // 위저드 마지막 단계의 '판례 결과 보기'
  const submitWizard = () => {
    const request = asRequest();
    if (!request) return;
    return begin(request, setConsultationId);
  };

  const startChat = (e: React.FormEvent) => {
    e.preventDefault();
    const text = chatText.trim();
    if (!text) return;
    void begin(directRequest(text), (id) => restore({ description: text, direct: true }, id));
  };

  const startNew = () => {
    cancelAutoAdvance();
    reset();
    setStep(0);
    setChatText('');
    setChatError(null);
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
    <AppShell variant="dark" hideSituation hideTopbar>
      <div className={styles.start}>
        <SideNav onNew={startNew} />
        <main className={styles.main}>
          <div className={`${styles.column} ${leaving ? styles.leaving : ''}`}>
            <header className={styles.greeting}>
              <h1 className={styles.greetingTitle}>어떤 사고를 겪으셨나요?</h1>
              <p className={styles.greetingSub}>몇 가지만 고르면 상황에 맞는 판례를 찾아 검증해서 보여드려요.</p>
            </header>

            <div className={styles.card} data-step-type={config.type}>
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
                nextDisabled={nextDisabled || chatBusy}
                nextLabel={isLast ? '판례 결과 보기' : '다음'}
              />
            </div>

            <form className={styles.composer} onSubmit={startChat}>
              <input
                type="text"
                value={chatText}
                onChange={(e) => setChatText(e.target.value)}
                placeholder="채팅으로 바로 시작하기 · 사고 상황을 그대로 적어 주세요"
                aria-label="채팅으로 바로 시작하기"
                maxLength={1000}
                disabled={chatBusy}
              />
              <button type="submit" aria-label="전송" disabled={chatBusy || chatText.trim() === ''}>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 19V5M5 12l7-7 7 7" />
                </svg>
              </button>
            </form>
            {chatError ? (
              <p className={styles.composerError} role="alert">{chatError}</p>
            ) : (
              <p className={styles.composerNote}>질문에 답하지 않아도 돼요. 다만 위 질문에 답하면 더 맞는 판례를 찾을 수 있어요.</p>
            )}
          </div>
        </main>
      </div>

      {!acknowledged && <NoticeCard onConfirm={() => setAcknowledged(true)} />}
    </AppShell>
  );
}
