// 외부 자료(법령 원문, 논문 첫 화면)와 기술 로고를 받아 둔다.
const { chromium } = require("playwright"), path = require("path"), fs = require("fs");
const OUT = path.join(__dirname, "html/img/web"); fs.mkdirSync(OUT, { recursive: true });
(async () => {
  const b = await chromium.launch();
  const c = await b.newContext({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1.5, locale: "ko-KR" });
  const go = async (name, url, wait = 3500, opt = {}) => {
    const pg = await c.newPage();
    try { await pg.goto(url, { waitUntil: "domcontentloaded", timeout: 30000 }); await pg.waitForTimeout(wait); await pg.screenshot({ path: path.join(OUT, name + ".png"), ...opt }); console.log("ok", name, await pg.title()); }
    catch (e) { console.log("fail", name, e.message.slice(0, 120)); }
    await pg.close();
  };
  await go("law35", "https://www.law.go.kr/법령/도로교통법/제35조", 6000);
  await go("arxiv_liu", "https://arxiv.org/abs/2606.21155");
  await go("arxiv_hallu", "https://arxiv.org/abs/2602.01031");
  await go("mcp", "https://modelcontextprotocol.io/", 4000);
  await b.close();
  for (const s of ["react", "typescript", "fastapi", "postgresql", "python", "huggingface", "nvidia", "docker", "modelcontextprotocol", "vite", "pytorch", "alibabacloud"]) {
    try { const r = await fetch("https://cdn.simpleicons.org/" + s); if (r.ok) { fs.writeFileSync(path.join(OUT, "logo_" + s + ".svg"), await r.text()); console.log("logo", s); } else console.log("nologo", s, r.status); }
    catch (e) { console.log("logo fail", s); }
  }
})();
