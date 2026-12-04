import type {
  AccidentType,
  MovementType,
  RoadType,
  SignalState,
  VehicleType,
  RoadWidth,
  FirstEntry,
  Centerline,
  InjuryParty,
  Violation,
  WeatherType,
} from '../types/api';

export interface WizardOption<T extends string> {
  value: T;
  label: string;
}

export const signalOptions: WizardOption<SignalState>[] = [
  { value: 'green', label: '초록불(직진 신호)이었어요' },
  { value: 'green_arrow', label: '좌회전 신호(녹색 화살표)였어요' },
  { value: 'yellow', label: '노란불이었어요' },
  { value: 'red', label: '빨간불이었어요' },
  { value: 'flashing', label: '점멸 신호(황색·적색 점멸)였어요' },
  { value: 'none', label: '신호가 없었어요' },
  { value: 'unknown', label: '모르겠어요 / 기억나지 않아요' },
];

/** 1단계: 도로 큰 분류. '교차로'를 고르면 다음에 세부 교차로를 묻는다 (화면 전용 값, 서버로는 보내지 않음). */
export const roadGroupOptions: WizardOption<string>[] = [
  { value: 'intersection', label: '교차로' },
  { value: 'straight_road', label: '직선 도로' },
  { value: 'crosswalk', label: '횡단보도 부근' },
  { value: 'alley', label: '골목길' },
  { value: 'parking_lot', label: '주차장' },
  { value: 'highway', label: '고속도로' },
];

/** 2단계(추가 질문): 어떤 교차로였는지. 이 값이 그대로 road_type 이 된다. */
export const intersectionKindOptions: WizardOption<RoadType>[] = [
  { value: 'intersection_signal', label: '신호가 있는 교차로' },
  { value: 'intersection_no_signal', label: '신호가 없는 교차로' },
  { value: 'intersection_unprotected', label: '비보호 교차로' },
  { value: 'roundabout', label: '회전교차로' },
];

export const INTERSECTION_TYPES = intersectionKindOptions.map((o) => o.value as string);

export const accidentTypeOptions: WizardOption<AccidentType>[] = [
  { value: 'rear_end', label: '추돌 (앞뒤 차량 간 충돌)' },
  { value: 'head_on', label: '정면충돌' },
  { value: 'side_impact', label: '측면충돌' },
  { value: 'sideswipe', label: '접촉 (스치듯 부딪힘)' },
  { value: 'door_open', label: '문 개방 중 접촉' },
];

export const weatherOptions: WizardOption<WeatherType>[] = [
  { value: 'clear', label: '맑음' },
  { value: 'rain', label: '비가 내리고 있었어요' },
  { value: 'snow', label: '눈이 내리고 있었어요' },
  { value: 'fog', label: '안개가 껴 있었어요' },
  { value: 'icy', label: '노면이 얼어 있었어요 (결빙·빙판)' },
];

export const movementOptions: WizardOption<MovementType>[] = [
  { value: 'straight', label: '직진 중이었어요' },
  { value: 'left_turn', label: '좌회전 중이었어요' },
  { value: 'right_turn', label: '우회전 중이었어요' },
  { value: 'u_turn', label: '유턴 중이었어요' },
  { value: 'lane_change', label: '차선을 변경하는 중이었어요' },
  { value: 'reversing', label: '후진하는 중이었어요' },
  { value: 'stopped', label: '정차·정지해 있었어요' },
  { value: 'starting', label: '정차했다가 막 출발하는 중이었어요' },
  { value: 'parked', label: '주차되어 있었어요' },
];

// 차종이 보행자일 때 쓰는 보기 (좌회전·후진 같은 차량용 보기는 의미가 없다)
export const pedestrianMovementOptions: WizardOption<MovementType>[] = [
  { value: 'crossing_crosswalk', label: '횡단보도를 건너는 중이었어요' },
  { value: 'jaywalking', label: '무단횡단 중이었어요' },
  { value: 'on_sidewalk', label: '보도를 걷고 있었어요' },
  { value: 'on_roadway', label: '차도를 걷고 있었어요' },
  { value: 'stopped', label: '서 있었어요 (정지)' },
];

// 상대 차량 종류
export const vehicleTypeOptions: WizardOption<VehicleType>[] = [
  { value: 'car', label: '승용차' },
  { value: 'van_bus', label: '승합차·버스' },
  { value: 'truck', label: '화물차' },
  { value: 'motorcycle', label: '오토바이' },
  { value: 'bicycle', label: '자전거' },
  { value: 'pm', label: '전동킥보드 등 개인형 이동장치(PM)' },
  { value: 'pedestrian', label: '보행자' },
];

// 내 상태: 사용자가 보행자일 수도 있어서 '차량 종류'가 아니라 '어떤 상태였는지'로 묻는다.
export const myStateOptions: WizardOption<VehicleType>[] = [
  { value: 'car', label: '승용차를 운전 중이었어요' },
  { value: 'van_bus', label: '승합차·버스를 운전(탑승) 중이었어요' },
  { value: 'truck', label: '화물차를 운전 중이었어요' },
  { value: 'motorcycle', label: '오토바이를 타고 있었어요' },
  { value: 'bicycle', label: '자전거를 타고 있었어요' },
  { value: 'pm', label: '전동킥보드 등 개인형 이동장치(PM)를 타고 있었어요' },
  { value: 'pedestrian', label: '걸어가고 있었어요 (보행자)' },
];

export const roadWidthOptions: WizardOption<RoadWidth>[] = [
  { value: 'mine_wider', label: '내 쪽 도로가 더 넓었어요' },
  { value: 'other_wider', label: '상대 쪽 도로가 더 넓었어요' },
  { value: 'similar', label: '비슷한 폭이었어요' },
  { value: 'unknown', label: '모르겠어요' },
];

export const firstEntryOptions: WizardOption<FirstEntry>[] = [
  { value: 'me', label: '제가 먼저 교차로에 들어갔어요' },
  { value: 'other', label: '상대가 먼저 들어왔어요' },
  { value: 'simultaneous', label: '거의 동시에 들어갔어요' },
  { value: 'unknown', label: '모르겠어요' },
];

export const centerlineOptions: WizardOption<Centerline>[] = [
  { value: 'yes', label: '중앙선이 있었어요' },
  { value: 'no', label: '중앙선이 없었어요' },
  { value: 'unknown', label: '모르겠어요' },
];

export const injuryPartyOptions: WizardOption<InjuryParty>[] = [
  { value: 'none', label: '다친 사람은 없어요' },
  { value: 'me', label: '저만 다쳤어요' },
  { value: 'other', label: '상대방만 다쳤어요' },
  { value: 'both', label: '저도 상대방도 다쳤어요' },
];

// 해당 없는 경우가 대부분이라 '해당 없음 / 모름'을 맨 위(1번)에 둔다.
export const violationOptions: WizardOption<Violation>[] = [
  { value: 'none', label: '해당 없음 / 모름' },
  { value: 'drunk', label: '음주' },
  { value: 'speeding', label: '과속' },
  { value: 'centerline_violation', label: '중앙선 침범' },
  { value: 'signal_violation', label: '신호 위반' },
  { value: 'phone_use', label: '휴대폰 사용' },
  { value: 'unlicensed', label: '무면허' },
];
