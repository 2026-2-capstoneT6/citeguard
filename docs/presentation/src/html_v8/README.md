# 최종 발표 자료 원본

발표 자료는 HTML 로 쓰고 Chromium 으로 장별 이미지를 찍은 뒤 PPTX 로 묶습니다.

| 파일 | 내용 |
|---|---|
| `src7/` | 장별 HTML 원본 (머리말·스타일, 문제, 서비스, 기술, 결과) |
| `build8.py` | `src7` 의 장을 본문과 부록 순서로 다시 배치하고 대본을 넣어 `src8` 을 만듦 |
| `src8/` | 최종 순서의 HTML 과 대본(`script.json`) |
| `render.js` | HTML → 장별 PNG, PDF (`node render.js src8 out8`) |
| `pack8.js` | PNG 와 대본 → PPTX (`node pack8.js 출력.pptx`) |
| `mkdocx.js` | 대본 md → Word |
| `cap2.js`, `cap_m.js`, `cap_web.js` | 서비스 화면과 참고 자료 화면 캡처 |
| `img/app/` | 서비스 화면 캡처 |

필요한 도구: Node, `playwright`, `sharp`, `pptxgenjs`, `docx`.

기사 그래픽, 논문·법령 사이트 화면, 판결문 발췌 이미지는 다른 곳의 저작물이라 이 폴더에 넣지 않았습니다(`img/res/`, `img/web/*.png`, `img/judgment.png`).
다시 렌더링하려면 각 장의 출처 표기에 있는 자료를 같은 이름으로 넣어야 합니다. `cap_web.js` 가 사이트 화면을 다시 받아 줍니다.
