interface HelpButtonProps {
  /** 버튼 모양 클래스 */
  className?: string;
  /** 누르면 코치마크 도움말을 시작한다 */
  onClick: () => void;
}

/** 물음표 도움말 버튼. 누르면 화면 요소를 하나씩 짚어 주는 코치마크가 시작된다. */
export default function HelpButton({ className, onClick }: HelpButtonProps) {
  return (
    <button type="button" className={className} aria-label="도움말" aria-haspopup="dialog" onClick={onClick}>
      ?
    </button>
  );
}
