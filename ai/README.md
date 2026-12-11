# AI / RAG 파이프라인

담당: 최준화

## 범위

- 판례 데이터 수집·전처리, chunking, embedding 적재
- 검색: dense retrieval, metadata tag re-ranking, Cross-encoder
- 답변 생성: prompt 설계, 공개 모델 서버 운영, 한자 출력 차단
- Citation Gate: 인용 추출, 1단계 실존 확인, 2단계 NLI 정합성 판정, 등급 요약
- NLI 분류기 fine-tuning
- 이어지는 질문의 tool-calling harness 와 줄 단위 출력 검사
- 평가 자료 구축과 측정

백엔드(`backend/app/main.py`)가 이 폴더의 코드를 import 해서 부른다.

## 처리 흐름

```
입력(선택값 + 글)
  → query.py        질의 구성, tags.py 로 사고 유형 tag 추출
  → retrieval.py    BGE-M3 dense retrieval (pgvector) → 판례 30건 → tag re-ranking
  → rerank.py       Cross-encoder(bge-reranker-v2-m3)로 상위 10건 재정렬 → 5건
  → prompt.py       근거 문서와 규칙으로 prompt 구성
  → llm.py          답변 생성 (streaming)
  → citation.py     답변에서 사건번호·조문 추출 (regex)
  → gate.py         1단계: DB 대조로 실존 확인
  → consistency.py  2단계: 인용 문장이 판결 내용에서 따라 나오는지 NLI 로 판정
```

이어지는 질문은 `agent.py` 가 처리한다. 모델이 판례 검색·조문 조회 도구를 부르고, 답이 나가기 전에 법적 판단 문장마다 근거(사건번호나 조문)가 있는지 검사한다.

## 폴더

```
ai/
├─ src/        파이프라인 코드
│  ├─ pipeline.py      전체 흐름 (첫 답변, 이어지는 질문)
│  ├─ query.py tags.py retrieval.py rerank.py embedding.py chunking.py   검색
│  ├─ prompt.py llm.py                                                    답변 생성
│  ├─ citation.py gate.py consistency.py                                  Citation Gate
│  └─ agent.py                                                            tool-calling harness, 출력 검사
├─ scripts/    데이터 수집·적재, embedding, NLI 학습 데이터 생성과 학습
├─ eval/       평가 자료(data/), 평가 스크립트, 측정 결과(results/), GPU 서버에서 돌린 스크립트(pod/)
├─ data/       수집 범위에서 제외한 판례 목록
└─ tests/      DB·GPU·LLM 없이 도는 기본 시험
```

## 모델

| 용도 | 모델 | 비고 |
|---|---|---|
| Embedding (Bi-encoder) | `BAAI/bge-m3` | 1,024차원 |
| 재정렬 (Cross-encoder) | `BAAI/bge-reranker-v2-m3` | 상위 10건에만 적용 |
| 답변 | `Qwen/Qwen2.5-32B-Instruct-AWQ` | vLLM 으로 직접 실행. `LLM_PROVIDER` 로 외부 API 로 바꿀 수 있다 |
| 정합성 판정 (NLI) | `mDeBERTa-v3-base` (다국어 NLI 학습본)을 판결요지 문장 쌍으로 fine-tuning | 통과 기준은 entailment 확률 0.8 |

공개 모델의 가중치는 처음 실행할 때 내려받는다. fine-tuning 한 모델은 크기 때문에 저장소에 넣지 않았고, 다시 만드는 방법은 [../docs/manual.md](../docs/manual.md) 2부에 있다.

## 측정 결과

교차로 사고 평가 자료 기준이다. 자세한 표와 측정 방법은 [../docs/evaluation/eval-data-v2.md](../docs/evaluation/eval-data-v2.md) 에 있다.

