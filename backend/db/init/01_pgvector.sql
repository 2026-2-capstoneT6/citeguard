-- pgvector 확장 활성화 (DB 최초 생성 시 1회)
CREATE EXTENSION IF NOT EXISTS vector;

-- 한국어 전문검색용 확장 (선택)
CREATE EXTENSION IF NOT EXISTS pg_trgm;
