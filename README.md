# CiteGuard

> 교통사고 판례 안내와 인용 검증 — 2026-2 캡스톤디자인 5분반 Team 6

교통사고 상황을 입력하면 실제 판례를 찾아 답하고, 답변에 인용된 판례가 **실제로 있는지**와 **내용이 맞는지**를 검사해 원문과 함께 보여 주는 웹 서비스입니다.
과실 비율을 판정하거나 법률 자문을 대신하지 않습니다.

![첫 화면](docs/manual/img/00_landing.png)

- 사용 방법: [docs/manual.md](docs/manual.md)
- 최종 발표 자료: [docs/presentation/](docs/presentation/)

---

## 왜 만들었나

언어 모델은 판례를 조회하지 않고 그럴듯한 사건번호를 이어 씁니다. 같은 공개 모델에 교차로 사고 질문 50개를 물었을 때, 모델이 인용한 판례 151건 중 133건(88.1%)이 존재하지 않는 번호였습니다.
법원행정처 설문(2026.10)에서는 법관 360명 중 243명이 AI가 만든 허위 판례 인용을 경험했고, 그중 65.4%는 번호는 진짜인데 내용이 바뀐 경우였습니다.

CiteGuard는 RAG에 검증 단계를 더해 이 두 가지를 거릅니다.

## 어떻게 동작하나

![시스템 구성](docs/architecture.png)

| 단계 | 하는 일 | 구성 |
|---|---|---|
| 찾기 | 질문과 뜻이 가까운 판례를 찾아 5건으로 좁힘 | BGE-M3 dense retrieval → metadata tag re-ranking → Cross-encoder (bge-reranker-v2-m3) |
| 답하기 | 찾은 판례만 근거로 답하고 문장마다 출처를 붙임 | Qwen2.5-32B-Instruct (vLLM), system prompt |
| 검사 (Citation Gate) | 1단계: 인용한 번호가 DB에 있는지 대조. 2단계: 문장이 판결요지와 맞는지 판정 | regex 추출 + DB 대조, mDeBERTa-v3 NLI 분류기 (법률 문장 쌍으로 fine-tuning) |
| 이어지는 대화 | 모델이 필요할 때 판례 검색·조문 조회 도구를 호출. 근거 없는 법적 판단은 고쳐 쓰게 함 | Tool-calling harness, 줄 단위 출력 검사 |
| 공개 | 검증 기능을 다른 AI 앱에서 도구로 사용 | MCP 서버 (`/mcp`), REST (`/api/verify`) |

자세한 구조는 [docs/architecture.md](docs/architecture.md) 에 있습니다.

## 측정 결과

교차로 교통사고 질문 50개(정답 판례 포함) 기준입니다. 측정 방법과 전체 결과는 [docs/evaluation/eval-data-v2.md](docs/evaluation/eval-data-v2.md) 에 있습니다.

| 항목 | 처음 | 현재 |
|---|---|---|
| 존재하지 않는 판례 인용 (같은 모델, 적용 전후) | 88.1% | 0% |
| 정답 판례 검색 (상위 10건 / 1위) | 33 / 13 | 49 / 39 |
| 인용 번호 실존 판별 (50건) | — | 50 / 50 |
| 뜻을 뒤집은 인용 통과 (20건) | 10 | 3 |
| 맞는 인용 인정 (20건) | 18 | 20 |
| 답변 시간 (첫 token / 전체) | — / 26초 | 1.1초 / 약 10초 |
| 이어지는 질문 18건의 없는 판례 인용 | — | 0건 |

데이터는 법제처 공개 판례 중 교차로 교통사고 범위의 1,783건(chunk 13,700개)과 법령 조문 1,081행입니다. 범위를 정한 경위는 [docs/evaluation/corpus-v2.md](docs/evaluation/corpus-v2.md) 에 있습니다.

---

## 폴더 구조

```
citeguard/
├─ ai/
│  ├─ src/        검색, prompt, Citation Gate, NLI, tool-calling harness
│  ├─ scripts/    판례·법령 수집, 적재, embedding, NLI fine-tuning
│  └─ eval/       평가 자료, 측정 스크립트, 결과 (pod/ 는 GPU 서버에서 돌린 것)
├─ backend/
│  ├─ app/        FastAPI 서버, SSE streaming, 인용 검증 API, MCP 서버
│  └─ db/init/    DB 초기화 SQL
├─ frontend/      React + TypeScript
├─ deploy/pod/    GPU 서버 실행 스크립트
└─ docs/          사용 설명서, 아키텍처, API·DB 명세, 평가 결과, 발표 자료
```