| 지표 | 목표 | 결과 |
|---|---|---|
| 검색 Recall@10 | ≥ 0.80 | 0.98 (50개 중 49개). 정답이 1위인 질문 39개, MRR 0.84 |
| 인용 실존 판별 | ≥ 0.95 | 1.00 (50개 중 50개) |
| 인용 정합성 판별 | ≥ 0.85 | 0.925 (40개 중 37개) |
| 없는 판례 인용 노출 | ≤ 0.05 | 0 (인용 135건 전부 실존). 같은 모델에 검색 없이 물으면 151건 중 133건이 없는 번호였다 |
| 답변 충실도 | ≥ 0.85 | 0.72 (LLM 판정, 표본 확인). 기준 미달 |
| 응답 시간 | 첫 token ≤ 3초, 전체 ≤ 10초 | 첫 token 1.1초, 전체 약 10초 (요청 하나 기준) |

### 평가 자료

| 자료 | 규모 | 내용 |
|---|---|---|
| 질문 세트 (`eval/data/golden_set_v1.jsonl`) | 50개 (민사 26, 형사 24) | 실제 판결문의 사고를 겪은 사람의 말투로 쓴 질문과 정답 판례 |
| 검증 문장 (`eval/data/citation_fixtures.json`) | 70건 | 실존 20, 없는 사건번호 20, 있을 수 없는 번호 10, (맞는 인용, 뜻을 뒤집은 인용) 쌍 20 |
| 유사 사건 판정 (`eval/data/same_issue_judgments.json`) | 446쌍 | 질문과 검색 상위 5건이 같은 쟁점인지 |
| NLI 문장 쌍 (`eval/data/nli_legal_v0.jsonl`) | 730쌍 | 판결요지에 대해 뜻이 맞는 문장, 뒤집은 문장, 판결에 없는 문장. fine-tuning 에는 평가에 쓴 판례와 겹치는 것을 빼고 조건·범위·예외 유형의 쌍을 더해 학습 709쌍, dev 77쌍을 썼다 |

평가 자료는 검수를 마쳤다.

## 주요 스크립트

| 스크립트 | 하는 일 |
|---|---|
| `scripts/collect_cases.py` | 법제처 Open API 로 판례 수집 |
| `scripts/load_cases.py`, `load_statutes.py`, `embed_chunks.py` | 판례·조문 적재, chunk embedding |
| `scripts/make_nli_data.py`, `exp_nli_legal.py` | NLI 학습 문장 쌍 생성, fine-tuning 과 모델 비교 |
| `eval/exp_search.py`, `exp_search_text.py` | 검색 조건별 비교 (질의 구성, tag re-ranking, Cross-encoder) |
| `eval/eval_golden.py` | 검색과 답변 평가 (모델 단독 / 검색 / 검색 + Gate) |
| `eval/eval_fixtures.py` | Citation Gate 1단계 정확도, 2단계 판정 |
| `eval/pod/` | GPU 서버에서 실제로 돌린 측정 스크립트 |

기본 시험: `python -m unittest ai.tests.test_basic`

## 설정

환경 변수는 저장소 루트의 `.env.example` 에 기본값과 함께 적혀 있다. 코드의 기본값은 처음 구현한 방식(하이브리드 검색, 2단계 검증 꺼짐)이고, 최종 구성은 아래 값으로 켠다.

| 환경 변수 | 최종 구성 | 뜻 |
|---|---|---|
| `RETRIEVE_QUERY` | `text` | 사용자가 쓴 글로 검색하고 선택값은 tag 로만 쓴다 |
| `RETRIEVE_MODE` | `vector` | dense retrieval 만 쓴다 |
| `RETRIEVE_TAG_BOOST` | `1` | 사고 유형 tag 가 맞는 판례를 위로 올린다 |
| `RERANK_ENABLED` | `1` | Cross-encoder 재정렬 |
| `CONSISTENCY_ENABLED` | `1` | Citation Gate 2단계 |
| `CONSISTENCY_MODEL` | `ai/models/mdeberta-base-legal-v1` | fine-tuning 한 NLI 분류기 |
| `CONSISTENCY_ENTAIL_MIN` | `0.8` | 일치로 보는 entailment 확률 하한 |
| `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL` | `openai`, vLLM 주소, `qwen` | 직접 띄운 공개 모델 |
| `FOLLOWUP_MODE` | `agent` | 이어지는 질문을 tool-calling harness 로 처리 |

전체 값은 [../deploy/pod/README.md](../deploy/pod/README.md) 에 있다.
