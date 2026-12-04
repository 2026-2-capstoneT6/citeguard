import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import type { WizardAnswers } from '../../context/WizardContext';
import { resolveScene, SIGNAL_LABEL, type ActorSpec } from '../../data/accidentDiagrams';
import { Background, HALF_LENGTH, HeadingArrow, Impact, NameTag, TAG_SIZE, TrafficLight, VehicleBody, type Role } from './parts';
import styles from './AccidentDiagram.module.css';

interface Pose {
  x: number;
  y: number;
  rot: number;
}

interface Layout {
  me: Pose;
  other: Pose;
  impact: { x: number; y: number };
}

const SAMPLES = 160;

interface Blocker {
  x: number;
  y: number;
  r: number;
}

interface Body {
  pose: Pose;
  kind: string;
}

/** 점이 차 본체(회전된 사각형, margin 만큼 여유 포함) 안에 있는지 */
function insideBody(px: number, py: number, b: Body, margin: number): boolean {
  const rad = (-b.pose.rot * Math.PI) / 180;
  const dx = px - b.pose.x;
  const dy = py - b.pose.y;
  const lx = dx * Math.cos(rad) - dy * Math.sin(rad);
  const ly = dx * Math.sin(rad) + dy * Math.cos(rad);
  const halfW = b.kind === 'pedestrian' ? 7 : 9;
  return Math.abs(lx) < halfW + margin && Math.abs(ly) < (HALF_LENGTH[b.kind] ?? 16) + margin;
}

/** 이름표를 차에 가장 가까우면서, 어떤 차 본체나 충돌 표시, 상대 이름표와도 겹치지 않는 자리에 둔다. */
function pickTag(self: Pose, role: Role, bodies: Body[], blockers: Blocker[]): { x: number; y: number } {
  const { w, h } = TAG_SIZE[role];
  let best = { x: self.x + 34, y: self.y - 34 };
  let bestScore = -Infinity;
  for (const R of [22, 26, 30, 36, 42, 50]) {
    for (let k = 0; k < 16; k++) {
      const ang = (k * Math.PI) / 8;
      const x = self.x + Math.cos(ang) * R;
      const y = self.y + Math.sin(ang) * R;
      if (x < w / 2 + 3 || x > 320 - w / 2 - 3 || y < h / 2 + 3 || y > 200 - h / 2 - 3) continue;
      // 이름표 사각형 위 격자점이 어떤 차 안에 들어가거나 방해물(충돌 표시·상대 이름표)에 닿으면 탈락
      let bad = false;
      for (let u = -1; u <= 1 && !bad; u += 0.5) {
        for (let v = -1; v <= 1 && !bad; v += 1) {
          const px = x + (u * w) / 2;
          const py = y + (v * h) / 2;
          if (bodies.some((bd) => insideBody(px, py, bd, 2))) bad = true;
          else if (blockers.some((bl) => Math.hypot(px - bl.x, py - bl.y) < bl.r)) bad = true;
        }
      }
      if (bad) continue;
      const score = -R;
      if (score > bestScore) {
        bestScore = score;
        best = { x, y };
      }
    }
  }
  return best;
}

/** 경로에서 점 p 와 가장 가까운 지점의 길이(px). */
function nearestLength(path: SVGPathElement, p: { x: number; y: number }): number {
  const total = path.getTotalLength();
  let best = 0;
  let bestD = Infinity;
  for (let i = 0; i <= SAMPLES; i++) {
    const at = (total * i) / SAMPLES;
    const q = path.getPointAtLength(at);
    const d = (q.x - p.x) ** 2 + (q.y - p.y) ** 2;
    if (d < bestD) {
      bestD = d;
      best = at;
    }
  }
  return best;
}

