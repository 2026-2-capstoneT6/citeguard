# API 명세

Base URL: `http://localhost:8000` (개발) · 모든 경로 접두사 `/api`
FastAPI 실행 시 `/docs`에서 Swagger UI 자동 생성.

> **이 문서가 FE/BE/AI의 계약이다.** 필드를 바꾸려면 세 파트가 합의하고 이 문서를 먼저 고친다.

## 엔드포인트 요약

| 메서드 | 경로 | 설명 | FR | 우선순위 |
|---|---|---|---|---|
| POST | `/api/consultations` | 상담 요청 → 답변 + 인용 + 신뢰도 | FR-01~11 | MUST |
| GET | `/api/consultations/{id}` | 상담 결과 재조회 | FR-11 | MUST |
| GET | `/api/consultations/{id}/stream` | SSE 토큰 스트리밍 | FR-15 | SHOULD |
| GET | `/api/cases/{case_no}` | 판례 원문 조회 (병렬 뷰) | FR-12 | MUST |
| GET | `/api/statutes/{ref_key}` | 법령 조문 조회 | FR-12 | MUST |
| POST | `/api/consultations/{id}/feedback` | 피드백 · 환각 제보 | FR-14 | SHOULD |
| POST | `/api/consultations/{id}/messages` | 후속 질문 (이전 답변의 인용 판례를 근거에 포함) | FR-01 | SHOULD |
| GET | `/health` | 상태 확인 | — | MUST |

MVP는 **무인증**이다. 상담 결과는 `consultation_id`(UUID)를 아는 사람만 접근할 수 있다.

---

## 공통

### 에러 형식

```json
{
  "error": {
    "code": "LLM_UNAVAILABLE",
    "message": "답변 생성에 실패했습니다. 잠시 후 다시 시도해 주세요.",
    "detail": null
  }
}
```

| HTTP | code | 상황 |
|---|---|---|
| 400 | `VALIDATION_ERROR` | 필수 필드 누락 (FR-02). `detail`에 누락 필드명 배열 |
| 404 | `NOT_FOUND` | 판례·법령·상담 없음 |
| 429 | `RATE_LIMITED` | IP 당 10분에 30회(`RATE_LIMIT_PER_10MIN`)를 넘음. LLM 비용 보호용 |
| 502 | `LLM_UNAVAILABLE` | LLM API 실패 |
| 500 | `INTERNAL_ERROR` | 기타 |

