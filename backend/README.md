# 백엔드 API 서버

담당: 강제희김

## 범위

- FastAPI 서버 구조와 상담 요청 흐름 (답변 생성 → 인용 검증 → 저장 → 응답)
- SSE streaming endpoint: 답변을 쓰는 대로 보내고 검증 결과를 이어지는 이벤트로 보낸다
- DB schema, 상담 기록과 인용 검증 결과 저장
- 판례·조문 조회 API, 피드백 API, 오류 응답 형식
- 판례 데이터 수집·전처리 (AI 파트와 함께)

검색, 답변 생성, Citation Gate 는 `ai/src` 에 있고 백엔드가 import 해서 부른다. 구현 설명은 [../ai/README.md](../ai/README.md) 에 있다.

## API

| Method | 경로 | 내용 |
|---|---|---|
| POST | `/api/consultations` | 상담 요청. `stream: true` 면 202 와 id 를 돌려준다 |
| GET | `/api/consultations/{id}/stream` | 답변 streaming (SSE) |
| GET | `/api/consultations/{id}` | 저장된 상담 다시 불러오기 |
| POST | `/api/consultations/{id}/messages` | 이어지는 질문 |
| POST | `/api/consultations/{id}/feedback` | 별점·의견·잘못된 인용 제보 |
| GET | `/api/cases/{case_no}` | 판례 원문 |
| GET | `/api/statutes/{ref_key}` | 조문 원문 |
| POST | `/api/verify` | 붙여 넣은 글의 인용 검증 |
| — | `/mcp` | 검증 도구의 MCP 서버 (`CITEGUARD_MCP=1` 일 때) |

요청·응답 형식은 [../docs/api.md](../docs/api.md) 에 있다.

## 실행

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt -r ai/requirements.txt
cp .env.example .env    # 값 채우기

uvicorn app.main:app --reload --app-dir backend
```

- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs (`CITEGUARD_PUBLIC=1` 이면 꺼진다)
- `frontend/dist` 가 있으면 같은 주소에서 화면도 함께 제공한다
- `CITEGUARD_AI=stub` 이면 AI 없이 고정 답변을 돌려준다 (화면만 볼 때)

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
│  ├─ main.py         FastAPI 진입점, API, 요청 횟수 제한, 화면 제공
│  └─ mcp_server.py   검증 도구를 MCP 서버로 공개
└─ db/init/           DB 초기화 SQL (pgvector 확장, schema)
```

## 운영 설정

| 환경 변수 | 뜻 |
|---|---|
| `RATE_LIMIT_PER_10MIN` | IP 당 10분 동안의 요청 수 상한 (기본 30) |
| `TRUSTED_IP_HEADER` | 앞단 프록시가 접속자 IP 를 넣어 주는 헤더 이름. 적지 않으면 연결의 실제 주소를 쓴다 |
| `CITEGUARD_MCP` | `1` 이면 `/mcp` 를 연다 |
| `MCP_ALLOWED_HOSTS` | `/mcp` 를 공개 주소로 받을 때 그 호스트 이름. 비우면 이 컴퓨터에서 온 요청만 받는다 |
