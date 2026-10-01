# 프론트엔드

담당: 하동엽

## 범위

- 단계별 상황 입력 위저드 (입력 → 구조화 질의 변환)
- 답변 · 판례 원문 병렬 뷰 (인용 ↔ 원문 정렬·하이라이트)
- 실시간 스트리밍 렌더러 (SSE + 마크다운)
- 신뢰 등급 시각화, 피드백 · 환각 제보 UI
- 면책 고지 상시 노출

## 담당 지표

| 지표 | 의미 |
|---|---|
| 위저드 입력 완성률 | 위저드를 시작한 사용자 중 끝까지 제출한 비율 |
| 사용성 테스트 완료 시간 | 주어진 시나리오를 입력·확인 완료하기까지 걸린 시간 |

## 초기 세팅

아직 스캐폴딩 전이다. 아래로 생성한다:

```bash
npm create vite@latest . -- --template react-ts
npm install
npm run dev
```

- 개발 서버: http://localhost:5173
- API 주소는 `.env`의 `VITE_API_BASE`로 주입 (기본 http://localhost:8000)

> Vite가 생성하는 `frontend/.gitignore`는 지우지 말 것. 루트 `.gitignore`와 함께 동작한다.

## 참고 문서

- API 스키마: [../docs/api.md](../docs/api.md)
- 신뢰도 밴드 표시 규칙: [../docs/architecture.md](../docs/architecture.md)

## 확정된 UI 규칙

인용 신뢰 등급은 응답에 담겨 오지 않는다. `verification`·`consistency`·`in_context` 세 필드로 **프론트가 계산**한다.

| 등급 | 조건 | 배지 |
|---|---|---|
| 검증 완료 | `verified_exists` + `entailment` | 초록. 클릭 시 원문 병렬 뷰 |
| 부분 검증 | `verified_exists` + (`neutral` \| `not_checked`), 또는 `unverifiable` | **회색 "확인 필요"** + 사유 툴팁. 숨기지 않는다 |
| 인용 오류 의심 | `verified_exists` + `contradiction`, 또는 `in_context: false` | 주황 + 경고 아이콘 |
| 환각 | `not_found` | 빨강 + 경고 |

> **중간 발표까지는 `consistency`가 항상 `not_checked`로 온다.** Citation Gate 2단계는 Phase 3에 붙기 때문이다. 지금부터 `not_checked` 분기를 넣어 두면 나중에 고칠 게 없다.

| 그 외 상황 | 표시 |
|---|---|
| `flags`에 `insufficient_evidence` | "관련 판례를 찾지 못했습니다" 안내 배너. 단, `answer` 본문은 그대로 렌더링 |
| 스트리밍 중 | 인용 배지는 "확인 중" 상태. `citations` 이벤트 수신 후 확정 표시 |

스트리밍은 `POST /api/consultations` (`stream: true`) → `202`로 받은 id로
`GET /api/consultations/{id}/stream`을 `EventSource`로 구독하는 2단계 방식이다.
