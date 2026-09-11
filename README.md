# CiteGuard

> 교통사고 판례 기반 초기 정보 탐색 지원 서비스 — 2026-2 캡스톤디자인 T6 (05분반)

AI가 인용한 판례·법령이 **실제로 존재하는지 검증**해서, 답변과 원문을 나란히 보여주는 웹 서비스.
일반 법률 챗봇과 달리 "이 인용이 진짜인지"를 시스템이 대신 검문(Citation Gate)한다.

---

## 핵심 개념 (팀 공통 이해)

```
① 사고 상황 구조화 입력 (위저드)
      ↓
② 판례·법령 검색 (RAG: 키워드 + 벡터 하이브리드 → 리랭커)
      ↓
③ 검색된 근거 문서만으로 답변 생성 (LLM)
      ↓
④ 답변 속 인용 추출 → 2단계 검증 (Citation Gate)
        1단계 실존 — 공공 법률 DB와 대조
        2단계 정합성 — 판결요지 vs 답변 주장의 함의·모순 판정
      ↓
⑤ 답변 + 판례 원문 병렬 뷰 + 인용별 신뢰 등급 표시
```

- **RAG** = ②+③. LLM에 그냥 물으면 없는 판례를 지어내므로(환각), 먼저 실제 판례를 검색해 그 텍스트만 근거로 답하게 강제한다.
- **Citation Gate** = ④. 이 프로젝트의 핵심 차별점. 실존 검증만으로는 "판례는 진짜인데 결론을 왜곡해 인용한" 경우를 못 잡으므로 정합성 검증을 덧붙인다.
  - 1단계(실존)는 MVP 범위, 2단계(정합성)는 Phase 3에서 추가한다.

---

## 팀 & 역할

| 파트 | 담당 | 범위 | 담당 지표 |
|---|---|---|---|
| **AI / RAG** | 최준화 | 검색·재정렬 전략, 프롬프트 설계, Citation Gate 알고리즘 설계, 골든셋 구축, 평가 지표 정의 및 개선 실험 | 검색 재현율 Recall@10, 답변 충실도, 인용 정합성 검증 정확도 |
| **백엔드** | 강제희김 | 데이터 수집·전처리·청킹·적재 파이프라인, 하이브리드 검색 인프라, Citation Gate 구현, API 서버·SSE, 평가 자동화 하네스 | 인용 실존 검증 정확도, P95 응답 지연 |
| **프론트엔드** | 하동엽 | 단계별 상황 입력 위저드, 답변·판례 병렬 뷰, 실시간 스트리밍 렌더러, 신뢰도·피드백 UI | 위저드 입력 완성률, 사용성 테스트 완료 시간 |

**공동**: 환각 인용 노출률, 골든셋 시나리오 작성, 사용성 테스트, 발표 자료 및 최종 보고서, 주간 회의 보고서

---

## 폴더 구조

```
citeguard/
├─ ai/                  # RAG 파이프라인, 평가 (최준화)
│  ├─ src/              #   검색·리랭커·프롬프트·Citation Gate 로직
│  ├─ eval/             #   골든셋, 평가 스크립트, 지표 리포트
│  └─ scripts/          #   데이터 수집·전처리·임베딩 배치
├─ backend/             # FastAPI 서버 (강제희김)
│  ├─ app/              #   API 엔드포인트, 오케스트레이션, SSE
│  └─ db/init/          #   DB 초기화 SQL
├─ frontend/            # React + TypeScript (하동엽)
├─ docs/                # 제안서·SRS·API 명세·아키텍처·평가 결과
└─ .env.example         # 환경변수 템플릿
```

> `backend`가 `ai`를 import해서 사용한다. MVP 단계에서는 별도 서비스로 분리하지 않는다.

---

## 개발 환경 세팅

### 공통

```bash
git clone https://github.com/2026-2-capstoneT6/citeguard.git
cd citeguard
cp .env.example .env      # 그리고 .env 안의 값 채우기 (키는 팀 채널에서 공유)
```

> **`.env`는 절대 커밋하지 말 것.** `.gitignore`에 등록되어 있다. 새 환경변수를 추가하면 `.env.example`에 키 이름만 추가해서 커밋한다.

### AI / 백엔드 (Python 3.11+)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
pip install -r ai/requirements.txt
```

### 프론트엔드 (Node 20+)

```bash
cd frontend
npm install
npm run dev
```

### DB (PostgreSQL + pgvector)

로컬에 직접 설치하거나, 도커로 띄운다 (compose 파일은 추후 추가 예정):

```bash
docker run -d --name citeguard-db \
  -e POSTGRES_USER=citeguard -e POSTGRES_PASSWORD=devpassword -e POSTGRES_DB=citeguard \
  -p 5432:5432 pgvector/pgvector:pg16
