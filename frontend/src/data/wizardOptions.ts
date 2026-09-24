import type {
  AccidentType,
  MovementType,
  RoadType,
  SignalState,
  VehicleType,
  WeatherType,
} from '../types/api';

export interface WizardOption<T extends string> {
  value: T;
  label: string;
}

export const signalOptions: WizardOption<SignalState>[] = [
  { value: 'green', label: '초록불(진행 신호)이었어요' },
  { value: 'yellow', label: '노란불이었어요' },
  { value: 'red', label: '빨간불이었어요' },
  { value: 'none', label: '신호가 아예 없는 구간이었어요' },
];

export const roadTypeOptions: WizardOption<RoadType>[] = [
  { value: 'intersection_signal', label: '신호가 있는 교차로' },
  { value: 'intersection_no_signal', label: '신호가 없는 교차로' },
  { value: 'intersection_unprotected', label: '비보호 교차로' },
  { value: 'straight_road', label: '직선 도로' },
  { value: 'crosswalk', label: '횡단보도 부근' },
  { value: 'alley', label: '골목길' },
  { value: 'parking_lot', label: '주차장' },
  { value: 'highway', label: '고속도로' },
];

export const accidentTypeOptions: WizardOption<AccidentType>[] = [
  { value: 'rear_end', label: '추돌사고 (뒤에서 받힘)' },
  { value: 'head_on', label: '정면충돌' },
  { value: 'side_impact', label: '측면충돌' },
  { value: 'lane_change', label: '차선변경 중 충돌' },
  { value: 'left_turn', label: '좌회전 중 충돌' },
  { value: 'right_turn', label: '우회전 중 충돌' },
  { value: 'u_turn', label: '유턴 중 충돌' },
  { value: 'reversing', label: '후진 중 충돌' },
  { value: 'pedestrian', label: '보행자와의 사고' },
  { value: 'door_open', label: '문 개방 중 접촉사고' },
];

export const weatherOptions: WizardOption<WeatherType>[] = [
  { value: 'clear', label: '맑음' },
  { value: 'rain', label: '비가 내리고 있었어요' },
  { value: 'snow', label: '눈이 내리고 있었어요' },
  { value: 'fog', label: '안개가 껴 있었어요' },
  { value: 'night', label: '야간이라 어두웠어요' },
];

export const movementOptions: WizardOption<MovementType>[] = [
  { value: 'straight', label: '직진 중이었어요' },
  { value: 'left_turn', label: '좌회전 중이었어요' },
  { value: 'right_turn', label: '우회전 중이었어요' },
  { value: 'u_turn', label: '유턴 중이었어요' },
  { value: 'lane_change', label: '차선을 변경하는 중이었어요' },
  { value: 'reversing', label: '후진하는 중이었어요' },
  { value: 'stopped', label: '정차·정지해 있었어요' },
  { value: 'parked', label: '주차되어 있었어요' },
];

export const vehicleTypeOptions: WizardOption<VehicleType>[] = [
  { value: 'car', label: '승용차' },
  { value: 'truck', label: '화물차' },
  { value: 'motorcycle', label: '오토바이' },
  { value: 'bicycle', label: '자전거' },
  { value: 'pedestrian', label: '보행자' },
];
