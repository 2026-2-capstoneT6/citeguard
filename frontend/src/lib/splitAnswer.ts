export interface AnswerSection {
  /** null when the answer has no headings at all (rendered as a single plain block). */
  title: string | null;
  body: string;
}

// A heading is a line that is only `## title` or only `**title**`.
const HEADING_RE = /^\s*(?:#{1,4}\s+(.+?)|\*\*([^*\n]+)\*\*)\s*$/;

/**
 * Splits a markdown answer into titled sections so the UI can render each one
 * as its own card. Text before the first heading becomes a "상황 요약" section.
 * Safe on partial (still streaming) text.
 */
export function splitAnswer(answer: string): AnswerSection[] {
  const sections: AnswerSection[] = [];
  let current: AnswerSection | null = null;
  let preamble: string[] = [];

  for (const line of answer.split('\n')) {
    const match = HEADING_RE.exec(line);
    if (match) {
      if (!current && preamble.some((l) => l.trim())) {
        sections.push({ title: '상황 요약', body: preamble.join('\n').trim() });
      }
      preamble = [];
      current = { title: (match[1] ?? match[2]).trim(), body: '' };
      sections.push(current);
    } else if (current) {
      current.body += (current.body ? '\n' : '') + line;
    } else {
      preamble.push(line);
    }
  }

  if (sections.length === 0) {
    // No headings from the backend: fall back to one bubble per paragraph.
    // A list block stays attached to the paragraph that introduces it.
    const blocks: string[] = [];
    for (const block of answer.split(/\n{2,}/)) {
      const text = block.trim();
      if (!text) continue;
      if (blocks.length && /^([-*]|\d+\.)\s/.test(text)) {
        blocks[blocks.length - 1] += '\n\n' + text;
      } else {
        blocks.push(text);
      }
    }
    return blocks.map((body) => ({ title: null, body }));
  }
  return sections.map((s) => ({ ...s, body: s.body.trim() }));
}
