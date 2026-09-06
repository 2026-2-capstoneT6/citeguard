# 문서

작업 중인 초안·회의록·주간보고는 노션에서 관리하고, **확정본만 여기에 마크다운으로 커밋**한다.
(교수님 요구사항: 모든 프로젝트 결과물은 GitHub에 공개)

| 문서 | 상태 | 담당 |
|---|---|---|
| [proposal.md](proposal.md) — 제안서 | 작성 중 (9/10 마감) | 공동 |
| [srs.md](srs.md) — 요구사항 명세 | 미착수 | 공동 |
| [architecture.md](architecture.md) — 시스템 아키텍처 | 초안 | AI + BE |
| [api.md](api.md) — API 명세 | 미착수 | BE |
| [db-schema.md](db-schema.md) — DB 스키마 | 미착수 | BE |
| [evaluation/](evaluation/) — 평가 결과·ablation | 미착수 | AI |

## 우선순위

**1~2주차에 아래 2개를 먼저 확정**해야 세 파트가 병렬로 개발할 수 있다.

1. `api.md` — 상담 요청/응답 JSON 스키마 (특히 `citations[]` + 신뢰도)
2. `db-schema.md` — 판례 레코드 구조
