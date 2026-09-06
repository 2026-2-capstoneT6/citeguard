# 백엔드 API 서버

담당: 강제희김

## 범위

- FastAPI 서버, 요청 오케스트레이션, SSE 스트리밍
- 판례 데이터 수집·전처리·청킹·적재 파이프라인
- 하이브리드 검색 인프라 (pgvector + Postgres FTS, RRF)
- **Citation Gate 구현** (사건번호 추출, DB 대조, 신뢰도 산출)
- 평가 자동화 하네스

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
  -p 5432:5432 pgvector/pgvector:pg16
```

초기화 SQL: `backend/db/init/01_pgvector.sql`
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

- 사건번호 정규식 기본형: `\d{4}[가-힣]{1,3}\d+` — 표기 변형(선고일 포함, 공백, 병렬 인용) 대응 필요
- 판정: `verified_exists` / `not_found` / `unverifiable`
- 인터페이스 계약: [../docs/architecture.md](../docs/architecture.md)
- 테스트: 실존 사건번호 20건 + 가상 사건번호 20건 픽스처로 검증
