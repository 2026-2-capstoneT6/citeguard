# 시스템 아키텍처

2026-12-11 기준 구성입니다. 구성도는 `architecture.png` 에 있습니다.

![시스템 구성](architecture.png)

파란색은 직접 설계·제작한 부분, 회색은 공개 모델과 부품입니다. 전체가 GPU 서버 한 대에서 실행됩니다.

## 구성 요소

| 구성 요소 | 역할 | 위치 |
|---|---|---|
| Frontend | 단계별 질문, 채팅 화면, 출처·검증 결과·판결 원문 표시 | `frontend/` |
| Backend | 상담 생성, SSE streaming, 상담 기록 저장, 판례·조문 조회, 인용 검증 API | `backend/app/main.py` |
| MCP 서버 | 검증·검색 기능을 MCP 도구로 제공 (`/mcp`) | `backend/app/mcp_server.py` |
| 검색 | 질의 구성, dense retrieval, tag re-ranking, Cross-encoder | `ai/src/query.py`, `tags.py`, `retrieval.py` |
| 생성 | prompt 구성, 답변 모델 호출, 한자 줄 차단 | `ai/src/prompt.py`, `llm.py`, `pipeline.py` |
| Tool-calling harness | 이어지는 질문에서 도구 호출과 줄 단위 출력 검사 | `ai/src/agent.py` |
| Citation Gate | 인용 추출, 실존 확인, 내용 정합성(NLI) | `ai/src/citation.py`, `gate.py`, `consistency.py` |
| 저장소 | PostgreSQL 16 + pgvector (판례, chunk, embedding, 법령 조문, 상담 기록) | `backend/db/init/` |
| 데이터 적재 | 법제처 API 수집 → 범위 선별 → chunking → embedding → 적재 | `ai/scripts/` |

## 처리 흐름

### 첫 답변

```
입력 (단계별 질문의 선택값 + 사용자 글, 또는 글만)
  → 질의: 사용자 글 (선택값은 tag 로만 사용)
  → Dense retrieval: BGE-M3 embedding(1,024차원), pgvector cosine similarity → 판례 단위로 묶어 상위 30건
  → Tag re-ranking: 사고 유형 tag 8종(유턴·좌회전·우회전·신호 없음·점멸·보행자·오토바이·자전거)이 많이 맞는 순
  → Cross-encoder: 상위 10건을 bge-reranker-v2-m3 로 다시 비교 → 5건
       (최고 점수가 0.2 미만이면 "유사한 판례를 찾지 못했습니다")
  → 생성: 판례 5건을 근거 문서로 넣은 prompt → Qwen2.5-32B-Instruct-AWQ (vLLM), token 단위 streaming
       (한자가 섞인 줄은 내보내지 않고 번역한 뒤 이어 씀)
  → Citation Gate → 인용별 검증 결과와 상담 단위 신뢰도
```

### 이어지는 질문 (tool-calling harness)

```
질문
  → 법적 판단을 묻는 질문이면 harness 가 먼저 search_cases 를 실행해 결과를 넣어 줌
  → 모델이 필요하면 tool call 을 출력 (search_cases, get_statute) → harness 가 실행해 결과 반환 (최대 3회)
  → 줄 단위 출력 검사: 법적 판단 표현이 있는데 사건번호·조문이 없는 줄을 찾음
       → 그 줄만 판례를 붙여 고쳐 쓰게 함 → 붙인 판례가 그 내용인지 모델에 재확인
       → 안 되면 "확인된 판례만으로는 단정하기 어렵습니다" 로 교체
  → Citation Gate
```

harness 가 실패하면 예전 방식(이전 답변의 판례를 근거로 다시 답변)으로 자동 복귀합니다.

### Citation Gate

