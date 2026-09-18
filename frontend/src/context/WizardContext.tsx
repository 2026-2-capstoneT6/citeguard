import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import type { ConsultationRequest, ConsultationResponse } from '../types/api';

export const WIZARD_STEP_ORDER = [
  'signal',
  'road_type',
  'accident_type',
  'weather',
  'my_vehicle',
  'my_movement',
  'other_vehicle',
  'other_movement',
  'has_injury',
  'has_dashcam',
  'description',
] as const satisfies readonly (keyof ConsultationRequest)[];

export type WizardAnswers = Partial<ConsultationRequest>;

interface WizardContextValue {
  answers: WizardAnswers;
  setAnswer: <K extends keyof ConsultationRequest>(key: K, value: ConsultationRequest[K]) => void;
  isComplete: boolean;
  asRequest: () => ConsultationRequest | null;
  result: ConsultationResponse | null;
  setResult: (result: ConsultationResponse | null) => void;
  reset: () => void;
}

const WizardContext = createContext<WizardContextValue | null>(null);

export function WizardProvider({ children }: { children: ReactNode }) {
  const [answers, setAnswers] = useState<WizardAnswers>({});
  const [result, setResult] = useState<ConsultationResponse | null>(null);

  const setAnswer = useCallback<WizardContextValue['setAnswer']>((key, value) => {
    setAnswers((prev) => ({ ...prev, [key]: value }));
  }, []);

  const reset = useCallback(() => {
    setAnswers({});
    setResult(null);
  }, []);

  const isComplete = useMemo(
    () => WIZARD_STEP_ORDER.every((key) => answers[key] !== undefined && answers[key] !== ''),
    [answers],
  );

  const asRequest = useCallback((): ConsultationRequest | null => {
    if (!isComplete) return null;
    return answers as ConsultationRequest;
  }, [answers, isComplete]);

  const value = useMemo(
    () => ({ answers, setAnswer, isComplete, asRequest, result, setResult, reset }),
    [answers, setAnswer, isComplete, asRequest, result, reset],
  );

  return <WizardContext.Provider value={value}>{children}</WizardContext.Provider>;
}

export function useWizard(): WizardContextValue {
  const ctx = useContext(WizardContext);
  if (!ctx) throw new Error('useWizard must be used within a WizardProvider');
  return ctx;
}