/** 두 경로가 서로 가장 가까워지는 지점(중간점). 충돌 지점을 따로 정하지 않은 장면에 쓴다. */
function closestApproach(a: SVGPathElement, b: SVGPathElement): { x: number; y: number } {
  const la = a.getTotalLength();
  const lb = b.getTotalLength();
  const pts = (el: SVGPathElement, len: number) =>
    Array.from({ length: SAMPLES / 2 + 1 }, (_, i) => el.getPointAtLength((len * i) / (SAMPLES / 2)));
  const pa = pts(a, la);
  const pb = pts(b, lb);
  let best = { x: 160, y: 100 };
  let bestD = Infinity;
  for (const p of pa) {
    for (const q of pb) {
      const d = (p.x - q.x) ** 2 + (p.y - q.y) ** 2;
      if (d < bestD) {
        bestD = d;
        best = { x: (p.x + q.x) / 2, y: (p.y + q.y) / 2 };
      }
    }
  }
  return best;
}

const inCanvas = (p: { x: number; y: number }) => p.x >= 12 && p.x <= 308 && p.y >= 12 && p.y <= 188;

/** 경로 위 at(px) 지점의 위치와 진행 방향. 위쪽이 0°, 시계 방향으로 증가한다. */
function poseAt(path: SVGPathElement, at: number): Pose {
  const total = path.getTotalLength();
  const p = path.getPointAtLength(at);
  const from = path.getPointAtLength(Math.max(0, at - 1));
  const to = path.getPointAtLength(Math.min(total, at + 1));
  return { x: p.x, y: p.y, rot: (Math.atan2(to.x - from.x, -(to.y - from.y)) * 180) / Math.PI };
}

/** 이 지점의 차가 화면 안에 온전히 보이는지: 차 중심과, 진행 화살표 끝까지. */
function fitsCanvas(path: SVGPathElement, at: number, kind: string): boolean {
  const pose = poseAt(path, at);
  if (!inCanvas(pose)) return false;
  const reach = (HALF_LENGTH[kind] ?? 16) + 4;
  const tx = pose.x + Math.sin((pose.rot * Math.PI) / 180) * reach;
  const ty = pose.y - Math.cos((pose.rot * Math.PI) / 180) * reach;
  return tx >= 3 && tx <= 317 && ty >= 3 && ty <= 197;
}

/** at 이 화면 밖이면, 경로를 따라 화면 안쪽으로 가장 가까운 지점으로 옮긴다. */
function keepInCanvas(path: SVGPathElement, at: number, kind: string): number {
  const total = path.getTotalLength();
  if (fitsCanvas(path, at, kind)) return at;
  for (let d = 2; d <= total; d += 2) {
    if (at - d >= 0 && fitsCanvas(path, at - d, kind)) return at - d;
    if (at + d <= total && fitsCanvas(path, at + d, kind)) return at + d;
  }
  return at;
}

function atFor(path: SVGPathElement, actor: ActorSpec, impact: { x: number; y: number }): number {
  const total = path.getTotalLength();
  const offset = actor.offset ?? -((HALF_LENGTH[actor.kind] ?? 16) + 10);
  return keepInCanvas(path, Math.max(0, Math.min(total, nearestLength(path, impact) + offset)), actor.kind);
}

function poseOn(path: SVGPathElement, actor: ActorSpec, impact: { x: number; y: number }): Pose {
  if (actor.parked) {
    const p = path.getPointAtLength(0);
    return { x: p.x, y: p.y, rot: 90 }; // 길가에 나란히 서 있는 차(동쪽을 봄)
  }
  return poseAt(path, atFor(path, actor, impact));
}

/**
 * 입력한 사고 정보로 만든 상황 도식. 도로·차량·신호 같은 요소를 SVG 로 합성해
 * 교차로, 직선 도로, 회전교차로, 골목, 주차장 같은 대표 유형을 보여 준다.
 */
