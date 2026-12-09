import type { SignalState, VehicleType } from '../../types/api';
import type { BgKind, CenterlineKind } from '../../data/accidentDiagrams';
import styles from './AccidentDiagram.module.css';

/** 차종별 절반 길이(px). 충돌 지점에서 얼마나 떨어뜨려 놓을지 정하는 데 쓴다. */
export const HALF_LENGTH: Record<string, number> = {
  car: 16,
  van_bus: 22,
  truck: 24,
  motorcycle: 13,
  bicycle: 11,
  pm: 10,
  pedestrian: 6,
};

export type Role = 'me' | 'other';

/** 위에서 내려다본 차량. 진행 방향은 위쪽(0°)이고, 바깥에서 rotate 로 돌린다. */
function Sprite({ kind }: { kind: VehicleType }) {
  switch (kind) {
    case 'van_bus':
      return (
        <>
          <rect className={styles.body} x={-9} y={-22} width={18} height={44} rx={4} />
          <rect className={styles.glass} x={-6} y={-19} width={12} height={6} rx={1.5} />
          <rect className={styles.glass} x={-6} y={-8} width={12} height={4} rx={1} />
          <rect className={styles.glass} x={-6} y={-1} width={12} height={4} rx={1} />
          <rect className={styles.glass} x={-6} y={6} width={12} height={4} rx={1} />
        </>
      );
    case 'truck':
      return (
        <>
          <rect className={styles.body} x={-9} y={-24} width={18} height={14} rx={3} />
          <rect className={styles.glass} x={-6} y={-21} width={12} height={5} rx={1.5} />
          <rect className={styles.cargo} x={-9} y={-8} width={18} height={32} rx={2} />
        </>
      );
    case 'motorcycle':
      return (
        <>
          <ellipse className={styles.body} cx={0} cy={0} rx={3.5} ry={13} />
          <rect className={styles.glass} x={-7} y={-8} width={14} height={2.4} rx={1} />
          <circle className={styles.rider} cx={0} cy={0} r={4.5} />
        </>
      );
    case 'bicycle':
      return (
        <>
          <ellipse className={styles.body} cx={0} cy={0} rx={2.5} ry={11} />
          <rect className={styles.glass} x={-6} y={-7} width={12} height={2} rx={1} />
          <circle className={styles.rider} cx={0} cy={0} r={4} />
        </>
      );
    case 'pm':
      return (
        <>
          <rect className={styles.body} x={-3.5} y={-10} width={7} height={20} rx={2} />
          <rect className={styles.glass} x={-6.5} y={-8} width={13} height={2} rx={1} />
          <circle className={styles.rider} cx={0} cy={1} r={4} />
        </>
      );
    case 'pedestrian':
      return (
        <>
          <ellipse className={styles.body} cx={0} cy={0} rx={7} ry={4} />
          <circle className={styles.rider} cx={0} cy={0} r={3.6} />
        </>
      );
    default:
      return (
        <>
          <rect className={styles.body} x={-8} y={-16} width={16} height={32} rx={4.5} />
          <rect className={styles.glass} x={-5.5} y={-11} width={11} height={6} rx={1.5} />
          <rect className={styles.glass} x={-5.5} y={6} width={11} height={5} rx={1.5} />
        </>
      );
  }
}

interface VehicleProps {
  kind: VehicleType;
  role: Role;
  x: number;
  y: number;
  rot: number;
}

const place = (x: number, y: number, rot: number) =>
  `translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${rot.toFixed(1)})`;

/** 위에서 내려다본 차량 본체 */
export function VehicleBody({ kind, role, x, y, rot }: VehicleProps) {
  return (
    <g className={role === 'me' ? styles.me : styles.other} transform={place(x, y, rot)}>
      <Sprite kind={kind} />
    </g>
  );
}

const ARROW_SCALE: Record<string, number> = { pedestrian: 0.55, pm: 0.7, bicycle: 0.7, motorcycle: 0.8 };

