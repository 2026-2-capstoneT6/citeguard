import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import type { ConsultationRequest } from '../types/api';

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
  /** Set once the POST /api/consultations (stream:true) handshake returns its 202 id. */
  consultationId: string | null;
  setConsultationId: (id: string | null) => void;
  reset: () => void;
}

const WizardContext = createContext<WizardContextValue | null>(null);

export function WizardProvider({ children }: { children: ReactNode }) {
  const [answers, setAnswers] = useState<WizardAnswers>({});
  const [consultationId, setConsultationId] = useState<string | null>(null);

  const setAnswer = useCallback<WizardContextValue['setAnswer']>((key, value) => {
    setAnswers((prev) => ({ ...prev, [key]: value }));
  }, []);

  const reset = useCallback(() => {
    setAnswers({});
    setConsultationId(null);
  }, []);

  // `description` is the optional free-text step — everything else must be answered.
  const isComplete = useMemo(
    () =>
      WIZARD_STEP_ORDER.filter((key) => key !== 'description').every(
        (key) => answers[key] !== undefined && answers[key] !== '',
      ),
    [answers],
  );

  const asRequest = useCallback((): ConsultationRequest | null => {
    if (!isComplete) return null;
    return { ...answers, description: answers.description ?? '' } as ConsultationRequest;
  }, [answers, isComplete]);

  const value = useMemo(
    () => ({ answers, setAnswer, isComplete, asRequest, consultationId, setConsultationId, reset }),
    [answers, setAnswer, isComplete, asRequest, consultationId, reset],
  );

  return <WizardContext.Provider value={value}>{children}</WizardContext.Provider>;
}

export function useWizard(): WizardContextValue {
  const ctx = useContext(WizardContext);
  if (!ctx) throw new Error('useWizard must be used within a WizardProvider');
  return ctx;
}
