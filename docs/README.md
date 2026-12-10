# 문서

| 문서 | 내용 |
|---|---|
| [manual.md](manual.md) | 사용 설명서 — 서비스 쓰는 법, 직접 실행하는 법, REST·MCP 로 부르는 법 |
| [architecture.md](architecture.md) · [architecture.png](architecture.png) | 시스템 아키텍처와 처리 흐름 |
| [api.md](api.md) | API 명세 |
| [db-schema.md](db-schema.md) | DB schema |
| [evaluation/](evaluation/) | 데이터 구성(corpus-v1, v2), 평가 자료와 측정 결과(eval-data-v2), 충실도 표본 |
| [presentation/](presentation/) | 최종 발표 자료(PDF, PPTX), 대본, 발표 자료 원본 |
| [proposal.md](proposal.md) · [proposal-v3.pdf](proposal-v3.pdf) | 제안서 |
| [srs.md](srs.md) | 요구사항 명세 |

## 설계 결정

| ID | 결정 | 문서 |
|---|---|---|
| D-1 | 근거 부족 시 `200` + `flags:["insufficient_evidence"]` (에러 아님) | api.md |
| D-2 | streaming 은 `POST 202` → `GET stream` 2단계 (EventSource 사용) | api.md |
| D-3 | `unverifiable` 인용은 회색 "확인 필요". 숨기지 않는다 | api.md |
| D-4 | 무인증, `consultation_id` 로만 접근 | api.md |
| D-5 | Citation Gate 는 2단계 — `verification`(실존) + `consistency`(정합성) | api.md, architecture.md |
| D-7 | 인용 등급은 저장하지 않고 파생 — 기준이 바뀌어도 과거 기록을 다시 계산할 수 있게 | db-schema.md |
| D-B | 판결 전문 확보 가능 (2026-09-11 실측). 전문까지 chunking | db-schema.md |
| D-H | 평가·시연 범위는 교차로 사고(민사 + 형사) | evaluation/corpus-v2.md |