## 실행

요약입니다. 전체 순서와 모델 준비는 [docs/manual.md](docs/manual.md) 2부에 있습니다.

```bash
git clone https://github.com/2026-2-capstoneT6/citeguard.git && cd citeguard
cp .env.example .env                                   # 값 채우기
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt -r ai/requirements.txt

docker run -d --name citeguard-db -e POSTGRES_USER=citeguard -e POSTGRES_PASSWORD=devpassword \
  -e POSTGRES_DB=citeguard -p 5432:5432 \
  -v "$(pwd)/backend/db/init:/docker-entrypoint-initdb.d:ro" pgvector/pgvector:pg16   # 처음 뜰 때 schema 를 만든다

python ai/scripts/collect_cases.py --fulltext --type 민사 --type 형사
python ai/scripts/load_cases.py && python ai/scripts/load_statutes.py && python ai/scripts/embed_chunks.py

cd frontend && npm install && npm run build && cd ..
uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
```

모델 가중치는 저장소에 넣지 않았습니다. 공개 모델은 처음 실행할 때 내려받고, fine-tuning 한 NLI 분류기는 설명서의 명령으로 다시 만들 수 있습니다.
`.env` 는 커밋하지 않습니다.

## 기술 스택

| 영역 | 기술 |
|---|---|
| Frontend | React, TypeScript, Vite, SSE |
| Backend | Python 3.11, FastAPI, SSE streaming, MCP (Streamable HTTP) |
| 검색 | BGE-M3 embedding, pgvector, metadata tag re-ranking, bge-reranker-v2-m3 |
| 저장소 | PostgreSQL 16 + pgvector |
| 생성 | Qwen2.5-32B-Instruct-AWQ (vLLM, 4-bit quantization). 외부 API(Gemini) 로도 실행 가능 |
| 인용 검사 | regex + DB 대조, mDeBERTa-v3 NLI 분류기 (PyTorch 로 fine-tuning) |
| 실행 환경 | GPU 서버 한 대 (RTX PRO 6000 96GB), 개발용 DB 는 Docker |

## 팀

| 이름 | GitHub | 역할 | 맡은 일 |
| --- | --- | --- | --- |
| 강제희김 | [@kangjeheekim](https://github.com/kangjeheekim) | Backend · Data | FastAPI 서버 구조와 상담 생성 흐름, SSE streaming endpoint, DB schema 와 상담 기록 저장, 판례 조회·피드백 API, 오류 처리, 판례 데이터 수집·전처리 |
| 하동엽 | [@jd5302](https://github.com/jd5302) | Frontend | 랜딩·단계별 질문·결과 화면 전체 설계와 구현, 출처 칩과 판례 상세 창, 검증 등급 표시, 이어 묻기, 도움말·별점·히스토리, SSE 연동 |
| 최준화 (팀장) | [@aka722](https://github.com/aka722) | AI · RAG | 판례 데이터 수집·전처리, 검색, Citation Gate, NLI 분류기 fine-tuning, tool-calling harness 와 출력 검사, MCP 서버, 평가, 모델 서버 운영 |

지도교수 이준우 · 외부 멘토 김현이

## 문서

| 문서 | 위치 |
|---|---|
| 사용 설명서 (쓰는 법 · 실행하는 법) | [docs/manual.md](docs/manual.md) |
| 시스템 아키텍처 | [docs/architecture.md](docs/architecture.md) |
| API 명세 | [docs/api.md](docs/api.md) |
| DB schema | [docs/db-schema.md](docs/db-schema.md) |
| 평가 자료와 측정 결과 | [docs/evaluation/](docs/evaluation/) |
| 최종 발표 자료 | [docs/presentation/](docs/presentation/) |
| 요구사항 명세 | [docs/srs.md](docs/srs.md) |
| AI 모듈 설정 (환경 변수) | [ai/README.md](ai/README.md) |
| GPU 서버 실행 스크립트 | [deploy/pod/](deploy/pod/) |

## 면책

본 서비스는 법률 자문이나 대리 행위를 제공하지 않습니다. 사용자가 입력한 사실관계에 맞는 공개 판례를 찾아 제시하는 정보 제공 목적의 도구이며, 구체적인 법적 판단은 변호사 상담을 통해야 합니다.