```
답변
  → 인용 추출: 사건번호와 법령 조문을 regex 로 뽑아 정규화
  → 1단계 실존 확인: 판례·법령 DB 와 대조 (모델에게 묻지 않음)
  → 2단계 내용 정합성: 인용이 붙은 문장(hypothesis)과 판결요지·판결 이유 chunk(premise)를
       mDeBERTa-v3 NLI 분류기로 비교. entailment 확률이 0.8 이상이면 일치
       (1단계가 verified_exists 인 인용만 대상)
  → 두 결과로 인용별 등급과 상담 단위 신뢰도 산출
```

2단계 분류기는 판결요지에서 만든 문장 쌍 709개로 fine-tuning 한 모델(`ai/models/mdeberta-base-legal-v1`)입니다.
학습 설정과 측정 결과는 [evaluation/eval-data-v2.md](evaluation/eval-data-v2.md) 에 있습니다.

### Streaming 과 검증의 관계

검증은 답변 전체가 있어야 가능하므로 생성 뒤에 오지만, token 출력을 막지 않습니다.

```
retrieval → token (반복, 실시간) → citations (검증 결과) → done
```

화면은 `citations` 를 받기 전까지 인용을 "확인 중" 상태로 둡니다. 상세는 [api.md](api.md).

## Citation Gate 출력 계약

FE·BE·AI 가 공유하는 형식입니다.

```json
{
  "citations": [
    {
      "raw": "대법원 2019. 5. 14. 선고 2019다12345 판결",
      "ref_no": "2019다12345",
      "ref_type": "court_case",
      "in_context": true,
      "verification": "verified_exists",
      "consistency": "entailment",
      "consistency_score": 0.91,
      "claim_text": "직진 차량과 좌회전 차량의 사고에서는 좌회전 차량의 과실이 크게 인정된다.",
      "char_offset": 142,
      "source": { "case_no": "2019다12345", "court": "대법원", "url": "..." }
    }
  ],
  "trust_score": 0.86,
  "trust_band": "high",
  "flags": []
}
```

| 필드 | 값 |
|---|---|
| `ref_type` | `court_case` \| `statute` |
| `verification` | 1단계. `verified_exists` \| `not_found` \| `unverifiable` |
| `consistency` | 2단계. `entailment` \| `neutral` \| `contradiction` \| `not_checked` |
| `consistency_score` | 0.0 ~ 1.0 |
| `claim_text` | 2단계가 판정한 답변 문장 |
| `trust_band` | `high` \| `medium` \| `low` \| `unverified` (상담 단위) |

## 인용 등급 (파생)

등급은 저장하지 않고 `(verification, consistency, in_context)` 로 계산합니다.

| 등급 | 조건 | 화면 표시 |
|---|---|---|
| 검증 완료 | `verified_exists` + `entailment` | 초록 표시, 누르면 판결 원문 |
| 부분 검증 | `verified_exists` + (`neutral` \| `contradiction` \| `not_checked`), 또는 `unverifiable` | 회색 표시, 원문을 직접 확인하도록 안내 |
| 표시하지 않음 | `not_found` | 근거로 표시하지 않고 신뢰도를 낮춤 |

## 공개 인터페이스

| 방식 | 주소 | 내용 |
|---|---|---|
| REST | `POST /api/verify` | 글 속 판례·조문 인용의 실존과 내용 일치 검사 |
| MCP | `/mcp` (Streamable HTTP) | `verify_citations`, `search_cases`, `get_case`, `get_statute` |

## 실행 구성

| 항목 | 시연 구성 |
|---|---|
| 서버 | GPU 서버 한 대 (RTX PRO 6000 96GB) |
| 답변 모델 | Qwen2.5-32B-Instruct-AWQ, vLLM (`127.0.0.1:18001`), tool call 사용 |
| 검색·검사 모델 | BGE-M3, bge-reranker-v2-m3, mDeBERTa-v3 (백엔드 프로세스 안에서 실행) |
| 외부 호출 | 없음 (판례·법령 수집 때만 법제처 API) |

외부 API(Gemini)로 답변 모델을 바꿔 실행할 수도 있습니다. 설정은 `ai/README.md` 의 환경 변수 표와 `deploy/pod/README.md` 에 있습니다.
