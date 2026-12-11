// src/*.html 을 합쳐 deck.html 을 만들고, Chromium 으로 장별 PNG, PDF, 미리보기 시트를 만든다.
// 사용: node render.js <HTML 폴더> <결과 폴더>. 경로는 이 파일이 있는 폴더 기준이다. 결과 폴더의 다른 파일은 지우지 않는다.
const fs = require("fs"), path = require("path"), { chromium } = require("playwright"), sharp = require("sharp");
const H = __dirname, SRC = path.join(H, process.argv[2] || "src8"), OUT = path.join(H, process.argv[3] || "out8");
(async () => {
  const html = fs.readdirSync(SRC).filter(f => f.endsWith(".html")).sort().map(f => fs.readFileSync(path.join(SRC, f), "utf8")).join("\n");   // script.json 같은 다른 파일은 뺀다
  fs.writeFileSync(path.join(H, "deck.html"), html);
  fs.mkdirSync(OUT, { recursive: true });
  const b = await chromium.launch();
  const pg = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await pg.goto("file://" + path.join(H, "deck.html"));
  await pg.evaluate(() => document.fonts.ready);
  await pg.waitForTimeout(600);
  const els = await pg.$$(".slide");
  const over = await pg.evaluate(() => [...document.querySelectorAll(".slide")].map((s, i) => {
    const r = [];
    const m = s.querySelector(".main");
    if (m && m.scrollHeight > 1082) r.push("MAIN " + m.scrollHeight);
    const bd = s.querySelector(".body");
    if (bd) {
      const br = bd.getBoundingClientRect();
      bd.querySelectorAll("*").forEach(e => {
        const q = e.getBoundingClientRect();
        if (q.bottom > br.bottom + 4 || q.right > br.right + 4) r.push("OUT:" + (e.className || e.tagName) + ":" + Math.round(q.bottom - br.bottom) + "/" + Math.round(q.right - br.right));
        const p = e.parentElement.getBoundingClientRect();
        if (e.parentElement !== bd && (q.bottom > p.bottom + 6 || q.right > p.right + 6) && getComputedStyle(e).position !== "absolute") r.push("IN:" + (e.className || e.tagName) + ":" + Math.round(q.bottom - p.bottom) + "/" + Math.round(q.right - p.right));
      });
    }
    return r.length ? (i + 1) + ": " + [...new Set(r)].slice(0, 8).join(" | ") : null;
  }).filter(Boolean));
  console.log(over.join("\n") || "넘침 없음");
  for (let i = 0; i < els.length; i++) await els[i].screenshot({ path: path.join(OUT, "s" + String(i + 1).padStart(2, "0") + ".png") });
  await pg.pdf({ path: path.join(OUT, "deck.pdf"), width: "1920px", height: "1080px", printBackground: true, preferCSSPageSize: true });
  const notes = await pg.$$eval(".slide", s => s.map(x => x.dataset.note || ""));
  fs.writeFileSync(path.join(OUT, "notes.json"), JSON.stringify(notes, null, 1));
  await b.close();
  const n = els.length;
  for (let k = 0; k < n; k += 4) {
    const comp = [];
    for (let j = 0; j < 4 && k + j < n; j++) comp.push({ input: await sharp(path.join(OUT, "s" + String(k + j + 1).padStart(2, "0") + ".png")).resize(1200, 675).toBuffer(), left: (j % 2) * 1210, top: Math.floor(j / 2) * 685 });
    await sharp({ create: { width: 2410, height: 1360, channels: 3, background: "#888888" } }).composite(comp).jpeg({ quality: 88 }).toFile(path.join(OUT, "sheet-" + String(k / 4 + 1).padStart(2, "0") + ".jpg"));
  }
  console.log(n, "slides");
})();
