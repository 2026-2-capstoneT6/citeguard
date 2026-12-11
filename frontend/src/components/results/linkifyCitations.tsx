import { Children, type ReactNode } from 'react';
import type { Components } from 'react-markdown';
import type { Citation } from '../../types/api';
import { flexPattern } from '../../lib/citationIndex';
import { citationGrade } from '../../lib/citationGrade';

interface CitationLinkOptions {
  /** ref_no → 번호. 있으면 판례 인용에 번호 칩을 붙여 오른쪽 '관련 판례' 카드와 연결한다. */
  numbers?: { get: (refNo: string) => number | undefined };
  /** 칩에 마우스/포커스가 올라가면(null 이면 벗어나면) 알린다. */
  onHover?: (refNo: string | null) => void;
  /** 번호 칩 모양 클래스 */
  badgeClassName?: string;
}

/**
 * Builds react-markdown `components` that turn case numbers and statute references
 * found in the answer text into buttons that open the matching citation.
 */
export function makeCitationComponents(
  citations: Citation[],
  onClick: (citation: Citation) => void,
  className: string,
  { numbers, onHover, badgeClassName }: CitationLinkOptions = {},
): Components {
  // first citation wins for a given ref_no; longest patterns first so they win in the alternation
  const unique = [...new Map(citations.map((c) => [`${c.ref_type}:${c.ref_no}`, c])).values()]
    .filter((c) => c.ref_no)
    .sort((a, b) => b.ref_no.length - a.ref_no.length);
  if (unique.length === 0) return {};

  const entries = unique.map((c) => ({ citation: c, exact: new RegExp(`^${flexPattern(c.ref_no)}$`) }));
  const splitter = new RegExp(`(${unique.map((c) => flexPattern(c.ref_no)).join('|')})`);

  const linkify = (node: ReactNode): ReactNode =>
    Children.map(node, (child) => {
      if (typeof child !== 'string') return child;
      const parts = child.split(splitter);
      // 합쳐진 사건번호('98다14252, 14269')는 뒤에 붙은 번호까지 칩 안에 넣는다. 칩 밖에 숫자만 남아 보이지 않게.
      const tails: Record<number, string> = {};
      for (let k = 1; k < parts.length; k += 2) {
        const isCasePart = entries.find((e) => e.exact.test(parts[k]))?.citation.ref_type === 'court_case';
        const m = isCasePart ? /^\s*,\s*\d{3,6}(?![0-9가-힣])/.exec(parts[k + 1] ?? '') : null;   // 조문 뒤의 숫자는 건드리지 않는다
        if (m) {
          tails[k] = m[0];
          parts[k + 1] = parts[k + 1].slice(m[0].length);
        }
      }
      return parts.map((part, i) => {
        if (i % 2 === 0) return part;
        const entry = entries.find((e) => e.exact.test(part));
        if (!entry) return part + (tails[i] ?? '');
        const { citation } = entry;
        const isCase = citation.ref_type === 'court_case';
        const num = isCase ? numbers?.get(citation.ref_no) : undefined;
        // 칩 색 = 검증 등급. 오른쪽 목록의 배지와 같게, '인용 오류 의심'은 '부분 검증'으로 합쳐 보여준다.
        const grade = citationGrade(citation);
        const gradeKey = grade.key === 'contradict' ? 'partial' : grade.key;
        return (
          <button
            key={i}
            type="button"
            className={className}
            data-cite-ref={isCase ? citation.ref_no : undefined}
            data-grade={gradeKey}
            title={gradeKey === 'partial' ? '부분 검증' : grade.label}
            data-coach={isCase ? 'chip' : undefined}
            aria-label={num ? `${part} (관련 판례 ${num}번)` : undefined}
            onClick={() => onClick(citation)}
            onMouseEnter={isCase ? () => onHover?.(citation.ref_no) : undefined}
            onMouseLeave={isCase ? () => onHover?.(null) : undefined}
            onFocus={isCase ? () => onHover?.(citation.ref_no) : undefined}
            onBlur={isCase ? () => onHover?.(null) : undefined}
          >
            {num && <span className={badgeClassName}>{num}</span>}
            {part}
            {isCase ? (tails[i] ?? '') : ''}
          </button>
        );
      });
    });

  // text nodes live inside these elements in the markdown tree
  return {
    p: ({ children }) => <p>{linkify(children)}</p>,
    li: ({ children }) => <li>{linkify(children)}</li>,
    strong: ({ children }) => <strong>{linkify(children)}</strong>,
    em: ({ children }) => <em>{linkify(children)}</em>,
  };
}
