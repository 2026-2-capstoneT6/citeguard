# DB 스키마

PostgreSQL 16 + pgvector. 실행 가능한 DDL은 [`backend/db/init/02_schema.sql`](../backend/db/init/02_schema.sql).

## 설계 원칙

1. **단일 DB.** 벡터 검색·키워드 검색·원문 조회를 Postgres 하나에서 처리한다. 별도 벡터 DB나 Elasticsearch를 두지 않아 운영 복잡도를 낮춘다.
2. **청크와 원문 분리.** 검색은 `case_chunks`(구조 단위 조각)에서, 사용자에게 보여줄 원문은 `cases`에서 가져온다.
3. **상담 기록을 남긴다.** `consultations` + `consultation_citations`는 평가·재현·피드백의 기준이 된다. 어떤 근거 문서로 어떤 답을 냈는지 추적 가능해야 한다.

## 테이블 관계

```
cases ──< case_chunks
  │            (검색 대상, embedding + tsv)
  │
  └──────────< consultation_citations >────── consultations ──< feedback
                      │                            
statutes ─────────────┘
```

---

## `cases` — 판례 원문

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `id` | bigserial PK | |
| `case_no` | text UNIQUE | 사건번호 `2019다12345` |
| `case_no_norm` | text (생성 컬럼) | 숫자·한글만 남긴 정규화형. **Citation Gate 대조 키** |
| `court` | text | 대법원 / 서울중앙지방법원 … |
| `decided_at` | date | 선고일 |
| `case_type` | text | 민사 / 형사 |
| `instance` | text | 1심 / 2심 / 3심 |
| `title` | text | 사건명 |
| `holding` | text | 판시사항 |
| `summary` | text | 판결요지 |
| `referenced` | text | 참조조문 (법령) |
| `referenced_cases` | text | 참조판례. 실제 인용 문자열 — 정규식 검증·픽스처용 |
| `full_text` | text | 전문 (`판례내용`). 확보 확인됨 (D-B) |
| `source_url` | text | 출처 |
| `is_traffic` | bool | 교통사고 관련 필터 |

`case_no_norm`이 핵심이다. 답변에 `대법원 2019. 5. 14. 선고 2019다12345 판결`처럼 적혀도, 공백·마침표를 제거한 `2019다12345`로 대조할 수 있다.

## `case_chunks` — 검색 단위

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `id` | bigserial PK | |
| `case_id` | bigint FK | → cases |
| `section` | enum | `holding` / `summary` / `referenced` / `reasoning` |
| `seq` | int | 같은 섹션 내 순번 |
| `content` | text | 청크 본문 |
| `embedding` | vector(1024) | BGE-M3 출력 |
| `tsv` | tsvector (생성) | 키워드 검색용 |

> **청킹 규칙**: 판례를 글자 수로 자르지 말고 판시사항 / 판결요지 / 참조조문 / 이유 문단 단위로 나눈다. 검색 정확도에 직접 영향을 주며, 청킹 전략 비교는 평가 실험 항목이다.

## `statutes` — 법령 조문

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `law_name` | text | 도로교통법 |
| `article_no` / `paragraph_no` / `item_no` | text | 제5조 / 제1항 / 제1호 |
| `ref_key` | text UNIQUE | `도로교통법제5조제1항` — **Citation Gate 대조 키** |
| `content` | text | 조문 본문 |
| `embedding`, `tsv` | | 판례와 동일 |

## `consultations` — 상담 기록

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `id` | uuid PK | |
| `input` | jsonb | 위저드 입력 원본 |
| `query_text` | text | 검색에 사용한 변환 질의 |
| `answer` | text | 생성된 답변 (마크다운) |
| `trust_score` | real | 0.0 ~ 1.0 |
| `trust_band` | text | high / medium / low / unverified |
| `flags` | text[] | `uncited_claim_detected` 등 |
| `retrieved` | jsonb | 선택된 근거 chunk id + 점수 — **재현성용** |
| `model`, `latency_ms` | | 성능 측정용 |

