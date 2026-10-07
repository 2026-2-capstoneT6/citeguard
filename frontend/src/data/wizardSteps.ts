import type { ConsultationRequest } from '../types/api';
import {
  accidentTypeOptions,
  movementOptions,
  roadTypeOptions,
  signalOptions,
  vehicleTypeOptions,
  weatherOptions,
  type WizardOption,
} from './wizardOptions';

export type WizardStepType = 'choice' | 'yesno' | 'text';

export interface WizardStepConfig {
  key: keyof ConsultationRequest;
  type: WizardStepType;
  eyebrow: string;
  question: string;
  options?: WizardOption<string>[];
  notePlaceholder?: string;
}

export const wizardSteps: WizardStepConfig[] = [
  {
    key: 'signal',
    type: 'choice',
    eyebrow: '질문 1 · 신호 상태',
    question: '사고 당시 신호는 어떤 상태였나요?',
    options: signalOptions,
    notePlaceholder: '예) 점멸 신호였어요',
  },
  {
    key: 'road_type',
    type: 'choice',
    eyebrow: '질문 2 · 도로 형태',
    question: '사고는 어떤 도로에서 발생했나요?',
    options: roadTypeOptions,
    notePlaceholder: '예) 회전교차로였어요',
  },
  {
    key: 'accident_type',
    type: 'choice',
    eyebrow: '질문 3 · 사고 유형',
    question: '어떤 유형의 사고였나요?',
    options: accidentTypeOptions,
    notePlaceholder: '예) 주차된 차를 접촉했어요',
  },
  {
    key: 'weather',
    type: 'choice',
    eyebrow: '질문 4 · 기상/환경',
    question: '사고 당시 날씨나 시야 상태는 어땠나요?',
    options: weatherOptions,
    notePlaceholder: '예) 역광이 심해서 시야가 안 좋았어요',
  },
  {
    key: 'my_vehicle',
    type: 'choice',
    eyebrow: '질문 5 · 내 차량 종류',
    question: '귀하의 차량은 어떤 종류였나요?',
    options: vehicleTypeOptions,
    notePlaceholder: '예) 견인차 등 특수차량이었어요',
  },
  {
    key: 'my_movement',
    type: 'choice',
    eyebrow: '질문 6 · 내 차량 진행 방향',
    question: '사고 당시 귀하의 차량은 어떻게 움직이고 있었나요?',
    options: movementOptions,
    notePlaceholder: '예) 신호 대기 중 뒤에서 밀려서 부딪혔어요',
  },
  {
    key: 'other_vehicle',
    type: 'choice',
    eyebrow: '질문 7 · 상대 차량 종류',
    question: '상대 차량은 어떤 종류였나요?',
    options: vehicleTypeOptions,
    notePlaceholder: '예) 견인차 등 특수차량이었어요',
  },
  {
    key: 'other_movement',
    type: 'choice',
    eyebrow: '질문 8 · 상대 차량 진행 방향',
    question: '사고 당시 상대 차량은 어떻게 움직이고 있었나요?',
    options: movementOptions,
    notePlaceholder: '예) 갑자기 끼어들었어요',
  },
  {
    key: 'has_injury',
    type: 'yesno',
    eyebrow: '질문 9 · 부상 여부',
    question: '사고로 인한 부상이 있었나요?',
  },
  {
    key: 'has_dashcam',
    type: 'yesno',
    eyebrow: '질문 10 · 블랙박스',
    question: '사고 당시 블랙박스 영상이 있나요?',
  },
  {
    key: 'description',
    type: 'text',
    eyebrow: '질문 11 · 상황 설명 (선택)',
    question: '추가로 설명하고 싶은 사고 상황을 알려주세요.',
  },
];
