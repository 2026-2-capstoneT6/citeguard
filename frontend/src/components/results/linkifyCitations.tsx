import { Children, type ReactNode } from 'react';
import type { Components } from 'react-markdown';
import type { Citation } from '../../types/api';

const escapeRe = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

// Allow optional whitespace between every character so "도로교통법제19조" also matches
// "도로교통법 제19조" in the answer text.
const flexPattern = (ref: string) => [...ref].map(escapeRe).join('\\s*');

/**
 * Builds react-markdown `components` that turn case numbers and statute references
 * found in the answer text into buttons that open the matching citation.
 */
export function makeCitationComponents(
  citations: Citation[],
  onClick: (citation: Citation) => void,
  className: string,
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
      return child.split(splitter).map((part, i) => {
        if (i % 2 === 0) return part;
        const entry = entries.find((e) => e.exact.test(part));
        if (!entry) return part;
        return (
          <button key={i} type="button" className={className} onClick={() => onClick(entry.citation)}>
            {part}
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