## `consultation_citations` — Citation Gate 출력

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `raw` | text | 답변에 나타난 원문 그대로 |
| `ref_type` | text | `court_case` / `statute` |
| `ref_no` | text | 추출·정규화된 식별자 |
| `in_context` | bool | 근거 문서에 실제로 있던 인용인가 |
| `verification` | text | **1단계 실존 검증**. `verified_exists` / `not_found` / `unverifiable` |
| `consistency` | text | **2단계 정합성 검증**. `entailment` / `neutral` / `contradiction` / `not_checked` |
| `consistency_score` | real | 정합성 판정 확신도 0.0~1.0 |
| `claim_text` | text | 판정 대상이 된 답변 문장 — 평가·오답 분석용 |
| `case_id` / `statute_id` | bigint FK | 매칭된 레코드 |
| `char_offset` | int | 답변 내 위치 — 프론트 하이라이트용 |

2단계는 1단계가 `verified_exists`일 때만 수행한다. 그 외에는 `not_checked`로 남는다.

### 인용 신뢰 등급 (파생)

등급은 컬럼으로 저장하지 않고 세 필드로 계산한다. 규칙이 바뀌면 과거 기록도 같은 규칙으로 다시 계산되어야 하기 때문이다.

| 등급 | 조건 |
|---|---|
| 검증 완료 | `verified_exists` + `entailment` |
| 부분 검증 | `verified_exists` + (`neutral` \| `not_checked`), 또는 `unverifiable` |
| 인용 오류 의심 | `verified_exists` + `contradiction`, 또는 `in_context = false` |
| 환각 | `not_found` |

## `feedback`

| 컬럼 | 타입 |
|---|---|
| `rating` | smallint (`-1` / `1`) |
| `reason` | text |
| `is_hallucination` | bool |

---

## 핵심 쿼리

### 1. 하이브리드 검색 (RRF 결합)

> 처음 구현한 방식이고 코드에 남아 있다(`RETRIEVE_MODE=hybrid`). 측정해 보니 vector 검색에 tag re-ranking 과 Cross-encoder 를 더한 쪽이 나아서, 최종 구성은 `RETRIEVE_MODE=vector` 다. 비교 결과는 [evaluation/eval-data-v2.md](evaluation/eval-data-v2.md) 에 있다.

벡터 top-50과 키워드 top-50을 각각 구해 Reciprocal Rank Fusion으로 합친다.
`k=60`은 RRF 논문의 관례값이며 튜닝 대상이다.

```sql
WITH vec AS (
    SELECT id, ROW_NUMBER() OVER (ORDER BY embedding <=> $1) AS rank
    FROM case_chunks
    WHERE embedding IS NOT NULL
    ORDER BY embedding <=> $1
    LIMIT 50
),
kw AS (
    SELECT c.id, ROW_NUMBER() OVER (ORDER BY ts_rank_cd(c.tsv, q) DESC) AS rank
    FROM case_chunks c, plainto_tsquery('simple', $2) q
    WHERE c.tsv @@ q
    ORDER BY ts_rank_cd(c.tsv, q) DESC
    LIMIT 50
)
SELECT
    COALESCE(vec.id, kw.id) AS chunk_id,
    COALESCE(1.0 / (60 + vec.rank), 0) + COALESCE(1.0 / (60 + kw.rank), 0) AS rrf_score
FROM vec
FULL OUTER JOIN kw ON vec.id = kw.id
ORDER BY rrf_score DESC
LIMIT 50;
```

- `$1` = 질의 임베딩 (`vector(1024)`)
- `$2` = 질의 텍스트
- `<=>` = 코사인 거리 (작을수록 유사)

이 결과 50건을 리랭커에 넘겨 top-5를 확정한다.

### 2. Citation Gate 대조

```sql
-- 판례
SELECT id, case_no, court, decided_at, source_url
FROM cases
WHERE case_no_norm = regexp_replace($1, '[^0-9가-힣]', '', 'g');

-- 법령
SELECT id, law_name, article_no, content
FROM statutes
WHERE ref_key = $1;
```

결과가 있으면 `verified_exists`, 없으면 `not_found`.
DB에 없지만 실존 가능성이 있는 경우(수집 범위 밖)는 `unverifiable`로 분류한다.

