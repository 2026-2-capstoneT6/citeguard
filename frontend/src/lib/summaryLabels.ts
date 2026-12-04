import type { ConsultationRequest } from '../types/api';

// 오른쪽 '입력하신 사고 정보' 패널에 쓰는 짧은 표기.
// 보기 문장("~이었어요")은 요약에는 길어서, 값마다 짧은 말로 따로 둔다. 없으면 보기 문장/입력한 글을 그대로 쓴다.
const vehicle: Record<string, string> = {
  car: '승용차',
  van_bus: '승합차·버스',
  truck: '화물차',
  motorcycle: '오토바이',
  bicycle: '자전거',
  pm: '개인형 이동장치(PM)',
  pedestrian: '보행자',
};

const movement: Record<string, string> = {
  straight: '직진 중',
  left_turn: '좌회전 중',
  right_turn: '우회전 중',
  u_turn: '유턴 중',
  lane_change: '차선 변경 중',
  reversing: '후진 중',
  stopped: '정지',
  starting: '정차 후 출발 중',
  parked: '주차',
  crossing_crosswalk: '횡단보도 횡단 중',
  jaywalking: '무단횡단 중',
  on_sidewalk: '보도 보행',
  on_roadway: '차도 보행',
};

const violation: Record<string, string> = {
  drunk: '음주',
  speeding: '과속',
  centerline_violation: '중앙선 침범',
  signal_violation: '신호 위반',
  phone_use: '휴대폰 사용',
  unlicensed: '무면허',
  none: '해당 없음 / 모름',
};

export const shortLabels: Partial<Record<keyof ConsultationRequest, Record<string, string>>> = {
  signal: {
    green: '초록불(직진 신호)',
    green_arrow: '좌회전 신호',
    yellow: '노란불',
    red: '빨간불',
    flashing: '점멸 신호',
    none: '신호 없음',
    unknown: '모름',
  },
  road_type: {
    intersection_signal: '신호 있는 교차로',
    intersection_no_signal: '신호 없는 교차로',
    intersection_unprotected: '비보호 교차로',
    roundabout: '회전교차로',
    straight_road: '직선 도로',
    crosswalk: '횡단보도 부근',
    alley: '골목길',
    parking_lot: '주차장',
    highway: '고속도로',
  },
  road_width: { mine_wider: '내 쪽 도로가 더 넓음', other_wider: '상대 쪽 도로가 더 넓음', similar: '비슷한 폭', unknown: '모름' },
  first_entry: { me: '내가 먼저', other: '상대가 먼저', simultaneous: '거의 동시', unknown: '모름' },
  centerline: { yes: '있음', no: '없음', unknown: '모름' },
  accident_type: {
    rear_end: '추돌 (앞뒤 차량 간 충돌)',
    head_on: '정면충돌',
    side_impact: '측면충돌',
    sideswipe: '접촉 (스침)',
    door_open: '문 개방 중 접촉',
  },
  weather: { clear: '맑음', rain: '비', snow: '눈', fog: '안개', icy: '노면 결빙' },
  my_vehicle: vehicle,
  other_vehicle: vehicle,
  my_movement: movement,
  other_movement: movement,
  injury_party: { none: '없음', me: '나만', other: '상대방만', both: '둘 다' },
  my_violations: violation,
  other_violations: violation,
};

/** 한 값의 짧은 표기. 목록에 없는 값(자유 입력)은 입력한 글 그대로 돌려준다. */
export function shortLabel(key: keyof ConsultationRequest, value: unknown): string {
  if (typeof value === 'boolean') return value ? '예' : '아니오';
  const text = String(value);
  return shortLabels[key]?.[text] ?? text;
}