/** 진행 방향 화살표. 차 지붕 위에 흰색으로 그려서, 다른 차나 충돌 표시에 가려지지 않는다. */
export function HeadingArrow({ kind, role, x, y, rot }: VehicleProps) {
  const k = ARROW_SCALE[kind as string] ?? 1;
  return (
    <g className={role === 'me' ? styles.me : styles.other} transform={`${place(x, y, rot)} scale(${k})`}>
      <polygon className={styles.heading} points="0,-10 8,1 3,1 3,10 -3,10 -3,1 -8,1" />
    </g>
  );
}

export const TAG_SIZE: Record<Role, { w: number; h: number }> = { me: { w: 18, h: 16 }, other: { w: 30, h: 16 } };

/** '나' / '상대' 이름표. 위치는 차와 겹치지 않게 바깥에서 정해서 넘긴다. */
export function NameTag({ role, x, y }: { role: Role; x: number; y: number }) {
  const { w, h } = TAG_SIZE[role];
  return (
    <g className={role === 'me' ? styles.me : styles.other} transform={`translate(${x.toFixed(1)} ${y.toFixed(1)})`}>
      <rect className={styles.tag} x={-w / 2} y={-h / 2} width={w} height={h} rx={h / 2} />
      <text className={styles.tagText} textAnchor="middle" y={3.5}>
        {role === 'me' ? '나' : '상대'}
      </text>
    </g>
  );
}

/** 충돌 지점 표시(8각 별) */
export function Impact({ x, y }: { x: number; y: number }) {
  const pts = Array.from({ length: 16 }, (_, i) => {
    const r = i % 2 === 0 ? 13 : 6.5;
    const a = (Math.PI * i) / 8;
    return `${(x + r * Math.cos(a)).toFixed(1)},${(y + r * Math.sin(a)).toFixed(1)}`;
  }).join(' ');
  return <polygon className={styles.impact} points={pts} />;
}

const SIGNAL_COLOR: Record<string, number> = { red: 0, yellow: 1, flashing: 1, green: 2, green_arrow: 2 };

/** 내가 마주한 신호등(교차로 오른쪽 아래) */
export function TrafficLight({ signal }: { signal: SignalState }) {
  const on = SIGNAL_COLOR[signal as string];
  const colors = ['#e5392f', '#f5b800', '#1fa85a'];
  return (
    <g transform="translate(212 148)" aria-hidden="true">
      <rect x={0} y={0} width={16} height={40} rx={4} fill="#222" />
      {colors.map((c, i) => (
        <circle key={c} cx={8} cy={8 + i * 12} r={4.2} fill={on === i ? c : '#555'} opacity={on === i ? 1 : 0.55} />
      ))}
      {signal === 'green_arrow' && (
        <text x={8} y={50} textAnchor="middle" fontSize={9} fill="#222">
          ←
        </text>
      )}
    </g>
  );
}

function Zebra({ vertical, x, y, w, h }: { vertical: boolean; x: number; y: number; w: number; h: number }) {
  // vertical: 줄무늬가 위아래로 긴 모양(교차로 남쪽 횡단보도) / 아니면 가로로 긴 줄무늬
  const bars: { x: number; y: number; w: number; h: number }[] = [];
  if (vertical) for (let bx = x; bx + 4 <= x + w; bx += 8) bars.push({ x: bx, y, w: 4, h });
  else for (let by = y; by + 4 <= y + h; by += 8) bars.push({ x, y: by, w, h: 4 });
  return (
    <g>
      {bars.map((b) => (
        <rect key={`${b.x}-${b.y}`} className={styles.zebra} x={b.x} y={b.y} width={b.w} height={b.h} />
      ))}
    </g>
  );
}

