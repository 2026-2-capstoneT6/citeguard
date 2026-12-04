import type { ConsultationRequest, MovementType, SignalState, VehicleType } from '../types/api';

/**
 * 위저드 답변 → 사고 상황 도식(SVG)으로 바꾸는 규칙.
 * 좌표는 viewBox 0 0 320 200 기준이다. 차량은 '경로(path)' 위에 놓이고,
 * 충돌 지점(impact)에서 offset 만큼 떨어진 곳에 그려진다. impact 가 없으면 두 경로가 가장 가까운 지점을 쓴다.
 */

export type BgKind = 'intersection' | 'straight' | 'roundabout' | 'alley' | 'parking';
export type CenterlineKind = 'dashed' | 'solid' | 'none';

export interface ActorSpec {
  kind: VehicleType;
  /** SVG path d: 이 차량이 지나가는 길 (화면 밖에서 시작해 화면 밖으로 나간다) */
  path: string;
  /** 충돌 지점 기준 경로상 위치(px). 음수면 충돌 전. 생략하면 차 종류에 맞춰 '막 부딪히기 직전'. */
  offset?: number;
  /** 정차/주차 중인 차: 경로는 짧은 점 하나이며 움직이지 않는다 */
  parked?: boolean;
}

export interface SceneSpec {
  bg: BgKind;
  crosswalk?: boolean;
  centerline: CenterlineKind;
  /** 신호 있는 교차로일 때 내 신호 표시 */
  signal?: SignalState;
  me: ActorSpec;
  other: ActorSpec;
  impact?: { x: number; y: number };
  /** 열린 문 표시 위치(문 개방 사고) */
  door?: { x: number; y: number };
  caption: string;
  /** 도식이 입력 정보만으로는 확정할 수 없는 부분 안내 */
  note?: string;
  legend: { me: string; other: string };
}

export const MOVEMENT_LABEL: Record<string, string> = {
  straight: '직진',
  left_turn: '좌회전',
  right_turn: '우회전',
  u_turn: '유턴',
  lane_change: '차선 변경',
  reversing: '후진',
  stopped: '정차',
  starting: '출발',
  parked: '주차',
  crossing_crosswalk: '횡단보도 횡단',
  jaywalking: '무단횡단',
  on_sidewalk: '보도 보행',
  on_roadway: '차도 보행',
};

export const VEHICLE_LABEL: Record<string, string> = {
  car: '승용차',
  van_bus: '승합차·버스',
  truck: '화물차',
  motorcycle: '오토바이',
  bicycle: '자전거',
  pm: '개인형 이동장치',
  pedestrian: '보행자',
};

export const SIGNAL_LABEL: Record<string, string> = {
  green: '직진 신호(초록)',
  green_arrow: '좌회전 신호',
  yellow: '노란불',
  red: '빨간불',
  flashing: '점멸 신호',
  none: '신호 없음',
  unknown: '신호 불명',
};

// ---- 교차로 경로 (세로 도로 x 130~190, 가로 도로 y 70~130; 우측통행) ----
type From = 'S' | 'N' | 'W' | 'E';
type Turn = 'straight' | 'left' | 'right';
const ROUTES: Record<From, Record<Turn, string>> = {
  E: {
    straight: 'M325 85 L-5 85',
    left: 'M325 85 L200 85 Q145 85 145 140 L145 205',
    right: 'M325 85 L200 85 Q175 85 175 30 L175 -5',
  },
  S: {
    straight: 'M175 205 L175 -5',
    left: 'M175 205 L175 140 Q175 85 120 85 L-5 85',
    right: 'M175 205 L175 140 Q175 115 205 115 L325 115',
  },
  N: {
    straight: 'M145 -5 L145 205',
    left: 'M145 -5 L145 60 Q145 115 200 115 L325 115',
    right: 'M145 -5 L145 60 Q145 85 115 85 L-5 85',
  },
  W: {
    straight: 'M-5 115 L325 115',
    left: 'M-5 115 L120 115 Q175 115 175 60 L175 -5',
    right: 'M-5 115 L120 115 Q145 115 145 140 L145 205',
  },
};

const turnOf = (m?: MovementType): Turn => (m === 'left_turn' ? 'left' : m === 'right_turn' ? 'right' : 'straight');

// 횡단보도를 건너는 보행자 경로 (내 접근로 S 쪽 / 직선 도로 한가운데)
const PED_INTERSECTION = 'M118 148 L202 148';
const PED_STRAIGHT = 'M160 168 L160 32';

const isStill = (m?: MovementType) => m === 'stopped' || m === 'parked';
const isPed = (v?: VehicleType) => v === 'pedestrian';

type Answers = Partial<ConsultationRequest>;

/** [내 진행][상대 진행] → 서로 부딪히는 상대의 [출발 방향, 진행] */
const CONFLICT: Record<Turn, Record<Turn, [From, Turn]>> = {
  straight: { straight: ['W', 'straight'], left: ['N', 'left'], right: ['E', 'right'] },
  left: { straight: ['N', 'straight'], left: ['W', 'left'], right: ['N', 'right'] },
  right: { straight: ['W', 'straight'], left: ['N', 'left'], right: ['W', 'straight'] },
};

