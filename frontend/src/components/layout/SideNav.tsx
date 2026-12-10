import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useWizard } from '../../context/WizardContext';
import { deleteSession, loadSessions, type SavedSession } from '../../lib/sessionStore';
import styles from './SideNav.module.css';

/**
 * 시작 화면의 왼쪽 사이드바. 결과 화면(ChatPanel)의 사이드바와 같은 모양이다:
 * 로고 · 접기 버튼 · 새 상담 · 상담 내역(이 브라우저에 저장된 지난 상담).
 */
export default function SideNav({ onNew }: { onNew: () => void }) {
  const navigate = useNavigate();
  const { restore } = useWizard();
  const [open, setOpen] = useState(() => window.innerWidth >= 1100);
  const [historyOpen, setHistoryOpen] = useState(true);
  const [sessions, setSessions] = useState<SavedSession[]>(loadSessions);

  const openSession = (saved: SavedSession) => {
    restore(saved.answers, saved.id);
    navigate('/results');
  };

  return (
    <aside className={`${styles.side} ${open ? styles.open : ''}`} aria-label="메뉴">
      <div className={styles.top}>
        <Link to="/" className={styles.brand}>
          <img src="/logo.png" alt="" className={styles.logo} />
          CiteGuard
        </Link>
        <button
          type="button"
          className={styles.toggle}
          aria-label={open ? '메뉴 접기' : '메뉴 펼치기'}
          title={open ? '메뉴 접기' : '메뉴 펼치기'}
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          <img src="/logo.png" alt="" className={styles.toggleLogo} />
          <svg className={styles.toggleIcon} width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <rect x="3" y="4" width="18" height="16" rx="3" />
            <path d="M9 4v16" />
          </svg>
        </button>
      </div>

      <button type="button" className={styles.item} title="새 상담" aria-label="새 상담" onClick={onNew}>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M12 5v14M5 12h14" />
        </svg>
        <span className={styles.label}>새 상담</span>
      </button>

      <button
        type="button"
        className={styles.item}
        title="상담 내역"
        aria-label="상담 내역"
        aria-expanded={open && historyOpen}
        onClick={() => {
          if (!open) {
            setOpen(true);
            setHistoryOpen(true);
          } else setHistoryOpen((v) => !v);
        }}
      >
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="12" cy="12" r="9" />
          <path d="M12 7v5l3 2" />
        </svg>
        <span className={styles.label}>상담 내역</span>
        <svg className={`${styles.chevron} ${historyOpen ? styles.chevronOpen : ''}`} width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M6 9l6 6 6-6" />
        </svg>
      </button>

      {open && historyOpen && (
        <div className={styles.history}>
          {sessions.length === 0 ? (
            <div className={styles.empty}>아직 상담 내역이 없어요.</div>
          ) : (
            sessions.map((s) => (
              <div key={s.id} className={styles.row}>
                <button type="button" className={styles.rowBtn} title={s.title} onClick={() => openSession(s)}>
                  {s.title}
                </button>
                <button
                  type="button"
                  className={styles.rowDelete}
                  aria-label={`${s.title} 상담 기록 지우기`}
                  title="이 상담 기록 지우기"
                  onClick={() => {
                    deleteSession(s.id);
                    setSessions(loadSessions());
                  }}
                >
                  ✕
                </button>
              </div>
            ))
          )}
        </div>
      )}
    </aside>
  );
}
