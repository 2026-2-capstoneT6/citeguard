// 발표_대본 md 를 읽기 편한 Word 문서로 바꾼다.
const fs = require("fs");
const { Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell, WidthType, ShadingType, BorderStyle, LevelFormat, AlignmentType, Footer, PageNumber } = require("docx");
const [src, out] = process.argv.slice(2);
const F = "맑은 고딕";
const runs = (t, o = {}) => t.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map(x => x.startsWith("**") ? new TextRun({ text: x.slice(2, -2), bold: true, font: F, ...o }) : new TextRun({ text: x, font: F, ...o }));
const kids = []; let rows = null;
const flush = () => { if (!rows) return; const n = rows[0].length; const W = n === 2 ? [3000, 6638] : n === 4 ? [2738, 2300, 2300, 2300] : (rows[0][0] === "번호" ? [900, 4300, 4438] : [3300, 3500, 2838]);
  kids.push(new Table({ width: { size: 9638, type: WidthType.DXA }, columnWidths: W, rows: rows.map((r, i) => new TableRow({ children: r.map((c, j) => new TableCell({ width: { size: W[j], type: WidthType.DXA }, margins: { top: 80, bottom: 80, left: 120, right: 120 }, shading: i === 0 ? { type: ShadingType.CLEAR, fill: "EEF3FF" } : undefined, children: [new Paragraph({ children: runs(c, { size: 21, bold: i === 0 }) })] })) })) }));
  kids.push(new Paragraph({ children: [] })); rows = null; };
for (const ln of fs.readFileSync(src, "utf8").split("\n")) {
  if (ln.startsWith("|")) { const c = ln.split("|").slice(1, -1).map(x => x.trim()); if (/^-+$/.test(c[0])) continue; (rows = rows || []).push(c); continue; }
  flush();
  if (!ln.trim()) continue;
  let m;
  if (ln.startsWith("# ")) kids.push(new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun({ text: ln.slice(2), font: F })] }));
  else if (ln.startsWith("## ")) kids.push(new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: kids.length > 6, children: [new TextRun({ text: ln.slice(3), font: F })] }));
  else if (ln.startsWith("### ")) kids.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: ln.slice(4), font: F })] }));
  else if ((m = ln.match(/^\*\*(\d+)\. (.+?)\*\*\s+·\s+(.+?)\s+·\s+(.+)$/))) kids.push(new Paragraph({ keepNext: true, spacing: { before: 300, after: 80 }, border: { top: { style: BorderStyle.SINGLE, size: 6, color: "C9CED8", space: 6 } }, children: [new TextRun({ text: m[1] + "  ", bold: true, size: 32, color: "2F6BFF", font: F }), new TextRun({ text: m[2], bold: true, size: 26, font: F }), new TextRun({ text: "     " + m[3] + " · " + m[4], size: 18, color: "6B7487", font: F })] }));
  else if (ln.startsWith("> ")) kids.push(new Paragraph({ spacing: { after: 120, line: 400 }, indent: { left: 240 }, children: runs(ln.slice(2), { size: 28 }) }));
  else if ((m = ln.match(/^(\d+)\. (.+)$/))) kids.push(new Paragraph({ numbering: { reference: "num", level: 0 }, spacing: { after: 80, line: 340 }, children: runs(m[2], { size: 23 }) }));
  else if (ln.startsWith("- ")) kids.push(new Paragraph({ numbering: { reference: "bul", level: 0 }, spacing: { after: 100, line: 340 }, children: runs(ln.slice(2), { size: 23 }) }));
  else kids.push(new Paragraph({ spacing: { after: 100, line: 340 }, children: runs(ln, { size: 23 }) }));
}
flush();
const doc = new Document({
  styles: { default: { document: { run: { font: F, size: 23 } },
    title: { run: { font: F, size: 40, bold: true }, paragraph: { spacing: { before: 0, after: 240 }, keepNext: true } },
    heading1: { run: { font: F, size: 32, bold: true, color: "0A0F1C" }, paragraph: { spacing: { before: 360, after: 160 }, keepNext: true } },
    heading2: { run: { font: F, size: 26, bold: true, color: "2F6BFF" }, paragraph: { spacing: { before: 320, after: 60 }, keepNext: true } } } },
  numbering: { config: [{ reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 480, hanging: 240 } } } }] }, { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 600, hanging: 360 } } } }] }] },
  sections: [{ properties: { page: { margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "6B7487", font: F })] })] }) },
    children: kids }],
});
Packer.toBuffer(doc).then(b => { fs.writeFileSync(out, b); console.log("wrote", out, kids.length); });