function intersectionScene(a: Answers, me: VehicleType, other: VehicleType): Pick<SceneSpec, 'me' | 'other' | 'crosswalk'> {
  const mt = turnOf(a.my_movement);
  const ot = turnOf(a.other_movement);

  // 보행자와의 사고: 내 진행 방향 앞 횡단보도에서
  if (isPed(other)) {
    return { crosswalk: true, me: { kind: me, path: ROUTES.S[mt] }, other: { kind: other, path: PED_INTERSECTION, offset: -10 } };
  }
  if (isPed(me)) {
    return { crosswalk: true, me: { kind: me, path: PED_INTERSECTION, offset: -10 }, other: { kind: other, path: ROUTES.S[ot] } };
  }

  // 내 진행(S에서 출발)과 실제로 만나는 상대 경로를 고른다. 만나지 않는 조합은 가장 가까운 대표 경로로 대신한다.
  let [from, route] = CONFLICT[mt][ot];
  if (isStill(a.other_movement) || a.other_movement === 'starting') [from, route] = ['W', 'straight'];
  return { me: { kind: me, path: ROUTES.S[mt] }, other: { kind: other, path: ROUTES[from][route] } };
}

function straightScene(a: Answers, me: VehicleType, other: VehicleType): Pick<SceneSpec, 'me' | 'other' | 'impact' | 'door' | 'crosswalk' | 'note'> {
  const E1 = 130; // 내 차로(동쪽으로 진행)
  const E2 = 110; // 옆 차로(같은 방향)
  const east = (y: number) => `M-5 ${y} L325 ${y}`;
  const west = (y: number) => `M325 ${y} L-5 ${y}`;

  if (isPed(other) || isPed(me)) {
    const ped = { kind: 'pedestrian' as const, path: PED_STRAIGHT, offset: -10 };
    return isPed(other)
      ? { crosswalk: true, me: { kind: me, path: east(E1) }, other: ped, impact: { x: 160, y: E1 } }
      : { crosswalk: true, me: ped, other: { kind: other, path: east(E1) }, impact: { x: 160, y: E1 } };
  }

  switch (a.accident_type) {
    case 'head_on':
      return { me: { kind: me, path: east(E1) }, other: { kind: other, path: west(E1) }, impact: { x: 160, y: E1 } };

    case 'door_open': {
      // 서 있는 쪽이 문을 연 차. 내가 서 있지 않다면 상대를 문 연 차로 본다.
      const meParked = isStill(a.my_movement) && !isStill(a.other_movement);
      const parkedAt = { x: 160, y: 152 };
      const parked = (kind: VehicleType) => ({ kind, path: `M${parkedAt.x} ${parkedAt.y} L${parkedAt.x} ${parkedAt.y + 0.1}`, parked: true });
      const mover = (kind: VehicleType) => ({ kind, path: east(E1) });
      return {
        me: meParked ? parked(me) : mover(me),
        other: meParked ? mover(other) : parked(other),
        impact: { x: 160, y: 140 },
        door: { x: 160, y: 142 },
      };
    }

    case 'rear_end': {
      // 앞뒤는 입력한 진행 상태로 추정한다: 내가 서 있었으면 내가 앞, 아니면 내가 뒤.
      const meFront = isStill(a.my_movement) || a.my_movement === 'starting';
      const impact = { x: 165, y: E1 };
      return {
        me: { kind: me, path: east(E1), offset: meFront ? 22 : -22 },
        other: { kind: other, path: east(E1), offset: meFront ? -22 : 22 },
        impact,
        note: '앞·뒤 차량은 입력하신 진행 상태로 추정한 배치예요.',
      };
    }

    case 'side_impact':
      // 옆 도로·주차장 출입구 등에서 도로를 가로질러 들어온 차
      return { me: { kind: me, path: east(E1) }, other: { kind: other, path: 'M160 -5 L160 205' }, impact: { x: 160, y: E1 } };

    case 'lane_change':
    case 'sideswipe':
    default: {
      // 차로를 바꾸는 쪽(입력상 차선 변경, 없으면 상대)이 옆 차로로 끼어든다.
      const meChanges = a.my_movement === 'lane_change' || (a.other_movement !== 'lane_change' && a.accident_type === 'lane_change');
      const drift = (from: number, to: number) => `M-5 ${from} L105 ${from} C145 ${from} 145 ${to} 185 ${to} L325 ${to}`;
      return {
        me: { kind: me, path: meChanges ? drift(E1, E2) : east(E1) },
        other: { kind: other, path: meChanges ? east(E2) : drift(E2, E1) },
        impact: { x: 165, y: 120 },
      };
    }
  }
}

