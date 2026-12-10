// 모바일 화면을 다시 캡처한다 (첫 화면은 그림이 뜰 때까지 기다리고, 질문 화면은 안내 창을 닫은 뒤).
const { chromium } = require("playwright"), path = require("path");
const U = "https://tdp17jyrxog312-8000.proxy.runpod.net", OUT = path.join(__dirname, "html/img/app");
(async () => {
  const b = await chromium.launch();
  const m = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, locale: "ko-KR", isMobile: true, hasTouch: true });
  const p = await m.newPage();
  await p.goto(U + "/", { waitUntil: "networkidle" }); await p.waitForTimeout(5000);
  await p.screenshot({ path: path.join(OUT, "m1_landing.png") });
  await p.evaluate(() => window.scrollBy(0, 700)); await p.waitForTimeout(1500);
  await p.screenshot({ path: path.join(OUT, "m1b_landing.png") });
  await p.goto(U + "/wizard", { waitUntil: "networkidle" }); await p.waitForTimeout(1200);
  const ok = p.getByText("확인했습니다"); if (await ok.count()) { await ok.first().click(); await p.waitForTimeout(700); }
  await p.screenshot({ path: path.join(OUT, "m2_wizard.png") });
  const box = p.locator('textarea, input[type="text"]').last();
  await box.fill("밤에 사거리에서 유턴 표시가 있는 곳에서 유턴을 했는데, 맞은편에서 직진해 오던 오토바이와 부딪혔어요. 신호는 빨간불이었어요.");
  await box.press("Enter"); await p.waitForURL("**/results*", { timeout: 20000 }).catch(() => {}); await p.waitForTimeout(30000);
  const sk = p.getByText("건너뛰기"); if (await sk.count()) { await sk.first().click().catch(() => {}); await p.waitForTimeout(500); }
  await p.screenshot({ path: path.join(OUT, "m3_answer.png") });
  await b.close(); console.log("done");
})();
