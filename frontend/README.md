# 프론트엔드

담당: 하동엽

## 범위

- 첫 화면(랜딩), 단계별 질문, 결과 화면의 설계와 구현
- 채팅 화면: 답변 streaming 표시, 이어 묻기, 채팅으로 바로 시작
- 출처 칩과 관련 판례 목록, 판례·조문 원문 창
- 검증 등급 표시, 도움말, 별점·의견, 상담 내역
- 면책 고지 상시 표시, 모바일 화면

## 실행

```bash
cd frontend
npm install
npm run dev        # 개발 서버 http://localhost:5173
npm run build      # frontend/dist 생성. 백엔드가 이 폴더를 같은 주소에서 제공한다
```

개발 서버는 `/api` 요청을 `http://localhost:8000` 의 백엔드로 넘긴다 (`vite.config.ts`).

## 기술

React 19, TypeScript, Vite, react-router, react-markdown. 스타일은 CSS Modules.

## 구조

```
frontend/src/
├─ pages/          LandingPage, WizardPage(단계별 질문), LoadingPage, ResultsPage
├─ components/
│  ├─ landing/     첫 화면
│  ├─ wizard/      단계별 질문
│  ├─ results/     채팅(ChatPanel), 판례 목록(CaseList), 원문 창(CaseDetail), 검증 표시(VerifyBadge), 별점(RatingBar)
│  ├─ diagram/     사고 상황 그림
│  └─ coachmark/   처음 쓰는 사람을 위한 안내
├─ lib/            API 호출(api.ts), 등급 계산(citationGrade.ts), 상담 내역 보관(sessionStore.ts)
└─ types/          API 응답 형식
```

## 화면 규칙

**검증 등급은 응답에 담겨 오지 않는다.** 인용마다 오는 `verification`(실존), `consistency`(내용 일치), `in_context`(근거 문서에 있던 인용인가) 세 값으로 화면이 계산한다 (`lib/citationGrade.ts`).

| 화면 표시 | 조건 |
|---|---|
| 검증 완료 (초록) | 실존 확인 + 내용 일치 |
| 부분 검증 (회색) | 실존은 확인했으나 내용 일치를 확인하지 못함, 또는 DB 범위 밖이라 실존을 확인할 수 없음 |
| 표시하지 않음 | DB 에 없는 번호(`not_found`)는 근거로 보여 주지 않는다 |

- 조문 인용은 실존만 확인하고, 누르면 조문 원문을 보여 준다.
- 합쳐진 사건번호(예: 98다14252, 14269)는 칩 하나로 묶어 보여 준다.
- streaming 중에는 출처 칩이 "확인 중"이고, 검증 결과 이벤트를 받은 뒤 확정한다.
- 관련 판례를 찾지 못한 경우(`flags` 의 `insufficient_evidence`) 안내 문구를 보여 준다.

streaming 은 `POST /api/consultations`(`stream: true`)로 받은 id 로 `GET /api/consultations/{id}/stream` 을 `EventSource` 로 구독하는 2단계 방식이다. API 형식은 [../docs/api.md](../docs/api.md) 에 있다.