> **근거 부족은 에러가 아니다.** 관련 판례를 찾지 못한 경우에도 `200`으로 응답하고 `flags`에 `insufficient_evidence`를 담는다. 에러 코드는 실제 장애일 때만 쓴다. → [확정 사항](#확정-사항) D-1

### 열거형 (위저드 선택지)

```
signal          none | green | yellow | red | unknown
road_type       intersection_signal | intersection_no_signal | straight_road |
                crosswalk | alley | parking_lot | highway | intersection_unprotected
accident_type   rear_end | side_impact | head_on | lane_change | right_turn |
                left_turn | u_turn | reversing | pedestrian | door_open
weather         clear | rain | snow | fog | night
movement        straight | left_turn | right_turn | u_turn | stopped |
                reversing | lane_change | parked
vehicle_type    car | truck | motorcycle | bicycle | pedestrian
```

> **위 값들은 권장 목록이지 강제 열거형이 아니다 (D-7).** 선택지에 없는 상황일 때 사용자가 직접 입력할 수 있어야 해서, 위 필드들은 백엔드에서 `string`으로 받는다. AI 파트는 검색 질의 생성 시 목록에 없는 값이 올 수 있다는 걸 감안할 것.

---

## POST /api/consultations

교통사고 상황을 받아 상담 답변을 생성하고 인용을 검증해 반환한다.

### Request

```json
{
  "signal": "green",
  "road_type": "intersection_signal",
  "accident_type": "left_turn",
  "weather": "clear",
  "my_vehicle": "car",
  "my_movement": "straight",
  "other_vehicle": "car",
  "other_movement": "left_turn",
  "is_night": false,
  "road_width": null,
  "first_entry": null,
  "centerline": null,
  "injury_party": "none",
  "has_injury": false,
  "my_violations": [],
  "other_violations": [],
  "has_dashcam": true,
  "description": "직진 신호에 교차로를 지나는데 맞은편에서 좌회전하던 차와 부딪혔습니다.",
  "stream": false
}
```

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `signal` | enum | ✅ | 신호 상태 |
| `road_type` | enum | ✅ | 도로 형태 |
| `accident_type` | enum | ✅ | 사고 유형 |
| `weather` | enum | | 기본값 `clear` |
| `my_vehicle` / `other_vehicle` | enum | ✅ | 차종 |
| `my_movement` / `other_movement` | enum | ✅ | 진행 방향 |
| `is_night` | bool | | 야간(어두운 시간) 여부. 기본값 `false` |
| `road_width` | string \| null | | 번외 질문. 신호 없는 교차로에서만: 어느 쪽 도로가 더 넓었는지 |
| `first_entry` | string \| null | | 번외 질문. 신호 없는 교차로에서만: 누가 먼저 진입했는지 |
| `centerline` | string \| null | | 번외 질문. 직선 도로에서만: 중앙선 유무 |
| `injury_party` | string \| null | | 누가 다쳤는지(`none`/`me`/`other`/`both`). 교특법 쟁점이 상대방 피해 기준이라 당사자를 따로 물음 |
| `has_injury` | bool | | `injury_party`로부터 계산되는 값(없음이면 `false`). 기존 계약과의 호환용 |
| `my_violations` / `other_violations` | string[] | | 나/상대의 위반·특이 사항 복수 선택(음주·과속·신호위반 등). 기본값 `[]` |
| `has_dashcam` | bool | | 블랙박스 유무. 위저드에서는 더 이상 묻지 않으나 계약은 유지 |
| `description` | string | | 자유 서술 (0~1000자) |
| `stream` | bool | | `true`면 `202`로 id만 반환 (아래 참조). 기본값 `false` |

필수 필드 누락 시 `400 VALIDATION_ERROR`.

### Response `200` (`stream: false`)

```json
{
  "consultation_id": "0f9c2b7e-3a41-4c8d-9e21-77b0d5a1c3f4",
  "answer": "직진 차량과 좌회전 차량의 사고에서는 일반적으로 좌회전 차량의 과실이 크게 인정됩니다...",
  "citations": [
    {
      "raw": "대법원 2019. 5. 14. 선고 2019다12345 판결",
      "ref_type": "court_case",
      "ref_no": "2019다12345",
      "in_context": true,
      "verification": "verified_exists",
      "consistency": "entailment",
      "consistency_score": 0.91,
      "claim_text": "직진 차량과 좌회전 차량의 사고에서는 좌회전 차량의 과실이 크게 인정됩니다.",
      "char_offset": 142,
      "source": {
        "case_no": "2019다12345",
        "court": "대법원",
        "decided_at": "2019-05-14",
        "url": "https://..."
      }
    },
    {
      "raw": "도로교통법 제25조 제1항",
      "ref_type": "statute",
      "ref_no": "도로교통법제25조제1항",
      "in_context": true,
      "verification": "verified_exists",
      "consistency": "entailment",
      "consistency_score": 0.88,
      "claim_text": "교차로에서 좌회전하려는 차의 운전자는 직진 차량의 진행을 방해해서는 안 됩니다.",
      "char_offset": 310,
      "source": { "law_name": "도로교통법", "article_no": "제25조", "url": "https://..." }
    }
  ],
  "trust_score": 0.86,
  "trust_band": "high",
  "flags": [],
  "retrieved_count": 5,
  "disclaimer": "본 답변은 법률 자문이 아니며 참고용입니다.",
  "created_at": "2026-09-06T16:40:12Z"
}
```

### Response `202` (`stream: true`)

```json
{ "consultation_id": "0f9c2b7e-3a41-4c8d-9e21-77b0d5a1c3f4" }
```

프론트는 이 id로 `GET /api/consultations/{id}/stream`을 `EventSource`로 구독한다.

---

### 근거 부족일 때 (D-1)

검색 결과가 임계값 미만이어도 **`200`으로 응답**한다.

```json
{
  "consultation_id": "...",
  "answer": "입력하신 상황과 충분히 유사한 판례를 찾지 못했습니다. 다만 교통사고 발생 시 일반적으로 다음 절차를 따르시는 것이 좋습니다...",
  "citations": [],
  "trust_score": 0.0,
  "trust_band": "unverified",
  "flags": ["insufficient_evidence"],
  "retrieved_count": 0,
  "disclaimer": "본 답변은 법률 자문이 아니며 참고용입니다."
}
```

프론트는 `flags`에 `insufficient_evidence`가 있으면 "관련 판례를 찾지 못했습니다" 안내 배너를 띄우되, `answer` 본문은 그대로 렌더링한다.

---

## 필드 정의

### `citations[]` — Citation Gate 출력

프론트는 이 배열로 인용 배지를 렌더링한다.

| 필드 | 값 | 의미 |
|---|---|---|
| `raw` | string | 답변 본문에 나타난 문자열 그대로 |
| `ref_type` | `court_case` \| `statute` | |
| `ref_no` | string | 정규화된 식별자. `/api/cases/{ref_no}` 호출에 사용 |
| `in_context` | bool | 검색된 근거 문서에 실제로 있던 인용인가 |
| `verification` | (아래 표) | **1단계** 실존 검증 결과 |
| `consistency` | (아래 표) | **2단계** 정합성 검증 결과 |
| `consistency_score` | float \| null | 정합성 판정 확신도 0.0~1.0 |
| `claim_text` | string \| null | 2단계가 판정한 답변 문장. 오답 분석용 |
| `char_offset` | int | `answer` 내 시작 위치 (하이라이트용) |
| `source` | object \| null | `verified_exists`인 경우에만 채워짐 |

### `verification` — 1단계 실존 검증

| 값 | 의미 |
|---|---|
| `verified_exists` | 공공 법률 DB에서 확인됨 |
| `not_found` | **존재할 수 없는 인용** → 환각. 판례는 형식상 불가능한 번호(미래 연도, 일련번호 0 등)일 때, 법령은 조문 전체를 적재한 법령(도로교통법·교통사고처리 특례법·자동차손해배상 보장법)에 없는 조 번호일 때만 쓴다 |
| `unverifiable` | 수집 범위 밖이라 판정 불가. **DB에 없다고 환각이라 단정하지 않는다** (D-G: 법제처 DB가 1차 지원 범위, 범위 밖은 "현재 지원 범위 밖") |

### `consistency` — 2단계 정합성 검증

답변의 주장 문장(`claim_text`)과 실제 판결요지의 함의 관계.
**`verification`이 `verified_exists`일 때만 수행**하며, 그 외에는 `not_checked`.

| 값 | 의미 |
|---|---|
| `entailment` | 판결요지가 답변의 주장을 뒷받침함 |
| `neutral` | 관련은 있으나 주장을 직접 지지하지 않음 |
| `contradiction` | 판결요지가 답변의 주장과 모순됨 → **판시 왜곡** |
| `not_checked` | 2단계 미수행. 실존 미확인, Gate v1 단계, 또는 **비교할 판결요지·판시사항이 없는 판례** |

> 2단계는 `CONSISTENCY_ENABLED=1` 일 때 돈다. 꺼져 있으면 `consistency` 는 항상 `not_checked` 다.
> 판정은 NLI 분류기가 하고, entailment 확률이 0.8 이상일 때만 `entailment` 로 본다. 조문 인용은 실존만 확인한다.

### 인용 신뢰 등급 — UI 표시 규칙 (D-3, D-5)

등급은 응답에 담지 않는다. 프론트엔드가 아래 규칙으로 계산해 배지를 렌더링한다.

| 등급 | 조건 | 배지 |
|---|---|---|
| 검증 완료 | `verified_exists` + `entailment` | 초록. 클릭 시 원문 병렬 뷰 |
| 부분 검증 | `verified_exists` + (`neutral` \| `not_checked`), 또는 `unverifiable` | **회색 "확인 필요"** + 사유 툴팁 |
| 인용 오류 의심 | `verified_exists` + `contradiction`, 또는 `in_context: false` | 주황 + 경고 아이콘 |
| 환각 | `not_found` | 빨강 + 경고 |

> `unverifiable`은 숨기지 않는다. 답변 본문에 언급된 인용이 목록에 없으면 사용자가 혼란스럽고, 실존할 수도 있는 판례를 경고색으로 표시하면 부당하게 의심하게 만든다. 우리가 아는 것은 "확인하지 못했다"뿐이므로 중립적으로 표시한다. → D-3

### `trust_band` — 상담 단위 신뢰도

| 값 | 조건 | UI |
|---|---|---|
| `high` | 모든 인용이 검증 완료 등급 | 초록 |
| `medium` | 환각·인용 오류 의심 없고, 부분 검증이 일부 존재 | 회색 |
| `low` | 인용 오류 의심 1건 이상 (환각은 없음) | 주황 + 경고 |
| `unverified` | 환각 1건 이상, 인용 0건, 또는 검증 단계 실패 | 빨강 + "확인 불가" |

### `flags[]`

| 값 | 의미 |
|---|---|
| `insufficient_evidence` | 근거 문서가 임계값 미만 (D-1) |
| `uncited_claim_detected` | 인용 없이 단정적 서술이 있음 |
| `gate_partial_failure` | 검증 일부 실패 (답변 자체는 유효) |
| `consistency_failed` | 2단계 정합성 판정 실패 (1단계 결과와 답변은 유효, 인용의 consistency 는 `not_checked`) |

---

## GET /api/consultations/{id}/stream

SSE. `POST /api/consultations`를 `stream: true`로 호출해 받은 id로 구독한다.

```
Content-Type: text/event-stream
```

```js
const es = new EventSource(`/api/consultations/${id}/stream`);
es.addEventListener("token", e => append(JSON.parse(e.data).text));
es.addEventListener("citations", e => renderCitations(JSON.parse(e.data)));
es.addEventListener("done", () => es.close());
```

| event | data | 시점 |
|---|---|---|
| `retrieval` | `{"retrieved_count": 5}` | 검색 완료 |
| `token` | `{"text": "직진 "}` | 생성 중 (반복) |
| `citations` | `{"citations": [...], "trust_score": 0.86, "trust_band": "high", "flags": []}` | Gate 완료 |
| `done` | `{"consultation_id": "..."}` | 종료 |
| `error` | `{"code": "LLM_UNAVAILABLE", "message": "..."}` | 실패 |

```
event: token
data: {"text": "직진 "}

event: citations
data: {"citations": [...], "trust_score": 0.86, "trust_band": "high", "flags": []}

event: done
data: {"consultation_id": "0f9c2b7e-..."}
```

> **왜 2단계인가 (D-2)**: 브라우저 `EventSource` API는 GET만 지원한다. POST로 스트림을 직접 열려면 `fetch` + `ReadableStream`으로 SSE를 손수 파싱하고 재연결도 직접 구현해야 한다. 2단계로 나누면 `EventSource`를 그대로 쓸 수 있고, `consultation_id`가 먼저 생성되므로 DB 기록·재조회·스트림 끊김 후 재구독이 모두 자연스럽다.

> 인용 검증은 **답변 전체가 생성된 뒤에만** 가능하므로 `citations`는 항상 `token` 스트림이 끝난 후에 온다. 프론트는 그 전까지 인용 배지를 "확인 중" 상태로 표시한다.
> 단, 검증이 토큰 출력을 막지는 않는다. 사용자 체감 대기 시간은 첫 토큰까지의 시간으로 결정된다.

---

## GET /api/consultations/{id}

이미 생성된 상담 결과를 다시 조회한다. 응답 형식은 `POST /api/consultations`의 `200`과 동일하고, 입력한 위저드 값을 `input`으로 함께 돌려준다.
인용은 `consultation_citations`에 저장해 둔 검증 결과(실존·정합성·판정한 문장)를 그대로 돌려준다. 없는 id·형식이 틀린 id는 `404 NOT_FOUND`.

---

## GET /api/cases/{case_no}

판례 원문 조회. 병렬 뷰에서 인용 클릭 시 호출.
`case_no`는 URL 인코딩된 사건번호 (`2019%EB%8B%A412345`).

### Response `200`

```json
{
  "case_no": "2019다12345",
  "court": "대법원",
  "decided_at": "2019-05-14",
  "case_type": "민사",
  "instance": "3심",
  "title": "손해배상(자)",
  "holding": "판시사항 본문...",
  "summary": "판결요지 본문...",
  "referenced": "도로교통법 제25조",
  "full_text": "전문... (없으면 null)",
  "source_url": "https://..."
}
```

없으면 `404 NOT_FOUND`.

---

## GET /api/statutes/{ref_key}

```json
{
  "ref_key": "도로교통법제25조제1항",
  "law_name": "도로교통법",
  "article_no": "제25조",
  "paragraph_no": "제1항",
  "content": "모든 차의 운전자는 교차로에서 좌회전하려는 경우에는...",
  "effective_date": "2024-01-01",
  "source_url": "https://..."
}
```

---

## POST /api/consultations/{id}/feedback

```json
{
  "rating": 2,
  "reason": "인용된 판례가 상황과 맞지 않음",
  "is_hallucination": true
}
```

`rating`: `1`(많이 아쉬워요) ~ `5`(아주 도움이 됐어요) 별점(D-8). 응답 `204 No Content`.

---

## POST /api/consultations/{id}/messages

후속 질문. 원래 상담의 사고 정보와 답변을 바탕으로 질문 내용과 합쳐 다시 검색·생성하고, 이전 답변이 인용한 판례도 근거에 포함한다.
첫 답변과 같은 Citation Gate로 인용을 검증한다. 스트리밍은 지원하지 않는다.

```json
{ "message": "신호가 노란불이었다면요?", "history": [{"role": "user", "text": "..."}, {"role": "ai", "text": "..."}] }
```

`message`는 500자까지, `history`는 이번 질문 이전의 후속 대화로 마지막 6턴만 쓴다(프론트가 보관). 응답은 `POST /api/consultations`의 `200`에서
`consultation_id`를 뺀 모양이다. 후속 대화는 서버에 저장하지 않는다(화면이 보관한다). 상담이 없으면 `404`, 질문이 비면 `400 VALIDATION_ERROR`.

---

## GET /health

```json
{ "status": "ok", "db": "ok", "embedding_model": "loaded" }
```

---

## 확정 사항

| ID | 결정 | 근거 |
|---|---|---|
| D-1 | 근거 부족 시 **`200` + `flags:["insufficient_evidence"]`** | FR-07의 취지는 "단정하지 않고 사실을 알린다". 에러로 던지면 프론트가 빈 화면을 띄워 고장처럼 보인다. 에러 코드는 실제 장애 전용 |
| D-2 | 스트리밍은 **`POST 202` → `GET stream` 2단계** | `EventSource`가 GET만 지원. id 선생성으로 DB 기록·재구독이 자연스러움 |
| D-3 | `unverifiable`은 **회색 배지 "확인 필요"** (부분 검증 등급) | 숨기면 근거를 못 보고, 경고색이면 실존 판례를 부당하게 의심하게 됨 |
| D-4 | MVP는 **무인증**, `consultation_id`(UUID)로만 접근 | 학기 데모 범위. 인증은 확장 항목 |
| D-5 | Citation Gate는 **2단계**. `verification`(실존) + `consistency`(정합성) 두 필드로 분리 | 실존만으로는 판시 왜곡 인용을 못 잡는다. 등급은 두 필드의 조합으로 파생시켜, 기준이 바뀌어도 과거 기록을 같은 규칙으로 재계산할 수 있게 한다 |
| D-6 | `consistency`는 2단계가 꺼져 있으면 항상 `not_checked` | 2단계는 환경 변수로 켠다. 화면은 `not_checked` 를 "부분 검증"으로 표시한다 |
| D-7 | 위저드 선택지 필드(`signal`~`other_movement`)는 **엄격한 열거형 대신 `string`** | FE 실제 연동 중 "선택지에 없는 상황" 자유 입력 요구 확인(2026-10-02). 엄격한 검증보다 입력 유연성이 우선. AI 파트의 질의 생성 로직은 목록 외 값 처리를 고려해야 함 |
| D-8 | 피드백 `rating`을 추천/비추천(`1`/`-1`)에서 **`1`~`5` 별점**으로 변경 | FE가 결과 화면 개편(3차 멘토링, 2026-11-05)에서 별점 UI(`RatingBar`)로 교체. 2단계 평가(추천/비추천)보다 세분화된 신호가 모델 개선에 더 유용함. DB `feedback.rating`의 `CHECK` 제약도 함께 변경(`BETWEEN 1 AND 5`) |


---

## 추가 (2026-12-11, AI 파트가 넣음 — 백엔드 담당 확인 필요)

### POST /api/verify
붙여 넣은 글의 판례·조문 인용을 Citation Gate 로 검증한다. 요청 `{"text": "..."}` (6,000자까지 사용). 응답: `인용_수`, `실존_확인`, `찾지_못함`, `신뢰도`, `인용[]`(인용, 종류, 실존, 내용_일치, 검사한_문장, 출처), `안내`. 요청 한도는 상담과 같은 IP 제한을 쓴다.

### MCP 서버 `/mcp` (`CITEGUARD_MCP=1` 일 때만)
Streamable HTTP, 인증 없음. 도구: `verify_citations(text)`, `search_cases(query)`, `get_case(case_no)`, `get_statute(law_name, article)`. 구현 `backend/app/mcp_server.py`.

### 후속 질문 `POST /api/consultations/{id}/messages`
요청·응답 형식은 그대로다. `FOLLOWUP_MODE=agent` 이면 판례 인용 없이 답하는 경우가 있어 `citations` 가 빈 배열, `trust_band` 가 `unverified` 로 올 수 있다(오류가 아니다).