function CenterLine({ kind, y }: { kind: CenterlineKind; y: number }) {
  if (kind === 'none') return null;
  if (kind === 'solid')
    return (
      <>
        <line className={styles.yellow} x1={0} y1={y - 2} x2={320} y2={y - 2} />
        <line className={styles.yellow} x1={0} y1={y + 2} x2={320} y2={y + 2} />
      </>
    );
  return <line className={styles.dash} x1={0} y1={y} x2={320} y2={y} />;
}

interface BgProps {
  bg: BgKind;
  crosswalk?: boolean;
  centerline: CenterlineKind;
  withSignal?: boolean;
  door?: boolean;
}

export function Background({ bg, crosswalk, centerline, withSignal, door }: BgProps) {
  switch (bg) {
    case 'intersection':
      return (
        <>
          <rect className={styles.ground} width={320} height={200} />
          <rect className={styles.road} x={130} y={0} width={60} height={200} />
          <rect className={styles.road} x={0} y={70} width={320} height={60} />
          <line className={styles.yellow} x1={160} y1={0} x2={160} y2={70} />
          <line className={styles.yellow} x1={160} y1={130} x2={160} y2={200} />
          <line className={styles.yellow} x1={0} y1={100} x2={130} y2={100} />
          <line className={styles.yellow} x1={190} y1={100} x2={320} y2={100} />
          {(crosswalk || withSignal) && <Zebra vertical x={134} y={140} w={52} h={14} />}
        </>
      );
    case 'roundabout':
      return (
        <>
          <rect className={styles.ground} width={320} height={200} />
          <rect className={styles.road} x={140} y={0} width={40} height={200} />
          <rect className={styles.road} x={0} y={80} width={320} height={40} />
          <circle className={styles.road} cx={160} cy={100} r={62} />
          <circle className={styles.island} cx={160} cy={100} r={26} />
        </>
      );
    case 'alley':
      return (
        <>
          <rect className={styles.ground} width={320} height={200} />
          <rect className={styles.building} x={0} y={0} width={140} height={88} rx={4} />
          <rect className={styles.building} x={180} y={0} width={140} height={88} rx={4} />
          <rect className={styles.building} x={0} y={130} width={320} height={70} rx={4} />
          <rect className={styles.road} x={0} y={88} width={320} height={42} />
          <rect className={styles.road} x={140} y={0} width={40} height={90} />
        </>
      );
    case 'parking': {
      const lines = Array.from({ length: 11 }, (_, i) => 5 + i * 31);
      const topCars = [36, 67, 98, 191, 222, 253, 284];
      const bottomCars = [36, 98, 160, 222, 284];
      return (
        <>
          <rect className={styles.road} width={320} height={200} />
          {lines.map((lx) => (
            <g key={lx}>
              <line className={styles.bay} x1={lx} y1={30} x2={lx} y2={86} />
              <line className={styles.bay} x1={lx} y1={138} x2={lx} y2={194} />
            </g>
          ))}
          {topCars.map((cx) => (
            <rect key={`t${cx}`} className={styles.parkedCar} x={cx - 8} y={44} width={16} height={32} rx={4.5} />
          ))}
          {bottomCars.map((cx) => (
            <rect key={`b${cx}`} className={styles.parkedCar} x={cx - 8} y={146} width={16} height={32} rx={4.5} />
          ))}
        </>
      );
    }
    default:
      return (
        <>
          <rect className={styles.ground} width={320} height={200} />
          {door && <rect className={styles.strip} x={0} y={140} width={320} height={28} />}
          <rect className={styles.road} x={0} y={60} width={320} height={80} />
          <line className={styles.edge} x1={0} y1={63} x2={320} y2={63} />
          <line className={styles.edge} x1={0} y1={137} x2={320} y2={137} />
          <line className={styles.dash} x1={0} y1={80} x2={320} y2={80} />
          <line className={styles.dash} x1={0} y1={120} x2={320} y2={120} />
          <CenterLine kind={centerline} y={100} />
          {crosswalk && <Zebra vertical={false} x={142} y={66} w={36} h={68} />}
        </>
      );
  }
}