function alleyScene(a: Answers, me: VehicleType, other: VehicleType): Pick<SceneSpec, 'me' | 'other' | 'impact'> {
  const mine = `M-5 108 L325 108`;
  if (a.accident_type === 'head_on') {
    return { me: { kind: me, path: mine }, other: { kind: other, path: 'M325 108 L-5 108' }, impact: { x: 160, y: 108 } };
  }
  if (a.accident_type === 'rear_end') {
    const meFront = isStill(a.my_movement) || a.my_movement === 'starting';
    return {
      me: { kind: me, path: mine, offset: meFront ? 22 : -22 },
      other: { kind: other, path: mine, offset: meFront ? -22 : 22 },
      impact: { x: 165, y: 108 },
    };
  }
  // 골목에서 가장 흔한 형태: 옆 골목에서 튀어나온 차와의 충돌
  return { me: { kind: me, path: mine }, other: { kind: other, path: 'M160 -5 L160 125' }, impact: { x: 160, y: 108 } };
}

function parkingScene(a: Answers, me: VehicleType, other: VehicleType): Pick<SceneSpec, 'me' | 'other' | 'impact'> {
  const aisle = 'M-5 112 L325 112';
  const fromBay = 'M140 38 L140 92 Q140 112 165 112 L325 112';
  // 후진·출발하는 쪽이 주차칸에서 나오고, 상대는 통로를 지나간다.
  const otherLeaves = ['reversing', 'starting'].includes(a.other_movement ?? '') && !['reversing', 'starting'].includes(a.my_movement ?? '');
  return {
    me: { kind: me, path: otherLeaves ? aisle : fromBay },
    other: { kind: other, path: otherLeaves ? fromBay : aisle },
    impact: { x: 150, y: 108 },
  };
}

function roundaboutScene(me: VehicleType, other: VehicleType): Pick<SceneSpec, 'me' | 'other' | 'impact'> {
  // 중심 (160,100), 회전로 반지름 44. 진입 차량(나)과 이미 도는 차량(상대)
  return {
    me: { kind: me, path: 'M160 205 L160 144 A44 44 0 0 0 204 100 L325 100' },
    other: { kind: other, path: 'M-5 100 L116 100 A44 44 0 0 0 160 144 A44 44 0 0 0 204 100 L325 100' },
    impact: { x: 160, y: 144 },
  };
}

/** 위저드 답변으로 사고 도식을 정한다. 도로를 아직 모르면 null (그리지 않는다). */
export function resolveScene(a: Answers): SceneSpec | null {
  if (!a.road_type || !a.my_vehicle || !a.other_vehicle) return null;
  const me = a.my_vehicle;
  const other = a.other_vehicle;
  const legend = {
    me: [VEHICLE_LABEL[me] ?? me, MOVEMENT_LABEL[a.my_movement ?? ''] ?? ''].filter(Boolean).join(' · '),
    other: [VEHICLE_LABEL[other] ?? other, MOVEMENT_LABEL[a.other_movement ?? ''] ?? ''].filter(Boolean).join(' · '),
  };
  const centerlineKind: CenterlineKind = a.centerline === 'yes' ? 'solid' : a.centerline === 'no' ? 'none' : 'dashed';
  const hasViolation = (a.my_violations ?? []).includes('centerline_violation') || (a.other_violations ?? []).includes('centerline_violation');

  switch (a.road_type) {
    case 'intersection_signal':
    case 'intersection_no_signal':
    case 'intersection_unprotected': {
      const s = intersectionScene(a, me, other);
      return {
        bg: 'intersection',
        centerline: 'none',
        // 신호 있는 교차로여도 '신호가 없었어요'라고 답했다면 신호등은 그리지 않는다.
        signal: a.road_type === 'intersection_signal' && a.signal !== 'none' ? (a.signal ?? 'unknown') : undefined,
        caption:
          a.road_type === 'intersection_signal'
            ? '신호 있는 교차로'
            : a.road_type === 'intersection_unprotected'
              ? '비보호 교차로'
              : '신호 없는 교차로',
        legend,
        ...s,
      };
    }
    case 'roundabout':
      return { bg: 'roundabout', centerline: 'none', caption: '회전교차로', legend, ...roundaboutScene(me, other) };
    case 'alley':
      return { bg: 'alley', centerline: 'none', caption: '골목길', legend, ...alleyScene(a, me, other) };
    case 'parking_lot':
      return { bg: 'parking', centerline: 'none', caption: '주차장', legend, ...parkingScene(a, me, other) };
    case 'crosswalk':
    case 'straight_road':
    case 'highway':
    default: {
      const s = straightScene(a, me, other);
      return {
        bg: 'straight',
        centerline: hasViolation && centerlineKind !== 'solid' ? 'solid' : a.road_type === 'highway' ? 'dashed' : centerlineKind,
        caption: a.road_type === 'highway' ? '고속도로' : a.road_type === 'crosswalk' ? '횡단보도 부근' : '직선 도로',
        legend,
        ...s,
        crosswalk: a.road_type === 'crosswalk' || s.crosswalk,
      };
    }
  }
}
