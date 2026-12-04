import type { ReactNode } from 'react';
import { useWizard } from '../../context/WizardContext';
import { shortLabel } from '../../lib/summaryLabels';
import type { ConsultationRequest } from '../../types/api';
import styles from './SummaryPanel.module.css';

type Key = keyof ConsultationRequest;

interface SummaryPanelProps {
  /** 항목을 누르면 그 질문으로 이동한다. (readOnly 에서는 쓰지 않는다) */
  onJump?: (key: Key) => void;
  /** '이 정보로 판례 찾기' */
  onSubmit?: () => void;
  /** true 면 보기만 한다: 항목 이동·판례 찾기 버튼 없음, 높이는 내용에 맞춘다. */
  readOnly?: boolean;
}

const has = (v: unknown) => v !== undefined && v !== '' && !(Array.isArray(v) && v.length === 0);

export default function SummaryPanel({ onJump, onSubmit, readOnly = false }: SummaryPanelProps) {
  const jump = (k: Key) => onJump?.(k);
  const { answers, isComplete } = useWizard();

  const text = (key: Key): string => {
    const v = answers[key];
    if (Array.isArray(v)) return v.map((x) => shortLabel(key, x)).join(', ');
    return shortLabel(key, v);
  };

  const row = (k: Key, label: string) =>
    has(answers[k]) ? (
      <button key={k} type="button" className={styles.row} onClick={() => jump(k)} title="이 질문으로 이동">
        <span className={styles.rowLabel}>{label}</span>
        <span className={styles.rowValue}>{text(k)}</span>
      </button>
    ) : null;

  const party = (who: 'me' | 'other', vehicle: Key, move: Key) => {
    if (!has(answers[vehicle])) return null;
    return (
      <button
        key={who}
        type="button"
        className={styles.party}
        onClick={() => jump(vehicle)}
        title="이 질문으로 이동"
      >
        <span className={styles.partyTag}>{who === 'me' ? '나' : '상대'}</span>
        <span className={styles.partyMain}>{text(vehicle)}</span>
        {has(answers[move]) && <span className={styles.partySub}>{text(move)}</span>}
      </button>
    );
  };

  const placeFilled = (['road_type', 'signal', 'road_width', 'first_entry', 'centerline'] as Key[]).some((k) => has(answers[k]));
  const partyFilled = has(answers.my_vehicle) || has(answers.other_vehicle);
  const typeFilled = has(answers.accident_type);
  const envFilled = has(answers.weather) || has(answers.is_night);
  const resultFilled = has(answers.injury_party) || has(answers.my_violations) || has(answers.other_violations);
  const descFilled = has(answers.description);

  const section = (n: number, title: string, filled: boolean, children: ReactNode) => (
    <section key={n} className={styles.section}>
      <span className={`${styles.num} ${filled ? styles.numOn : ''}`}>{n}</span>
      <h3 className={styles.sectionTitle}>{title}</h3>
      {filled ? children : <div className={styles.empty}>아직 입력 전이에요</div>}
    </section>
  );

  return (
    <aside className={`${styles.panel} ${readOnly ? styles.readOnly : ''}`} aria-label="입력하신 사고 정보">
      <h2 className={styles.title}>입력하신 사고 정보</h2>

      <div className={styles.timeline}>
        <div className={styles.col}>
        {section(1, '사고 장소', placeFilled, (<>
          <div className={styles.rows}>
            {row('road_type', '도로 형태')}
            {row('signal', '신호 상태')}
            {row('road_width', '도로 폭')}
            {row('first_entry', '먼저 진입')}
            {row('centerline', '중앙선')}
          </div>
        </>))}

        {section(2, '당사자', partyFilled, (<>
          <div className={styles.parties}>
            {party('me', 'my_vehicle', 'my_movement')}
            {has(answers.my_vehicle) && has(answers.other_vehicle) && (
              <div className={styles.crash}>
                <span>충돌</span>
              </div>
            )}
            {party('other', 'other_vehicle', 'other_movement')}
          </div>
        </>))}

        {section(3, '사고 형태', typeFilled, (<>
          <div className={styles.rows}>
            {row('accident_type', '충돌 형태')}
          </div>
        </>))}

        </div>
        <div className={styles.col}>
        {section(4, '환경', envFilled, (<>
          <div className={styles.tiles}>
            {has(answers.weather) && (
              <button type="button" className={styles.tile} onClick={() => jump('weather')} title="이 질문으로 이동">
                <span className={styles.rowLabel}>기상</span>
                <span className={styles.tileValue}>{text('weather')}</span>
              </button>
            )}
            {has(answers.is_night) && (
              <button type="button" className={styles.tile} onClick={() => jump('is_night')} title="이 질문으로 이동">
                <span className={styles.rowLabel}>야간</span>
                <span className={styles.tileValue}>{text('is_night')}</span>
              </button>
            )}
          </div>
        </>))}

        {section(5, '피해·위반', resultFilled, (<>
          <div className={styles.rows}>
            {row('injury_party', '부상')}
            {row('my_violations', '나의 위반')}
            {row('other_violations', '상대의 위반')}
          </div>
        </>))}

        {section(6, '추가 설명', true, (<>
          {descFilled ? (
            <button type="button" className={styles.descBox} onClick={() => jump('description')} title="이 질문으로 이동">
              {String(answers.description)}
            </button>
          ) : (
            <div className={styles.empty}>입력하지 않음</div>
          )}
        </>))}
        </div>
      </div>

      {!readOnly && (
        <button type="button" className={styles.submit} disabled={!isComplete} onClick={() => onSubmit?.()}>
          판례 결과 보러 가기
        </button>
      )}
    </aside>
  );
}
