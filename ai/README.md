# AI / RAG 파이프라인

담당: 최준화

## 범위

- 판례 데이터 청킹 전략, 임베딩
- 하이브리드 검색 (pg_trgm 키워드 + pgvector 벡터 → RRF 결합) + 리랭커
- 프롬프트 설계 (근거 강제, 구조화 출력)
- Citation Gate **알고리즘 설계** — 1단계 실존, 2단계 정합성 판정 (구현은 backend)
- 골든셋·검증 픽스처 구축, 평가 지표 정의 및 개선 실험 (ablation)

## 폴더

```
ai/
├─ src/       파이프라인 코드 (backend가 import)
├─ eval/      골든셋, 평가 스크립트, 지표 리포트
└─ scripts/   데이터 수집·전처리·임베딩 배치
```

## 세팅

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r ai/requirements.txt
```

GPU 사용 시 `.env`에서 `DEVICE=cuda`.

## 모델

| 용도 | 모델 | 비고 |
|---|---|---|
| 임베딩 | `BAAI/bge-m3` | 한국어 성능 양호, 1024차원 |
| 리랭커 | `BAAI/bge-reranker-v2-m3` | 크로스 인코더, 질의 시 병목 |
| 생성 | 호스티드 LLM API | 로컬 추론 안 함 |
| 정합성 판정 | 자연어 추론 분류기 `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7` → 확신이 낮으면 LLM 재판정(선택) | 제안서는 LLM 판정을 먼저 두었다. 인용마다 API 를 부르는 비용·지연·한도 때문에 순서를 바꿨고, 4차 멘토링(11/25) 의견에 따라 LLM 단독 정확도를 먼저 재서 분류기 필요 여부를 다시 판단한다 |

가중치는 최초 실행 시 자동 다운로드된다 (`.gitignore` 처리됨).

## 평가 지표

제안서 v3 §3.1 기준. **굵은 항목이 AI 파트 담당 지표**다.

| 지표 | 목표 | 측정 방법 | 담당 |
|---|---|---|---|
| **검색 재현율 Recall@10** | ≥ 0.80 | 골든셋 50개 시나리오 각각의 정답 판례 ID가 상위 10건에 포함된 비율 | **AI** |
| **답변 충실도 Faithfulness** | ≥ 0.85 | 답변 각 문장이 근거 문서에서 지지되는지. RAGAS Faithfulness, 판정 모델 고정 | **AI** |
| 인용 실존 검증 정확도 | ≥ 0.95 | 검증 픽스처에서 Gate 1단계의 실존/미실존 판정 정확도 | BE |
| **인용 정합성 검증 정확도** | ≥ 0.85 | 동일 픽스처에서 2단계 함의/중립/모순 판정이 사람 라벨과 일치하는 비율 | **AI** |
| 환각 인용 노출률 | ≤ 0.05 | 최종 답변에 검증 실패 인용이 경고 없이 남은 비율 | 공동 |
| P95 응답 지연 | 첫 토큰 ≤ 3초, 전체 ≤ 10초 | 골든셋 반복 실행 후 지연 분포 95분위수 | BE |

**현재 측정값 (2026-12-09, 자세한 표는 `docs/evaluation/eval-data-v2.md`)**

| 지표 | 현재 | 비고 |
|---|---|---|
| 검색 재현율 (상위 10) | 기본값(하이브리드+리랭커) 50건 중 29건(58%), 벡터+위저드 태그 39건(78%) | 목표 80% 미달. 상위 5에 같은 쟁점 판례는 40건 / 44건 |
| 답변 충실도 | 미측정 | 새 골든셋 기준 측정 전 |
| 인용 실존 검증 정확도 | 픽스처 50건 중 50건 | 달성 |
| 인용 정합성 검증 정확도 | 사람 라벨 기준 미측정 | 분류기만: 맞는 인용 20개 중 17개 확인, 뒤집은 인용 20개 중 3개 통과 |
| 환각 인용 노출률 | 미측정 | |
| 응답 지연 | 첫 글자 2.7초, 전체 6.9초 (1회) | 반복 측정 전. 검색 단계만은 1.50초(기본값) / 0.25초(벡터+태그) |

### 평가 데이터

| 데이터 | 규모 | 라벨 |
|---|---|---|
| 골든셋 (`eval/data/golden_set_v1.jsonl`) | 교차로 사고 시나리오 50건 (민사 26·형사 24) | 정답 판례 ID(같은 사고의 1심·항소심·상고심 포함) |
| 검증 픽스처 (`eval/data/citation_fixtures.json`) | 70건 | 실존 20 / 허위 사건번호 20 / 존재 불가능 10 / 교차로 판례의 (원뜻, 왜곡) 쌍 20 |
| 유사 사건 판정 (`eval/data/same_issue_judgments.json`) | 446쌍 | 골든셋 시나리오 × 검색 상위 5건이 같은 쟁점인지 (2/1/0) |

라벨링은 팀이 1차 작성하고 지도교수 검수를 거친다.
이 두 파일은 `.gitignore` 예외로 등록되어 **커밋된다** (평가 재현성).

### ablation (Phase 3)

검색 구성의 기여를 분리 측정하고 표로 제시한다.

1. 벡터 단독 / 키워드 단독 / 하이브리드(RRF) 비교
2. 리랭커 적용 전후 비교
3. 구조 단위 청킹 vs 고정 길이 청킹 비교

각 조합에서 Recall@10과 답변 충실도를 측정한다.

파이프라인을 바꿀 때마다 골든셋으로 회귀 평가하고 결과를 `docs/evaluation/`에 기록한다.

## 평가·운영 스크립트 (2026-11-25 기준)

| 스크립트 | 하는 일 | LLM 호출 |
|---|---|---|
| `ai/scripts/collect_cases.py --fulltext --type 민사 --type 형사` | 법제처 본문 검색으로 판례 수집 (이어받기, 1초 간격) | 없음 |
| `ai/scripts/load_cases.py` / `embed_chunks.py` | 판례 적재(무관 판례 제외 목록 `ai/data/corpus_v2_excluded.json` 적용) / 임베딩 | 없음 |
| `ai/scripts/load_statutes.py` | 도로교통법·교통사고처리 특례법·자동차손해배상 보장법 등 조문 적재 (`statutes`) | 없음 |
| `ai/eval/data/golden_set_v1_build.py` | 골든셋 50건 (판결문을 읽고 작성) → `golden_set_v1.jsonl`. Gemini 작성 첫 판은 `golden_set_v1_gemini.jsonl` | 0회 |
| `ai/eval/data/fixtures_stage2_build.py` | 픽스처 2단계 왜곡 쌍 20 (왜곡 방식 `type` 표시). 이전 판은 `citation_fixtures_v1gemini.json` | 0회 |
| `ai/eval/make_golden.py` | (이전) Gemini 로 골든셋 생성 | 약 40회 |
| `ai/eval/make_fixtures.py` | 검증 픽스처 1단계 50건 (+ 이전 Gemini 왜곡 쌍) | 20회 |
| `ai/eval/eval_golden.py retrieval` / `answers` | 3단 평가: 검색(정답 순위 + 같은 쟁점, 판정은 파일에서 읽음) / 답변(LLM 단독 vs 검색 vs +Gate, 충실도). `--tag`, `--golden`, `--judge llm` | 0 / 약 90회 |
| `ai/eval/exp_search.py` | 검색 구조 실험: 벡터 / 하이브리드 / 리랭커 / 위저드 태그 조합 비교, 리랭커 순위 변화 → `results/exp_search_v1.json` | 0회 |
| `ai/scripts/exp_nli_legal.py` | 2단계 분류기 실험: 모델 크기 × 법률 문장 학습 여부 비교 (Runpod 에서 실행) → `results/nli_legal_v1.json` | 0회 |
| `ai/eval/eval_fixtures.py` | Gate 1단계 정확도, 2단계 왜곡 탐지(NLI만 / +LLM 재판정), 왜곡 방식별 집계. `--nli-only` 면 0회 | 약 40회 |
| `ai/scripts/make_nli_data.py` / `train_nli.py` | 2단계 분류기를 법률 문장으로 학습시킬 데이터 만들기 / 학습 (GPU 학습은 RunPod) | 약 250회 |

골든셋과 픽스처는 검수를 마쳤다(review: done). 결과 JSON 은 `ai/eval/results/` 에 쌓인다.
기본 회귀 시험은 DB·GPU·LLM 없이 `python -m unittest ai.tests.test_basic` 으로 돈다.

### 환경변수 (모두 선택, `.env`)

| 이름 | 기본 | 뜻 |
|---|---|---|
| `RETRIEVE_CASE_TYPES` | `민사,형사` | 검색할 사건 종류 |
| `LLM_TIMEOUT` / `LLM_RETRIES` | `30` / `1` | LLM 호출 시간 제한(초)과 재시도 횟수 (시간 초과·429·5xx) |
| `RETRIEVE_TAG_BOOST` | `0` | `1` 이면 위저드 태그(좌회전·유턴·신호 없는 교차로·오토바이 등)가 맞는 판례를 상위 30건 안에서 위로 올린다. 골든셋 50건에서 상위 5 정답 25 → 33건. 권장 조합 `RETRIEVE_MODE=vector RERANK_ENABLED=0 RETRIEVE_TAG_BOOST=1` (docs/evaluation/eval-data-v2.md) |
| `RETRIEVE_QUERY` | `wizard` | `text` 면 임베딩·리랭커 질의를 자유 서술만으로 한다(15자 이상일 때). 위저드 선택값은 태그로만 쓰고, 글에서 뽑은 태그도 합친다. 선택값으로 만든 문장을 붙이면 검색이 떨어졌다: 상위 10 이 50건 중 33 → 47, 태그+리랭커까지 49 (docs/presentation-notes.md §12). 12/11 권장 조합 `RETRIEVE_QUERY=text RETRIEVE_MODE=vector RETRIEVE_TAG_BOOST=1 RERANK_ENABLED=1` |
| `LLM_PROVIDER` | `gemini` | `openai` 면 OpenAI 호환 서버(vLLM 로 띄운 오픈 모델)를 쓴다. `LLM_BASE_URL`(기본 `http://127.0.0.1:8001/v1`), `LLM_MODEL` 필요, 키는 없어도 된다. 이 경로에는 한자 줄 차단(번역 후 이어쓰기)과 오픈 모델용 지시가 붙는다 (`ai/src/llm.py`) |
| `FOLLOWUP_MODE` | (없음) | `agent` 면 후속 질문을 도구 호출 하네스로 처리한다(`ai/src/agent.py`: 판례 검색·조문 조회 도구, 줄 단위 인용 강제 검사). `LLM_PROVIDER=openai` 이고 서버가 도구 호출을 지원할 때만. 실패하면 예전 방식으로 답한다 |
| `CITEGUARD_MCP` | (없음) | 백엔드 설정. `1` 이면 검증 도구 4개를 MCP 서버(`/mcp`)로 연다(`backend/app/mcp_server.py`, `pip install "mcp<2"`). `POST /api/verify` 는 항상 열려 있다 |
| `CONSISTENCY_ENABLED` | `0` | `1` 이면 Gate 2단계(정합성)를 돌린다. 켜면 첫 호출에 모델 로딩 약 10초, 인용마다 약 0.8초 |
| `CONSISTENCY_LLM` | `0` | `1` 이면 NLI 가 확신하지 못한 인용만 LLM 이 다시 판정한다 |
| `CONSISTENCY_MODEL` | mDeBERTa base (기성) | 정합성 분류기. 법률 문장으로 학습한 모델은 `ai/models/mdeberta-base-legal-v1` (뒤집은 인용 통과 20개 중 9~10 → 3개, docs/evaluation/eval-data-v2.md). 기본값은 아직 기성 모델 |
| `CONSISTENCY_ENTAIL_MIN` | `0.8` | NLI '뒷받침' 확률이 이보다 낮으면 확인됨으로 보지 않는다 (0.5 → 0.8 근거는 consistency.py 주석) |
| `CONSISTENCY_LLM_MIN` | `0.97` | NLI 가 '뒷받침'이라 해도 확신이 이보다 낮으면 LLM 에게 다시 묻는다 |
| `CONSISTENCY_SHOW_CONTRADICTION` | `0` | NLI 단독의 '모순' 판정을 화면에 낼지. 기성 모델은 판결문의 부정 표현을 모순으로 잘못 봐서 기본은 내리고, LLM 이 판정한 모순만 낸다 |

## 개발 순서 (walking skeleton)

1. 하드코딩된 판례 3건 → LLM 호출 → 답변 출력 (가짜 파이프라인) — **Phase 1, ~9/24**
2. 판례 소량 임베딩 → 벡터 검색으로 교체
3. pg_trgm 키워드 검색 추가 → RRF 결합
4. 리랭커 추가
5. Citation Gate 1단계(실존) 연동 → **Phase 2 종료 = M1 중간 발표, 10/16**
6. 골든셋 25건 + 픽스처 60건 → 지표 측정 시작
7. Citation Gate 2단계(정합성) 추가 → **Phase 3, ~11/12**
8. ablation 3축 실험 → 청킹·프롬프트·파라미터 개선

각 단계에서 **항상 끝에서 끝까지 동작하는 상태**를 유지할 것.
검색부터 붙이려 하지 말고 1번을 먼저 관통시킨 뒤 하나씩 진짜로 바꾼다.
