# 백엔드 API 서버

담당: 강제희김

## 범위

- FastAPI 서버, 요청 오케스트레이션, SSE 스트리밍
- 판례 데이터 수집·전처리·청킹·적재 파이프라인
- 하이브리드 검색 인프라 (pgvector + pg_trgm, RRF)
- **Citation Gate 구현** — 인용 추출 → 실존 검증 → 정합성 검증 → 신뢰 등급 산출
- 평가 자동화 하네스

## 담당 지표

| 지표 | 목표 |
|---|---|
| 인용 실존 검증 정확도 | ≥ 0.95 |
| P95 응답 지연 | 첫 토큰 ≤ 3초, 전체 완료 ≤ 10초 |

## 세팅

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env    # 값 채우기

uvicorn app.main:app --reload --app-dir backend
```

- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs

## DB

```bash
docker run -d --name citeguard-db \
  -e POSTGRES_USER=citeguard -e POSTGRES_PASSWORD=devpassword -e POSTGRES_DB=citeguard \
  -p 5432:5432 \
  -v "$(pwd)/backend/db/init:/docker-entrypoint-initdb.d:ro" pgvector/pgvector:pg16
```

위처럼 `backend/db/init` 을 연결하면 컨테이너가 처음 뜰 때 schema 가 만들어집니다. 연결하지 않고 띄웠다면 아래처럼 직접 실행합니다 (Windows/PowerShell):

```powershell
docker cp backend/db/init/01_pgvector.sql citeguard-db:/tmp/01_pgvector.sql
docker cp backend/db/init/02_schema.sql   citeguard-db:/tmp/02_schema.sql
docker exec -i citeguard-db psql -U citeguard -d citeguard -f /tmp/01_pgvector.sql
docker exec -i citeguard-db psql -U citeguard -d citeguard -f /tmp/02_schema.sql
```

> ⚠️ **`Get-Content 파일 | docker exec -i ... psql` 방식은 쓰지 말 것.** PowerShell이 파이프로 넘기는 과정에서 한글이 깨진다. `case_no_norm` 생성 컬럼의 정규식(`[^0-9가-힣]`)처럼 SQL 문자열 안에 한글이 있는 부분이 조용히 손상되고, 스키마 생성 자체는 에러 없이 성공하지만 나중에 실제 데이터를 넣을 때 터진다. `docker cp` + `-f`로 파일을 통째로 복사해 컨테이너 안에서 직접 읽게 하면 이 문제가 없다.
>
> 이미 파이프 방식으로 세팅했다면 아래로 `case_no_norm`이 깨졌는지 확인:
> ```bash
> docker exec -i citeguard-db psql -U citeguard -d citeguard -c "SELECT generation_expression FROM information_schema.columns WHERE table_name='cases' AND column_name='case_no_norm';"
> ```
> 결과에 `가-힣` 대신 `?`나 이상한 문자가 보이면 컬럼을 다시 만들어야 한다:
> ```sql
> ALTER TABLE cases DROP COLUMN case_no_norm;
> ALTER TABLE cases ADD COLUMN case_no_norm TEXT GENERATED ALWAYS AS (
>     regexp_replace(case_no, '[^0-9가-힣]', '', 'g')
> ) STORED;
> CREATE INDEX IF NOT EXISTS idx_cases_case_no_norm ON cases (case_no_norm);
> ```

스키마 정의: [../docs/db-schema.md](../docs/db-schema.md)

## 구조

```
backend/
├─ app/
│  └─ main.py       FastAPI 진입점
└─ db/init/         DB 초기화 SQL
```

`ai/src`의 파이프라인을 import해서 사용한다. MVP 단계에서는 별도 서비스로 분리하지 않는다.

## Citation Gate 구현 노트

알고리즘 설계는 AI 파트, 구현은 백엔드다. 계약은 [../docs/api.md](../docs/api.md)를 따른다.

**v1 — 1단계 실존 검증 (Phase 2, MVP)**

- 사건번호 정규식: **`(?<!\d)\d{2,4}[가-힣]{1,3}\d+`**

  > ⚠️ `\d{4}`로 쓰면 안 된다. **90년대 이전 사건번호는 연도가 2자리**다(`98도549`, `82도1018`).
  > 실측 결과 `\d{4}` 정규식은 참조판례 27건 중 5건(18.5%)을 놓쳤다.
  > 놓친 인용은 검증 대상에서 빠지거나 `not_found`로 오판되어 실존 검증 정확도를 직접 깎는다.
  > 앞의 `(?<!\d)`는 `2022다287284`에서 `22다287284`만 잘려 나오는 것을 막는다.

  대응해야 할 표기 변형: 선고일 포함(`대법원 2019. 5. 14. 선고 2019다12345 판결`),
  공보 정보 괄호(`(공1998상, 1416)`), 병렬 인용(쉼표로 여러 건), 항목 번호(`[1] 대법원 …`)
- 정규화 후 `cases.case_no_norm`과 대조. 법령은 `statutes.ref_key`
- `verification`: `verified_exists` / `not_found` / `unverifiable`
- 이 단계에서 `consistency`는 **항상 `not_checked`로 내려보낸다**

**v2 — 2단계 정합성 검증 (Phase 3)**

- `verified_exists`인 인용만 대상
- 답변에서 해당 인용이 뒷받침하는 주장 문장을 잘라내 `claim_text`에 담고, 판례의 `summary`(판결요지)와 함께 함의 판정
- `consistency`: `entailment` / `neutral` / `contradiction`
- 결과는 `consultation_citations`에 행 단위로 저장 — 이게 곧 평가 데이터다

**테스트**: `ai/eval/citation_fixtures.json` 60건 (실존 20 / 미실존 20 / 왜곡 20)