```

띄운 뒤 `backend/db/init/01_pgvector.sql` 실행해서 확장 활성화.

---

## 브랜치 & 커밋 규칙

- `main`은 **직접 push 금지.** 항상 브랜치 → PR → 리뷰 1명 이상 → 머지
- 브랜치 이름: `<타입>/<파트>-<내용>`
  - `feat/ai-hybrid-search`, `feat/fe-wizard`, `fix/be-sse-timeout`, `docs/srs-update`
- 커밋 메시지: `<타입>: <내용>`
  - 타입: `feat` / `fix` / `docs` / `refactor` / `test` / `chore`
  - 예: `feat: RRF 기반 하이브리드 검색 결합 구현`
- 한글 커밋 메시지 OK. 무엇을 왜 바꿨는지 알아볼 수 있게만 쓸 것

---

## 커밋하면 안 되는 것

| 항목 | 이유 | 대신 |
|---|---|---|
| `.env`, API 키 | 유출 | `.env.example`에 키 이름만 |
| 모델 가중치 (`*.safetensors` 등) | GitHub 100MB 제한 | 실행 시 자동 다운로드 |
| 판례 원문 덤프 (`data/raw/`) | 대용량·라이선스 | 수집 스크립트로 재생성 |
| `node_modules/`, `.venv/` | 각자 로컬 생성 | `npm install` / `pip install` |

한 번 커밋해서 push하면 나중에 지워도 히스토리에 남는다. 커밋 전에 `git status`로 확인하는 습관을 들일 것.

---

## 주요 일정

| 기간 | Phase | 내용 |
|---|---|---|
| ~9/10 | — | 제안서 제출 |
| 9/11~9/24 | **Phase 1 · 기반 구축** | 데이터 확보 검증, 레포·환경·스키마 확정, 얇은 E2E |
| 9/25~10/16 | **Phase 2 · MVP 핵심 루프** | 데이터 파이프라인, 하이브리드 검색+리랭커, 답변 생성, Citation Gate v1 실존 검증, 골든셋 25건 |
| 10/24~11/12 | **Phase 3 · 개선** | Citation Gate v2 정합성 검증, SSE 스트리밍, 평가 지표 측정·ablation, 근거 뷰어 고도화 |
| 11/13~11/26 | **Phase 4 · 확장·다양성** | 피드백·환각 제보 UI, 참고 과실비율 연동, PDF 리포트 |
| 11/27~12/11 | **Phase 5 · 마감** | 안정화, ablation 결과 정리, 발표·데모·GitHub 정리 |

### 마일스톤

| 시점 | 주차 | 마일스톤 | 판정 기준 |
|---|---|---|---|
| 9/24 | 3주차 | 얇은 E2E 완성 | 입력 → 검색 → 답변 → 인용 표시가 한 번이라도 관통 |
| **10/16** | **7주차** | **M1 중간 발표** | 핵심 루프 시연, 골든셋 25건, Citation Gate 1단계 동작 |
| 11/12 | 11주차 | 정합성 검증 + 1차 평가 | Citation Gate 2단계 동작, Recall@10·충실도 측정치 확보 |
| **12/11** | **15주차** | **M2 최종 데모** | 목표 지표 달성, 결과 GitHub 공개 |

- 정기 회의: **매주 금요일** — 파트별 진척 통합 점검, 주간 보고서 작성
- 산업체 멘토링: 4·7·10·14주차 (보고서 4회 제출)
- 지도교수 면담: 2·6·9·13주차

---

## 문서

| 문서 | 위치 |
|---|---|
| 제안서 | [docs/proposal.md](docs/proposal.md) |
| 요구사항 명세 (SRS) | [docs/srs.md](docs/srs.md) |
| 시스템 아키텍처 | [docs/architecture.md](docs/architecture.md) |
| API 명세 | [docs/api.md](docs/api.md) |
| DB 스키마 | [docs/db-schema.md](docs/db-schema.md) |
| 평가 결과 | [docs/evaluation/](docs/evaluation/) |

> 작업 중인 문서(회의록·주간보고·초안)는 노션에서 관리하고, **확정본은 `docs/`에 마크다운으로 커밋**한다. 교수님 요구사항상 모든 결과물은 GitHub에 공개되어야 한다.

---

## 기술 스택

| 레이어 | 기술 |
|---|---|
| 프론트엔드 | React, TypeScript, EventSource(SSE), 마크다운 렌더러 |
| 백엔드 | Python 3.11, FastAPI (async), SSE |
| 검색·RAG | BGE-M3 임베딩, bge-reranker-v2-m3, RRF 결합 |
| 저장소 | PostgreSQL + pgvector, pg_trgm |
| 생성 | 호스티드 LLM API |
| 인용 정합성 검증 | 상용 LLM 함의 판정 프롬프트, 미달 시 KLUE-NLI 학습 모델 |
| 평가 | RAGAS + 커스텀 평가 스크립트 |
| 인프라 | Docker Compose, 단일 VM + GPU 로컬 서버 |

임베딩·리랭커·정합성 검증 추론은 GPU가 있는 로컬 서버에서 수행하고, 답변 생성은 상용 API를 호출한다.

---

## 면책

본 서비스는 법률 자문이나 대리 행위를 제공하지 않는다. 사용자가 입력한 사실관계에 부합하는 공공 판례와 행정 규칙을 탐색해 제시하는 **정보 제공 목적의 리서치 보조 도구**이며, 구체적인 법적 판단은 변호사 상담을 통해야 한다. 모든 답변 화면에 이를 고지한다.
