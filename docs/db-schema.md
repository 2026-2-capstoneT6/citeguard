# DB 스키마

> 상태: 미착수 — **1~2주차 최우선 확정 항목**
> PostgreSQL 16 + pgvector

## 테이블 (예정)

### `cases` — 판례 원문

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `id` | bigserial PK | |
| `case_no` | text UNIQUE | 사건번호 (예: 2019다12345) — **Citation Gate 대조 키** |
| `court` | text | 법원 |
| `decided_at` | date | 선고일 |
| `case_type` | text | 사건 종류 |
| `instance` | text | 심급 |
| `holding` | text | 판시사항 |
| `summary` | text | 판결요지 |
| `full_text` | text | 전문 (확보 가능 시) |
| `source_url` | text | 출처 |

### `case_chunks` — 검색용 청크

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `id` | bigserial PK | |
| `case_id` | bigint FK → cases | |
| `section` | text | 판시사항 / 판결요지 / 참조조문 / 이유 |
| `content` | text | 청크 본문 |
| `embedding` | vector(1024) | BGE-M3 임베딩 |
| `tsv` | tsvector | 키워드 검색용 (Postgres FTS) |

### `statutes` — 법령 조문

| 컬럼 | 타입 |
|---|---|
| `id` | bigserial PK |
| `law_name` | text |
| `article` | text (조·항·호) |
| `content` | text |
| `effective_date` | date |

### `feedback` — 답변 피드백

| 컬럼 | 타입 |
|---|---|
| `id` | bigserial PK |
| `consultation_id` | text |
| `rating` | smallint (+1 / -1) |
| `hallucination_report` | text |
| `created_at` | timestamptz |

## 인덱스 (예정)

```sql
CREATE INDEX ON case_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX ON case_chunks USING gin (tsv);
CREATE INDEX ON cases (case_no);
```
