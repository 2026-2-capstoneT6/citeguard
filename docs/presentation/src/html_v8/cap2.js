// 단계별 질문 진행 화면과 이어 묻기 화면을 캡처한다.
const { chromium } = require("playwright"), path = require("path");
const U = "https://tdp17jyrxog312-8000.proxy.runpod.net", OUT = path.join(__dirname, "html/img/app");
const shot = (pg, n) => pg.screenshot({ path: path.join(OUT, n + ".png") }).then(() => console.log("shot", n));
const ok = async pg => { const b = pg.getByText("확인했습니다"); if (await b.count()) { await b.first().click(); await pg.waitForTimeout(500); } const s = pg.getByText("건너뛰기"); if (await s.count()) { await s.first().click().catch(() => {}); await pg.waitForTimeout(300); } };
const bottom = pg => pg.evaluate(() => document.querySelectorAll("*").forEach(e => { if (e.scrollHeight > e.clientHeight + 40 && getComputedStyle(e).overflowY.match(/auto|scroll/)) e.scrollTop = e.scrollHeight; }));
(async () => {
  const b = await chromium.launch();
  const c = await b.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1.5, locale: "ko-KR" });
  const pg = await c.newPage();
  try {
    await pg.goto(U + "/wizard", { waitUntil: "networkidle" }); await pg.waitForTimeout(1000); await ok(pg); await shot(pg, "w1");
    for (let i = 2; i <= 8; i++) {
      const opts = pg.locator("button").filter({ hasText: /^0[1-9]/ }); const n = await opts.count(); if (!n) break;
      await opts.nth(Math.min(1, n - 1)).click({ timeout: 6000 }); await pg.waitForTimeout(500);
      const next = pg.getByRole("button", { name: "다음" }); if (await next.count()) { await next.first().click({ timeout: 6000 }).catch(() => {}); await pg.waitForTimeout(900); }
      await shot(pg, "w" + i);
    }
  } catch (e) { console.log("wizard fail", e.message.slice(0, 160)); }
  try {
    await pg.goto(U + "/wizard", { waitUntil: "networkidle" }); await pg.waitForTimeout(1000); await ok(pg);
    const box = () => pg.locator('textarea, input[type="text"]').last();
    await box().fill("밤에 사거리에서 유턴 표시가 있는 곳에서 유턴을 했는데, 맞은편에서 직진해 오던 오토바이와 부딪혔어요. 신호는 빨간불이었어요.");
    await shot(pg, "c1_typed"); await box().press("Enter"); await pg.waitForURL("**/results*", { timeout: 20000 }); await pg.waitForTimeout(30000); await ok(pg);
    const ask = async (q, ms, n) => { await box().fill(q); await box().press("Enter"); await pg.waitForTimeout(ms); await bottom(pg); await pg.waitForTimeout(500); await shot(pg, n); };
    await ask("처벌은 얼마나 받게 되나요?", 20000, "f1_legal");
    await ask("도로교통법 제25조가 정확히 뭐라고 되어 있나요?", 16000, "f2_statute");
    await ask("감사합니다, 이해됐어요.", 6000, "f3_thanks");
  } catch (e) { console.log("chat fail", e.message.slice(0, 200)); }
  await b.close();
})();
