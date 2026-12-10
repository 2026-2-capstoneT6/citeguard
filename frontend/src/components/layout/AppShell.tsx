import type { ReactNode } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useWizard } from '../../context/WizardContext';
import { describeAnswers } from '../../lib/describeAnswer';
import styles from './AppShell.module.css';

interface AppShellProps {
  children: ReactNode;
  variant?: 'light' | 'dark';
  /** 상단 바 오른쪽(로고 줄)에 놓을 버튼 등 */
  actions?: ReactNode;
  /** true 면 상단의 '입력한 상황' 칩 줄을 그리지 않는다(위저드는 오른쪽 요약 패널을 쓴다). */
  hideSituation?: boolean;
  /** true 면 상단 바를 그리지 않는다(결과 화면은 왼쪽 사이드바를 쓴다). */
  hideTopbar?: boolean;
}

export default function AppShell({ children, variant = 'light', actions, hideSituation = false, hideTopbar = false }: AppShellProps) {
  const { answers } = useWizard();
  const navigate = useNavigate();
  const chips = describeAnswers(answers);
  const dark = variant === 'dark';

  return (
    <div className={`${styles.app} ${dark ? styles.dark : ''}`}>
      {!hideTopbar && (
        <header className={`${actions ? styles.hasActions : ''} ${styles.topbar} ${dark ? styles.dark : ''}`}>
          <Link to="/" className={styles.brand}>
            <span>
              <span className={styles.brandName}>CiteGuard</span>
              <span className={styles.brandSub}>교통사고 상황 기반 법률·판례 안내</span>
            </span>
          </Link>
          {actions && <div className={styles.actions}>{actions}</div>}
          {!hideSituation && (
          <div className={styles.chipRow}>
            {chips.length === 0 ? (
              <span className={styles.chipEmpty}>질문에 답하면 여기에 입력한 상황이 표시돼요</span>
            ) : (
              chips.map((chip) => (
                <button
                  key={chip.key}
                  type="button"
                  className={styles.chip}
                  title="이 질문으로 이동"
                  onClick={() =>
                    navigate('/wizard', { state: { stepKey: chip.key } })
                  }
                >
                  {chip.eyebrow}: <b>{chip.text}</b>
                </button>
              ))
            )}
          </div>
          )}
        </header>
      )}
      <main className={styles.main}>{children}</main>
    </div>
  );
}
