# 시스템 아키텍처

제안서 v3 §6 기준. 구성도 이미지는 `architecture.png`.

## 구성

시스템은 사용자 요청을 처리하는 **온라인 경로**, 판례·법령을 미리 구축하는 **오프라인 경로**, 그리고 생성된 답변을 되짚어 검증하는 **근거 검증 경로**로 구성된다.

| 컴포넌트 | 역할 | 담당 |
|---|---|---|
| 프론트엔드 | 위저드 입력, 병렬 뷰, 스트리밍 렌더링 | FE |
| 백엔드 API 서버 | 요청 오케스트레이션, SSE | BE |
| AI 파이프라인 | 질의 변환 → 하이브리드 검색 → 리랭커 → 답변 생성 | AI |
| Citation Gate | 인용 추출 → 실존 검증 → 정합성 검증 → 신뢰 등급 산출 | AI(설계) / BE(구현) |
| 데이터 저장소 | PostgreSQL + pgvector (벡터·판례 원문·법령·과실비율 기준) | BE |
| 오프라인 적재 배치 | 수집 → 전처리·정규화 → 구조 단위 청킹 → 임베딩 → 적재 | BE |
| 외부 | LLM API, 공공 법률 데이터 | — |

## 처리 흐름

백엔드 AI 처리는 두 갈래다.

**검색·생성 갈래 (4단계)**

```
위저드 입력 → 질의 구조화
  → 하이브리드 검색 (pg_trgm 키워드 ∪ pgvector 벡터, RRF 결합)
  → 리랭커 재정렬 → 상위 근거 문서 top-K
  → 근거 문서만 사용해 LLM 답변 생성
```

**검증 갈래 — Citation Gate (3단계)**

```
생성된 답변
  → ① 인용 추출·정규화 (사건번호, 법조문)
  → ② 실존 검증: 데이터 저장소와 대조
  → ③ 정합성 검증: 판결요지 vs 답변 주장의 함의 관계 판정
       (②가 verified_exists인 인용만 대상)
  → 두 판정을 종합해 인용별 신뢰 등급 산출
```

### 스트리밍과 검증의 관계

검증은 답변 전체가 있어야 가능하므로 생성 이후에 오지만, **토큰 출력을 막지 않는다.**

```
retrieval → token (반복, 실시간) → citations (검증 결과 후속 푸시) → done
```

사용자 체감 대기 시간은 첫 토큰까지의 시간으로 결정된다. 프론트엔드는 `citations` 수신 전까지 인용 배지를 "확인 중" 상태로 둔다. 상세는 [api.md](api.md).

## Citation Gate 출력 계약

FE·BE·AI가 공유하는 계약이다. 필드를 바꾸려면 세 파트가 합의하고 [api.md](api.md)를 먼저 고친다.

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
  "flags": ["uncited_claim_detected"]
}
```

| 필드 | 값 |
|---|---|
| `ref_type` | `court_case` \| `statute` |
| `verification` | **1단계.** `verified_exists` \| `not_found` \| `unverifiable` |
| `consistency` | **2단계.** `entailment` \| `neutral` \| `contradiction` \| `not_checked` |
| `consistency_score` | 0.0~1.0. 임계값 튜닝용 |
| `claim_text` | 2단계가 판정한 답변 문장. 오답 분석에 필수 |
| `trust_band` | `high` \| `medium` \| `low` \| `unverified` (상담 단위) |

2단계는 1단계가 `verified_exists`일 때만 수행한다. 그 외에는 `not_checked`로 남는다.

### 2단계 비교 대상 선택

정합성 판정은 판결요지와 주장 문장을 비교한다. 그런데 **실측 결과 판결요지는 전체의 75%에만 존재한다**(형사·하급심 판례에 자주 비어 있다). 없을 때를 위해 아래 순서로 대체한다.

| 순위 | 비교 대상 | 비고 |
|---|---|---|
| 1 | `summary` (판결요지) | 충족률 75% |
| 2 | `holding` (판시사항) | 충족률 90%. 판결요지가 없을 때 |
| 3 | — | 둘 다 없으면 `consistency = not_checked`, 등급은 **부분 검증** |

전문(`full_text`)은 비교 대상으로 쓰지 않는다. 수천 자라 함의 판정의 신호가 묻힌다.

## 인용 신뢰 등급 (파생)

등급은 저장하지 않고 `(verification, consistency, in_context)`로 계산한다. 기준이 바뀌면 과거 기록도 같은 규칙으로 다시 계산되어야 하기 때문이다.

| 등급 | 조건 | 사용자 표시 |
|---|---|---|
| 검증 완료 | `verified_exists` + `entailment` | 초록 배지, 클릭 시 원문 병렬 표시 |
| 부분 검증 | `verified_exists` + (`neutral` \| `not_checked`), 또는 `unverifiable` | 회색 배지 "확인 필요" + 사유 툴팁 |
| 인용 오류 의심 | `verified_exists` + `contradiction`, 또는 `in_context = false` | 주황 배지 + 경고 아이콘 |
| 환각 | `not_found` | 빨강 배지 + 경고 |

## 구현 단계

| 단계 | 범위 | 시점 |
|---|---|---|
| Citation Gate v1 | 1단계 실존 검증까지 | Phase 2 (MVP, ~10/16) |
| Citation Gate v2 | 2단계 정합성 검증 추가 | Phase 3 (~11/12) |

v2의 함의 판정은 상용 LLM 프롬프트로 시작하고, 검증 픽스처에서 사람 라벨과의 일치율을 측정한다. 목표(0.85)에 미달하면 KLUE-NLI로 학습된 한국어 자연어 추론 모델(RoBERTa 계열)로 교체한다.