export default function AccidentDiagram({ answers }: { answers: WizardAnswers }) {
  const scene = useMemo(() => resolveScene(answers), [answers]);
  const meRef = useRef<SVGPathElement>(null);
  const otherRef = useRef<SVGPathElement>(null);
  const [layout, setLayout] = useState<Layout | null>(null);

  // 경로가 실제로 그려진 뒤에 차 위치를 잰다(getPointAtLength 는 DOM 이 필요하다).
  useLayoutEffect(() => {
    const m = meRef.current;
    const o = otherRef.current;
    if (!scene || !m || !o) {
      setLayout(null);
      return;
    }
    const impact = scene.impact ?? closestApproach(m, o);
    const me = poseOn(m, scene.me, impact);
    let other = poseOn(o, scene.other, impact);
    // 같은 차로로 합류하는 경우 두 차가 포개지지 않도록 상대를 경로 뒤쪽으로 조금씩 물린다.
    if (!scene.other.parked) {
      let at = atFor(o, scene.other, impact);
      for (let k = 0; k < 10 && Math.hypot(me.x - other.x, me.y - other.y) < 26 && at > 6; k++) {
        at = keepInCanvas(o, at - 6, scene.other.kind);
        other = poseAt(o, at);
      }
    }
    setLayout({ me, other, impact });
  }, [scene]);

  // 차·화살표·충돌 표시와 겹치지 않는 이름표 자리
  const tags = useMemo(() => {
    if (!layout || !scene) return null;
    const impact: Blocker = { x: layout.impact.x, y: layout.impact.y, r: 12 };
    const bodies: Body[] = [
      { pose: layout.me, kind: scene.me.kind },
      { pose: layout.other, kind: scene.other.kind },
    ];
    const me = pickTag(layout.me, 'me', bodies, [impact]);
    const other = pickTag(layout.other, 'other', bodies, [impact, { ...me, r: 20 }]);
    return { me, other };
  }, [layout, scene]);

  if (!scene) return null;

  const signalText = scene.signal ? `내 신호: ${SIGNAL_LABEL[scene.signal as string] ?? '불명'}` : '';
  const summary = `${scene.caption}. 나(${scene.legend.me})와 상대(${scene.legend.other})의 충돌 상황 도식. ${signalText}`;

  return (
    <figure className={styles.figure}>
      <svg className={styles.svg} viewBox="0 0 320 200" role="img" aria-label={summary}>
        <Background
          bg={scene.bg}
          crosswalk={scene.crosswalk}
          centerline={scene.centerline}
          withSignal={!!scene.signal}
          door={!!scene.door}
        />
        {/* 이동 경로(점선) */}
        <path ref={meRef} d={scene.me.path} className={`${styles.route} ${styles.routeMe}`} />
        <path ref={otherRef} d={scene.other.path} className={`${styles.route} ${styles.routeOther}`} />
        {scene.door && <line className={styles.door} x1={scene.door.x - 8} y1={scene.door.y + 6} x2={scene.door.x + 6} y2={scene.door.y - 8} />}
        {layout && (
          <>
            <VehicleBody kind={scene.other.kind} role="other" {...layout.other} />
            <VehicleBody kind={scene.me.kind} role="me" {...layout.me} />
            <Impact x={layout.impact.x} y={layout.impact.y} />
            {/* 화살표와 이름표는 맨 위에 그려 어떤 차에도 가려지지 않게 한다 */}
            {!scene.other.parked && <HeadingArrow kind={scene.other.kind} role="other" {...layout.other} />}
            {!scene.me.parked && <HeadingArrow kind={scene.me.kind} role="me" {...layout.me} />}
            {tags && (
              <>
                <NameTag role="other" {...tags.other} />
                <NameTag role="me" {...tags.me} />
              </>
            )}
          </>
        )}
        {scene.signal && <TrafficLight signal={scene.signal} />}
      </svg>
      <figcaption className={styles.legend}>
        <span className={styles.place}>{scene.caption}</span>
        <span className={styles.item}>
          <i className={`${styles.dot} ${styles.dotMe}`} /> 나 · {scene.legend.me}
        </span>
        <span className={styles.item}>
          <i className={`${styles.dot} ${styles.dotOther}`} /> 상대 · {scene.legend.other}
        </span>
        {signalText && <span className={styles.item}>{signalText}</span>}
        {scene.note && <span className={styles.note}>{scene.note}</span>}
      </figcaption>
    </figure>
  );
}
