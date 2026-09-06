# 프론트엔드

담당: 하동엽

## 범위

- 단계별 상황 입력 위저드 (입력 → 구조화 질의 변환)
- 답변 · 판례 원문 병렬 뷰 (인용 ↔ 원문 정렬·하이라이트)
- 실시간 스트리밍 렌더러 (SSE + 마크다운)
- 신뢰도 시각화, 피드백 · 환각 제보 UI
- 면책 고지 상시 노출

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

## UI 결정 대기 항목

- `unverifiable`(저장소에 없지만 실존할 수 있는 판례)을 어떻게 표시할지 — 숨김 / 회색 / "확인 불가" 배지
