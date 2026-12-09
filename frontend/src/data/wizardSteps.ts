import type { WizardAnswers } from '../context/WizardContext';
import {
  accidentTypeOptions,
  centerlineOptions,
  firstEntryOptions,
  injuryPartyOptions,
  violationOptions,
  roadWidthOptions,
  movementOptions,
  pedestrianMovementOptions,
  myStateOptions,
  roadGroupOptions,
  intersectionKindOptions,
  signalOptions,
  vehicleTypeOptions,
  weatherOptions,
  type WizardOption,
} from './wizardOptions';

export type WizardStepType = 'choice' | 'yesno' | 'text' | 'multi';

export interface WizardStepConfig {
  key: keyof WizardAnswers;
  type: WizardStepType;
  eyebrow: string;
  question: string;
  options?: WizardOption<string>[];
  notePlaceholder?: string;
  /** 보기 위에 붙는 작은 안내 문구 (multi 전용). */
  hint?: string;
  /** 번외 질문: 이 조건을 만족할 때만 보여준다. 없으면 항상 보인다. */
  showIf?: (answers: WizardAnswers) => boolean;
  /** 앞선 답변에 따라 보기·질문 문구가 달라질 때 쓴다 (예: 보행자용 진행 방향). */
  optionsFor?: (answers: WizardAnswers) => WizardOption<string>[];
  questionFor?: (answers: WizardAnswers) => string;
}

/** 현재 답변 기준으로 실제 화면에 쓰이는 보기·질문 문구를 돌려준다. */
export const resolveStep = (step: WizardStepConfig, answers: WizardAnswers) => ({
  options: step.optionsFor?.(answers) ?? step.options ?? [],
  question: step.questionFor?.(answers) ?? step.question,
});

/** 현재 답변 기준으로 실제 화면에 나오는 단계만 골라낸다. */
export const visibleSteps = (answers: WizardAnswers): WizardStepConfig[] =>
  wizardSteps.filter((s) => !s.showIf || s.showIf(answers));

