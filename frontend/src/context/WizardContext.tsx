import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import type { ConsultationRequest } from '../types/api';
import { visibleSteps } from '../data/wizardSteps';
import { INTERSECTION_TYPES } from '../data/wizardOptions';

export const WIZARD_STEP_ORDER = [
  'signal',
  'road_type',
  'accident_type',
  'weather',
  'is_night',
  'my_vehicle',
  'my_movement',
  'other_vehicle',
  'other_movement',
  'injury_party',
  'my_violations',
  'other_violations',
  'description',
] as const satisfies readonly (keyof ConsultationRequest)[];

const BONUS_KEYS: (keyof ConsultationRequest)[] = ['road_width', 'first_entry', 'centerline'];

/** 화면 전용 값 road_group('교차로' 같은 큰 분류)을 함께 담는다. 서버 요청에는 들어가지 않는다. */
export type WizardAnswers = Partial<ConsultationRequest> & {
  road_group?: string;
  /** 위저드 없이 채팅으로 바로 시작한 상담. 이때는 description 만 채워져 있다. 서버 요청에는 들어가지 않는다. */
  direct?: boolean;
};

interface WizardContextValue {
  answers: WizardAnswers;
  setAnswer: <K extends keyof WizardAnswers>(key: K, value: WizardAnswers[K]) => void;
  isComplete: boolean;
  asRequest: () => ConsultationRequest | null;
  /** Set once the POST /api/consultations (stream:true) handshake returns its 202 id. */
  consultationId: string | null;
  setConsultationId: (id: string | null) => void;
  reset: () => void;
  /** 저장해 둔 지난 상담을 다시 열 때: 입력값과 상담 번호를 한 번에 되돌린다. */
  restore: (answers: WizardAnswers, consultationId: string) => void;
}

const WizardContext = createContext<WizardContextValue | null>(null);

export function WizardProvider({ children }: { children: ReactNode }) {
  const [answers, setAnswers] = useState<WizardAnswers>({});
  const [consultationId, setConsultationId] = useState<string | null>(null);

  const setAnswer = useCallback<WizardContextValue['setAnswer']>((key, value) => {
    setAnswers((prev) => {
      const next = { ...prev, [key]: value };
      // 보행자 ↔ 차량이 바뀌면 보기가 달라지므로 이전 진행 방향 답은 지운다.
      const movementKey = key === 'my_vehicle' ? 'my_movement' : key === 'other_vehicle' ? 'other_movement' : null;
      if (movementKey && (prev[key] === 'pedestrian') !== (value === 'pedestrian')) delete next[movementKey];
      // 도로 큰 분류: 교차로가 아니면 그 값이 곧 road_type. 교차로면 세부 교차로를 다시 고르게 한다.
      if (key === 'road_group') {
        if (value !== 'intersection') next.road_type = value as string;
        else if (!INTERSECTION_TYPES.includes(prev.road_type as string)) delete next.road_type;
      }
      return next;
    });
  }, []);

  const reset = useCallback(() => {
    setAnswers({});
    setConsultationId(null);
  }, []);

  const restore = useCallback((saved: WizardAnswers, id: string) => {
    setAnswers(saved);
    setConsultationId(id);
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
    // 지금 조건에서 보이지 않는 번외 질문의 옛 답변은 보내지 않는다.
    const shown = new Set(visibleSteps(answers).map((st) => st.key));
    const cleaned = Object.fromEntries(
      Object.entries(answers).filter(
        ([k]) => k !== 'road_group' && (!BONUS_KEYS.includes(k as never) || shown.has(k as never)),
      ),
    );
    return {
      ...cleaned,
      has_injury: answers.injury_party !== 'none',
      description: answers.description ?? '',
    } as ConsultationRequest;
  }, [answers, isComplete]);

  const value = useMemo(
    () => ({ answers, setAnswer, isComplete, asRequest, consultationId, setConsultationId, reset, restore }),
    [answers, setAnswer, isComplete, asRequest, consultationId, reset, restore],
  );

  return <WizardContext.Provider value={value}>{children}</WizardContext.Provider>;
}

export function useWizard(): WizardContextValue {
  const ctx = useContext(WizardContext);
  if (!ctx) throw new Error('useWizard must be used within a WizardProvider');
  return ctx;
}