### 3. 근거 판례 원문 조회 (병렬 뷰용)

```sql
SELECT case_no, court, decided_at, title, holding, summary, referenced, full_text, source_url
FROM cases
WHERE case_no_norm = regexp_replace($1, '[^0-9가-힣]', '', 'g');
```

---

## 확정 사항

| ID | 결정 | 근거 |
|---|---|---|
| D-A | 한국어 키워드 검색은 **`simple` 설정 + `pg_trgm`으로 시작** | 의미 매칭은 벡터 검색이 담당하고 키워드는 보조 역할이다. mecab-ko 같은 형태소 분석기는 Docker 이미지를 직접 빌드해야 해서 초기 세팅 리스크가 크다. Recall@10을 측정해 부족함이 드러나면 그때 도입하고, 도입 전후 지표 비교 자체를 평가 실험 항목으로 삼는다 |
| D-B | **`full_text` 확보 가능** — 전문까지 청킹한다 | 2026-09-11 법제처 API 실측. `판례내용` 필드로 전문이 제공된다(샘플 2,746자). `판시사항`·`판결요지`·`참조조문`·`참조판례`도 모두 채워져 온다 |
| D-G | **법제처 판례 DB = 1차 지원 범위.** 법제처에 없는 판례는 환각으로 단정하지 않고 "현재 지원 범위 밖"으로 표시한다. 데이터 소스는 나중에 넓힌다 | 3차 멘토링(2026-11-05). 법제처가 모든 판결을 공개하지는 않는다(실존이 확실한 판례 30건 중 25건만 검색됨). 그래서 "검색되지 않음"은 "없음"이 아니라 "지원 범위 밖"이다. LLM의 인용 가능 범위는 더 넓지만 법률 분야는 틀렸을 때 피해가 커서 범위를 좁히고 그 안의 정확도를 올린다 |
| D-H | **평가·데모 범위 = 교차로 사고, 민사+형사 판례, 일반행정 제외** | 2026-11-19 범위 결정. 코퍼스 v2(1,783건) 중 교차로 범위 474건. 본문 검색으로 함께 걸린 무관 판례는 `ai/data/corpus_v2_excluded.json`으로 제외한다. 검색 기본값은 민사+형사(`RETRIEVE_CASE_TYPES`), 프롬프트가 보상(민사)과 처벌(형사)을 구분해 설명한다 |

## 원본 데이터 → 컬럼 매핑

법제처 판례 본문 조회 API 응답 기준.

| API 필드 | 컬럼 | 전처리 |
|---|---|---|
| `사건번호` | `case_no` | 그대로. `case_no_norm`은 생성 컬럼 |
| `법원명` | `court` | |
| `선고일자` | `decided_at` | **`'20260514'` 형식 문자열** → `DATE`로 파싱 필요 |
| `사건종류명` | `case_type` | `민사` / `형사` |
| `사건명` | `title` | |
| `판시사항` | `holding` | `<br/>` → 개행 |
| `판결요지` | `summary` | `<br/>` → 개행 |
| `참조조문` | `referenced` | `<br/>` → 개행 |
| `참조판례` | `referenced_cases` | `<br/>` → 개행 |
| `판례내용` | `full_text` | `<br/>` → 개행. `【주 문】`·`【이 유】` 등이 구조 경계 |
| `판례상세링크` | `source_url` | |

`<br/>` 외의 HTML 태그나 엔티티는 나타나지 않는다(실측). 따라서 전처리는 `<br/>` 치환과 공백 정리로 충분하다.
`ai/scripts/fetch_cases.py`로 국가법령정보 공동활용 API 실제 호출 검증(2026-09-14). "교통사고" 검색 결과 총 470건.

## 결정 대기 항목

| ID | 내용 | 기한 |
|---|---|---|
| D-C | HNSW 파라미터(`m`, `ef_construction`) 튜닝 | 데이터 규모 확정 후 |
| D-E | 형태소 분석기 도입 여부 (D-A의 후속) | 검색 지표 1차 측정 후 |
