# API 명세

> 상태: 미착수 — **1~2주차 최우선 확정 항목**
> 이 스키마가 확정돼야 FE/BE/AI가 병렬 개발 가능
> FastAPI 실행 시 `/docs`에서 Swagger UI 자동 생성됨

## 엔드포인트 (예정)

| 메서드 | 경로 | 설명 | FR |
|---|---|---|---|
| POST | `/consultations` | 상담 요청 → 답변 + 인용 + 신뢰도 | FR-01~11 |
| GET | `/consultations/{id}/stream` | SSE 토큰 스트리밍 | FR-15 |
| GET | `/cases/{case_no}` | 판례 원문 조회 | FR-12 |
| POST | `/feedback` | 답변 피드백 / 환각 제보 | FR-14 |
| GET | `/health` | 상태 확인 | — |

## POST /consultations

### Request (초안)

```json
{
  "signal": "green",
  "road_type": "intersection",
  "accident_type": "rear_end",
  "weather": "clear",
  "my_direction": "straight",
  "other_direction": "left_turn",
  "description": "자유 서술"
}
```

### Response (초안)

```json
{
  "consultation_id": "...",
  "answer": "…상담 답변 본문…",
  "citations": [ /* docs/architecture.md 참조 */ ],
  "trust_score": 0.86,
  "trust_band": "high",
  "disclaimer": "본 답변은 법률 자문이 아니며 참고용입니다."
}
```

<!-- 필드 확정 시 이 문서 업데이트 -->