export const wizardSteps: WizardStepConfig[] = [
  {
    key: 'signal',
    type: 'choice',
    eyebrow: '질문 1 · 신호 상태',
    question: '사고 당시 내 차량 진행 방향의 신호는 어떤 상태였나요?',
    options: signalOptions,
    notePlaceholder: '예) 점멸 신호였어요',
  },
  {
    key: 'road_group',
    type: 'choice',
    eyebrow: '질문 2 · 도로 형태',
    question: '사고는 어떤 도로에서 발생했나요?',
    options: roadGroupOptions,
    notePlaceholder: '예) 철길 건널목이었어요',
  },
  {
    // 교차로를 고른 경우에만: 어떤 교차로였는지 (고르면 road_type 이 된다)
    key: 'road_type',
    type: 'choice',
    eyebrow: '추가 질문 2-1 · 교차로 종류',
    question: '어떤 교차로였나요?',
    options: intersectionKindOptions,
    showIf: (a) => a.road_group === 'intersection',
  },
  {
    key: 'road_width',
    type: 'choice',
    eyebrow: '추가 질문 2-2 · 도로 폭',
    question: '신호 없는 교차로에서, 어느 쪽 도로가 더 넓었나요?',
    options: roadWidthOptions,
    notePlaceholder: '예) 내 쪽은 골목, 상대 쪽은 큰길이었어요',
    showIf: (a) => a.road_type === 'intersection_no_signal',
  },
  {
    key: 'first_entry',
    type: 'choice',
    eyebrow: '추가 질문 2-3 · 먼저 진입',
    question: '교차로에는 누가 먼저 진입했나요?',
    options: firstEntryOptions,
    notePlaceholder: '예) 상대가 속도를 줄이지 않고 들어왔어요',
    showIf: (a) => a.road_type === 'intersection_no_signal',
  },
  {
    key: 'centerline',
    type: 'choice',
    eyebrow: '추가 질문 2-1 · 중앙선',
    question: '직선 도로에 중앙선이 있었나요?',
    options: centerlineOptions,
    notePlaceholder: '예) 점선 중앙선이었어요',
    showIf: (a) => a.road_type === 'straight_road',
  },
  {
    key: 'accident_type',
    type: 'choice',
    eyebrow: '질문 3 · 충돌 형태',
    question: '차량끼리 어떤 형태로 부딪혔나요?',
    options: accidentTypeOptions,
    notePlaceholder: '예) 주차된 차를 살짝 긁었어요',
  },
  {
    key: 'weather',
    type: 'choice',
    eyebrow: '질문 4 · 기상/환경',
    question: '사고 당시 날씨나 노면 상태는 어땠나요?',
    options: weatherOptions,
    notePlaceholder: '예) 역광이 심해서 시야가 안 좋았어요',
  },
  {
    key: 'is_night',
    type: 'yesno',
    eyebrow: '질문 5 · 야간 여부',
    question: '사고 당시 어두운 시간대(야간)였나요?',
  },
  {
    key: 'my_vehicle',
    type: 'choice',
    eyebrow: '질문 6 · 내 상태',
    question: '사고 당시 귀하는 어떤 상태였나요?',
    options: myStateOptions,
    notePlaceholder: '예) 견인차 등 특수차량을 운전 중이었어요',
  },
  {
    key: 'my_movement',
    type: 'choice',
    eyebrow: '질문 7 · 내 차량 진행 방향',
    question: '사고 당시 귀하의 차량은 어떻게 움직이고 있었나요?',
    options: movementOptions,
    optionsFor: (a) => (a.my_vehicle === 'pedestrian' ? pedestrianMovementOptions : movementOptions),
    questionFor: (a) =>
      a.my_vehicle === 'pedestrian'
        ? '사고 당시 귀하는 어떻게 움직이고 있었나요?'
        : '사고 당시 귀하의 차량은 어떻게 움직이고 있었나요?',
    notePlaceholder: '예) 신호 대기 중 뒤에서 밀려서 부딪혔어요',
  },
  {
    key: 'other_vehicle',
    type: 'choice',
    eyebrow: '질문 8 · 상대 차량 종류',
    question: '상대 차량은 어떤 종류였나요?',
    options: vehicleTypeOptions,
    notePlaceholder: '예) 견인차 등 특수차량이었어요',
  },
  {
    key: 'other_movement',
    type: 'choice',
    eyebrow: '질문 9 · 상대 차량 진행 방향',
    question: '사고 당시 상대 차량은 어떻게 움직이고 있었나요?',
    options: movementOptions,
    optionsFor: (a) => (a.other_vehicle === 'pedestrian' ? pedestrianMovementOptions : movementOptions),
    questionFor: (a) =>
      a.other_vehicle === 'pedestrian'
        ? '사고 당시 상대 보행자는 어떻게 움직이고 있었나요?'
        : '사고 당시 상대 차량은 어떻게 움직이고 있었나요?',
    notePlaceholder: '예) 갑자기 끼어들었어요',
  },
  {
    key: 'injury_party',
    type: 'choice',
    eyebrow: '질문 10 · 부상 여부',
    question: '이번 사고로 다친 사람이 있나요?',
    options: injuryPartyOptions,
    notePlaceholder: '예) 동승자가 다쳤어요',
  },
  {
    key: 'my_violations',
    type: 'multi',
    eyebrow: '질문 11 · 나의 위반 사항',
    question: '사고 당시 나에게 해당하는 것이 있나요? · 모두 선택',
    hint: '해당하는 것을 모두 골라주세요. 여러 개 선택할 수 있어요.',
    options: violationOptions,
  },
  {
    key: 'other_violations',
    type: 'multi',
    eyebrow: '질문 12 · 상대의 위반 사항',
    question: '사고 당시 상대에게 해당하는 것이 있나요? · 모두 선택',
    hint: '해당하는 것을 모두 골라주세요. 여러 개 선택할 수 있어요. 잘 모르면 "해당 없음 / 모름"을 골라주세요.',
    options: violationOptions,
  },
  {
    key: 'description',
    type: 'text',
    eyebrow: '질문 13 · 상황 설명 (선택)',
    question: '추가로 설명하고 싶은 사고 상황을 알려주세요.',
  },
];
