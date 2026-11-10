import { useEffect, useRef, useState } from 'react';
import { TILES } from '../../data/guideTiles';
import styles from './HelpButton.module.css';

interface HelpButtonProps {
  /** 버튼 모양 클래스(예: '처음부터 다시 입력하기' 버튼과 같은 스타일) */
  className?: string;
}

/** 물음표 도움말 버튼. 누르면 서비스 안내 3가지를 말풍선으로 보여준다. */
export default function HelpButton({ className }: HelpButtonProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  return (
    <div className={styles.root} ref={rootRef}>
      <button
        type="button"
        className={className}
        aria-label="도움말"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        ?
      </button>
      {open && (
        <div className={styles.popover} role="dialog" aria-label="서비스 안내">
          {TILES.map((tile, i) => (
            <div key={tile.label} className={styles.item}>
              <span className={styles.num}>{i + 1}</span>
              <div>
                <div className={styles.label}>{tile.label}</div>
                <p className={styles.text}>{tile.text}</p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
