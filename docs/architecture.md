# 시스템 아키텍처

## 구성

시스템은 사용자 요청을 처리하는 **온라인 경로**와 판례·법령 데이터를 미리 구축하는 **오프라인 경로**로 구성된다.

| 컴포넌트 | 역할 | 담당 |
|---|---|---|
| 프론트엔드 | 위저드 입력, 병렬 뷰, 스트리밍 렌더링 | FE |
| 백엔드 API 서버 | 요청 오케스트레이션, SSE | BE |
| AI 파이프라인 | 질의 변환 → 하이브리드 검색 → 리랭커 → 답변 생성 | AI |
| Citation Gate | 인용 추출 → 실존 검증 → 신뢰도 산출 | AI(설계) / BE(구현) |
| 데이터 저장소 | PostgreSQL + pgvector (벡터·원문·법령) | BE |
| 오프라인 적재 배치 | 수집 → 전처리 → 청킹 → 임베딩 → 적재 | BE |
| 외부 | LLM API, 공공 법률 데이터 | — |

## 처리 흐름

```
사용자 입력 → 질의 변환 → 하이브리드 검색(BM25 ∪ 벡터, RRF)
→ 리랭커 top-K 선별 → LLM 답변 생성 → Citation Gate 검증
→ 신뢰도와 함께 응답 → 병렬 뷰 표시
```

## Citation Gate 인터페이스 (초안)

**출력 스키마** — 프론트/백엔드가 가장 먼저 합의해야 할 계약:

```json
{
  "citations": [
    {
      "raw": "대법원 2019다12345 판결",
      "ref_no": "2019다12345",
      "ref_type": "court_case",
      "in_context": true,
      "verification": "verified_exists",
      "source_ref": { "doc_id": "case_00412", "url": "..." }
    }
  ],
  "trust_score": 0.86,
  "trust_band": "high",
  "flags": ["uncited_claim_detected"]
}
```

- `ref_type`: `court_case` | `statute`
- `verification`: `verified_exists` | `not_found` | `unverifiable`
- `trust_band`: `high` | `medium` | `low` | `unverified`

<!-- 구성도 이미지(architecture.png, .drawio)는 확정 후 이 폴더에 추가 -->
