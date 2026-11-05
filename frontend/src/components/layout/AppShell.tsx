import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { useWizard } from '../../context/WizardContext';
import { describeAnswers } from '../../lib/describeAnswer';
import styles from './AppShell.module.css';

interface AppShellProps {
  children: ReactNode;
  variant?: 'light' | 'dark';
  /** 상단 바 오른쪽(로고 줄)에 놓을 버튼 등 */
  actions?: ReactNode;
}

export default function AppShell({ children, variant = 'light', actions }: AppShellProps) {
  const { answers } = useWizard();
  const chips = describeAnswers(answers);
  const dark = variant === 'dark';

  return (
    <div className={`${styles.app} ${dark ? styles.dark : ''}`}>
      <header className={`${actions ? styles.hasActions : ''} ${styles.topbar} ${dark ? styles.dark : ''}`}>
        <Link to="/" className={styles.brand}>
          <img src="/favicon.png" alt="" className={styles.brandMark} />
          <span>
            <span className={styles.brandName}>CiteGuard</span>
            <span className={styles.brandSub}>교통사고 상황 기반 법률·판례 안내</span>
          </span>
        </Link>
        {actions && <div className={styles.actions}>{actions}</div>}
        <div className={styles.chipRow}>
          {chips.length === 0 ? (
            <span className={styles.chipEmpty}>질문에 답하면 여기에 입력한 상황이 표시돼요</span>
          ) : (
            chips.map((chip) => (
              <span key={chip.key} className={styles.chip}>
                {chip.eyebrow}: <b>{chip.text}</b>
              </span>
            ))
          )}
        </div>
      </header>
      <main className={styles.main}>{children}</main>
    </div>
  );
}
