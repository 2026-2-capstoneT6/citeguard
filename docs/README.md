# 문서

작업 중인 초안·회의록·주간보고는 노션에서 관리하고, **확정본만 여기에 마크다운으로 커밋**한다.
(교수님 요구사항: 모든 프로젝트 결과물은 GitHub에 공개)

| 문서 | 상태 | 담당 |
|---|---|---|
| [proposal.md](proposal.md) — 제안서 | **제출 완료 (v3, 2026-09-10)** | 공동 |
| [srs.md](srs.md) — 요구사항 명세 | 초안 | 공동 |
| [architecture.md](architecture.md) — 시스템 아키텍처 | **제안서 v3 반영** | AI + BE |
| [api.md](api.md) — API 명세 | **v1 확정** | BE |
| [db-schema.md](db-schema.md) — DB 스키마 | **v1 확정** | BE |
| [evaluation/](evaluation/) — 평가 결과·ablation | [corpus-v1.md](evaluation/corpus-v1.md) 작성 | AI |
| [proposal-v3.pdf](proposal-v3.pdf) — 제안서 제출본 원본 | 제출 완료 | 공동 |
| [architecture.png](architecture.png) · [architecture.drawio](architecture.drawio) — 구성도 | 제안서 v3 기준 | AI + BE |
| [mentoring/](mentoring/) — 멘토링 자료(사전 자료·피드백·보고서·면담·진행 상황) | 보관용 (1차). 원본은 노션 | 공동 |

## 병렬 개발 가능 상태

`api.md`와 `db-schema.md`가 확정되어 세 파트가 서로 기다리지 않고 개발할 수 있다.

- **FE**: `api.md`의 열거형·응답 스키마로 위저드 폼과 화면을 만든다. 백엔드 없이 목 JSON으로 시작 가능
- **BE**: `backend/db/init/02_schema.sql` 실행 후 엔드포인트 구현
- **AI**: `db-schema.md`의 RRF 쿼리를 기준으로 검색 파이프라인 구현

스키마를 바꿔야 하면 **문서를 먼저 고치고 세 파트에 공유**한다.

## 확정된 설계 결정

| ID | 결정 | 문서 |
|---|---|---|
| D-1 | 근거 부족 시 `200` + `flags:["insufficient_evidence"]` (에러 아님) | api.md |
| D-2 | 스트리밍은 `POST 202` → `GET stream` 2단계 (EventSource 사용) | api.md |
| D-3 | `unverifiable` 인용은 회색 배지 "확인 필요". 숨기지 않는다 | api.md |
| D-4 | MVP 무인증, `consultation_id`로만 접근 | api.md |
| D-A | 한국어 키워드 검색은 `simple` + `pg_trgm`으로 시작 | db-schema.md |
| D-5 | Citation Gate는 **2단계** — `verification`(실존) + `consistency`(정합성) | api.md, architecture.md |
| D-6 | `consistency`는 Gate v1에서 항상 `not_checked`. FE는 처음부터 분기 준비 | api.md, frontend/README.md |
| D-7 | 인용 신뢰 등급은 **저장하지 않고 파생** — 기준 변경 시 과거 기록 재계산 가능하게 | db-schema.md |
| D-B | **`full_text` 확보 가능** (2026-09-11 실측). 전문까지 청킹 | db-schema.md |

## 남은 결정 대기

| ID | 내용 | 기한 |
|---|---|---|
| D-C | HNSW 파라미터 튜닝 | 데이터 규모 확정 후 |
| D-E | 형태소 분석기 도입 여부 | 검색 지표 1차 측정 후 |
| D-F | 형사 판례 검색 노출 정책 — 수집은 전부, 검색 시 `case_type` 필터 여부 | 골든셋 작성 시 |
