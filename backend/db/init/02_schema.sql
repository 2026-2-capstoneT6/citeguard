-- CiteGuard 초기 스키마
-- PostgreSQL 16 + pgvector
-- 실행: psql -U citeguard -d citeguard -f 01_schema.sql
--      (docker-entrypoint-initdb.d 에 두면 DB 최초 생성 시 자동 실행)

CREATE EXTENSION IF NOT EXISTS vector;    -- 벡터 검색
CREATE EXTENSION IF NOT EXISTS pg_trgm;   -- 트라이그램(부분 문자열 매칭)


-- =====================================================================
-- 판례
-- =====================================================================
CREATE TABLE IF NOT EXISTS cases (
    id           BIGSERIAL PRIMARY KEY,

    -- 사건번호. Citation Gate 대조의 기준 키.
    case_no      TEXT        NOT NULL UNIQUE,          -- '2019다12345'
    -- 표기 변형(공백·마침표·괄호)을 제거한 정규화 형태. 대조 시 이 컬럼을 쓴다.
    case_no_norm TEXT        GENERATED ALWAYS AS (
                     regexp_replace(case_no, '[^0-9가-힣]', '', 'g')
                 ) STORED,

    court        TEXT,                                  -- '대법원', '서울중앙지방법원'
    decided_at   DATE,                                  -- 선고일
    case_type    TEXT,                                  -- '민사', '형사'
    instance     TEXT,                                  -- '1심', '2심', '3심'
    title        TEXT,                                  -- 사건명

    holding      TEXT,                                  -- 판시사항
    summary      TEXT,                                  -- 판결요지
    referenced   TEXT,                                  -- 참조조문 (법령)
    -- 참조판례. 실제 인용 문자열이 그대로 들어있어 Citation Gate 정규식 검증과
    -- 인용 픽스처(실존 인용) 구축에 그대로 쓸 수 있다.
    --   예: '대법원 2026. 1. 29. 선고 2022다287284 판결(공2026상, 641)'
    referenced_cases TEXT,
    full_text    TEXT,                                  -- 전문 (판례내용). D-B 확보 확인됨

    source_url   TEXT,
    is_traffic   BOOLEAN     NOT NULL DEFAULT FALSE,    -- 교통사고 관련 필터
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON COLUMN cases.case_no_norm IS 'Citation Gate 대조용 정규화 사건번호';


-- =====================================================================
-- 판례 청크 (검색 단위)
--   통짜 분할 금지. 판례의 구조 단위로 쪼갠다.
-- =====================================================================
DO $$ BEGIN
    CREATE TYPE chunk_section AS ENUM ('holding', 'summary', 'referenced', 'reasoning');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS case_chunks (
    id         BIGSERIAL PRIMARY KEY,
    case_id    BIGINT        NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    section    chunk_section NOT NULL,
    seq        INT           NOT NULL DEFAULT 0,   -- 같은 section 내 순번
    content    TEXT          NOT NULL,
    token_len  INT,

    embedding  vector(1024),                        -- BGE-M3 출력 차원

    -- 키워드 검색용. 'simple' 설정은 한국어 형태소 분석을 하지 않는다(아래 주석 참조).
    tsv        tsvector      GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,

    created_at TIMESTAMPTZ   NOT NULL DEFAULT now(),
    UNIQUE (case_id, section, seq)
);

-- NOTE(한국어 검색, 결정 D-A): 'simple' 설정은 공백/구두점 기준으로만 토큰을 나눈다.
--   조사가 붙은 형태('사고를', '사고가')를 다른 토큰으로 취급하므로 재현율이 떨어진다.
--   그럼에도 MVP는 simple + 트라이그램 인덱스로 시작한다. 의미 매칭은 벡터 검색이
--   담당하고 키워드는 보조 역할이며, 형태소 분석기(mecab-ko)는 Docker 이미지를 직접
--   빌드해야 해서 초기 세팅 리스크가 크기 때문이다.
--   Recall@10을 측정해 부족함이 확인되면 그때 도입한다(D-E).


-- =====================================================================
-- 법령 조문
-- =====================================================================
CREATE TABLE IF NOT EXISTS statutes (
    id             BIGSERIAL PRIMARY KEY,

    law_name       TEXT        NOT NULL,             -- '도로교통법'
    article_no     TEXT        NOT NULL,             -- '제5조'
    paragraph_no   TEXT,                             -- '제1항'
    item_no        TEXT,                             -- '제1호'

    -- Citation Gate 대조 키. '도로교통법제5조제1항' 형태로 정규화해 저장.
    ref_key        TEXT        NOT NULL UNIQUE,

    content        TEXT        NOT NULL,
    effective_date DATE,
    source_url     TEXT,

    embedding      vector(1024),
    tsv            tsvector    GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,

    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- =====================================================================
-- 상담 기록 (평가·재현·피드백의 기준)
-- =====================================================================
CREATE TABLE IF NOT EXISTS consultations (
    id            UUID        PRIMARY KEY DEFAULT gen_random_uuid(),

    input         JSONB       NOT NULL,     -- 위저드 입력 원본
    query_text    TEXT,                     -- 검색에 사용한 변환 질의
    answer        TEXT,                     -- 생성된 답변 (마크다운)

    trust_score   REAL,
    trust_band    TEXT        CHECK (trust_band IN ('high','medium','low','unverified')),
    flags         TEXT[]      NOT NULL DEFAULT '{}',

    -- 재현성: 어떤 근거 문서가 선택됐는지 기록 (chunk id 배열 + 점수)
    retrieved     JSONB,

    model         TEXT,                     -- 사용한 LLM 식별자
    latency_ms    INT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- =====================================================================
-- 인용별 검증 결과 (Citation Gate 출력)
-- =====================================================================
CREATE TABLE IF NOT EXISTS consultation_citations (
    id              BIGSERIAL PRIMARY KEY,
    consultation_id UUID    NOT NULL REFERENCES consultations(id) ON DELETE CASCADE,

    raw             TEXT    NOT NULL,       -- 답변에 나타난 원문 그대로
    ref_type        TEXT    NOT NULL CHECK (ref_type IN ('court_case','statute')),
    ref_no          TEXT,                   -- 추출·정규화된 식별자

    -- 근거 문서(context)에 실제로 있던 인용인가
    in_context      BOOLEAN NOT NULL DEFAULT FALSE,

    -- [1단계] 실존 검증: DB 대조 결과
    verification    TEXT    NOT NULL CHECK (
                        verification IN ('verified_exists','not_found','unverifiable')),

    -- [2단계] 정합성 검증: 답변의 주장 문장 vs 실제 판결요지의 함의 관계.
    --   1단계가 verified_exists일 때만 수행한다. 그 외에는 'not_checked'.
    consistency     TEXT    NOT NULL DEFAULT 'not_checked' CHECK (
                        consistency IN ('entailment','neutral','contradiction','not_checked')),
    consistency_score REAL,                 -- 판정 확신도 0.0~1.0
    -- 어떤 문장을 판정했는지. 평가·디버깅에 필수 (이게 없으면 오답 분석이 불가능)
    claim_text      TEXT,

    case_id         BIGINT  REFERENCES cases(id),
    statute_id      BIGINT  REFERENCES statutes(id),
    char_offset     INT                     -- 답변 본문 내 위치 (프론트 하이라이트용)
);

-- 인용 신뢰 등급은 저장하지 않고 (verification, consistency, in_context)로 파생시킨다.
--   검증 완료     : verified_exists + entailment
--   부분 검증     : verified_exists + (neutral | not_checked) 또는 unverifiable
--   인용 오류 의심 : verified_exists + contradiction, 또는 in_context = false
--   환각          : not_found
-- 규칙이 바뀔 때 과거 기록까지 재계산되어야 하므로 컬럼으로 굳히지 않는다.


-- =====================================================================
-- 사용자 피드백
-- =====================================================================
CREATE TABLE IF NOT EXISTS feedback (
    id              BIGSERIAL   PRIMARY KEY,
    consultation_id UUID        NOT NULL REFERENCES consultations(id) ON DELETE CASCADE,
    rating          SMALLINT    CHECK (rating BETWEEN 1 AND 5),
    reason          TEXT,
    is_hallucination BOOLEAN    NOT NULL DEFAULT FALSE,   -- 환각 제보 여부
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- =====================================================================
-- 인덱스
-- =====================================================================

-- Citation Gate 대조 (가장 빈번한 조회)
CREATE INDEX IF NOT EXISTS idx_cases_case_no_norm ON cases (case_no_norm);
CREATE INDEX IF NOT EXISTS idx_cases_traffic      ON cases (is_traffic) WHERE is_traffic;

-- 벡터 검색 (HNSW: 빌드는 느리지만 조회가 빠름)
CREATE INDEX IF NOT EXISTS idx_case_chunks_embedding
    ON case_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_statutes_embedding
    ON statutes    USING hnsw (embedding vector_cosine_ops);

-- 키워드 검색
CREATE INDEX IF NOT EXISTS idx_case_chunks_tsv  ON case_chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS idx_statutes_tsv     ON statutes    USING gin (tsv);

-- 부분 문자열 / 오타 대응
CREATE INDEX IF NOT EXISTS idx_case_chunks_trgm
    ON case_chunks USING gin (content gin_trgm_ops);

CREATE INDEX IF NOT EXISTS idx_case_chunks_case_id ON case_chunks (case_id);
CREATE INDEX IF NOT EXISTS idx_citations_consult   ON consultation_citations (consultation_id);
CREATE INDEX IF NOT EXISTS idx_feedback_consult    ON feedback (consultation_id);
