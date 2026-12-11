"""
하이브리드 검색: 벡터 + 키워드(simple tsvector, 접두사 OR) → RRF.
쿼리 구조는 docs/db-schema.md 기준이고, 한국어 질의에 맞춰 키워드 쪽을 두 가지 바꿨다.

  1. plainto_tsquery 는 모든 토큰을 AND 로 묶어서 긴 자연어 질의에서는 거의 항상 0건이 된다.
     핵심어를 OR 로 묶는다.
  2. 'simple' 설정은 조사를 떼지 못한다('좌회전하던' ≠ '좌회전'). 핵심어에 접두사 매칭(:*)을 쓴다.

JOIN 때문에 벡터 순위는 HNSW 인덱스가 아니라 정확 탐색(전수 비교)으로 구한다.
청크 1.2만 개에서는 수십 ms라 충분하고, 근사 오차도 없다. 규모가 커지면 인덱스 경로로 바꿀 것.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

import psycopg

from .db import get_dsn
from .embedding import embed_query, to_vector_literal
from .query import Query

__all__ = ["Hit", "hybrid_search", "group_by_case"]

RRF_K = 60                  # RRF 논문의 관례값. 튜닝 대상.
CANDIDATES = 50             # 채널별 후보 수
_SAFE = re.compile(r"[^가-힣A-Za-z0-9]")

_SQL = """
WITH vec AS (
    SELECT c.id, ROW_NUMBER() OVER (ORDER BY c.embedding <=> %(qv)s::vector) AS rank
    FROM case_chunks c JOIN cases k ON k.id = c.case_id
    WHERE c.embedding IS NOT NULL AND %(use_vec)s
      AND (%(types)s::text[] IS NULL OR k.case_type = ANY(%(types)s))
    ORDER BY c.embedding <=> %(qv)s::vector
    LIMIT %(n)s
),
kw AS (
    SELECT c.id, ROW_NUMBER() OVER (ORDER BY ts_rank_cd(c.tsv, q, 1) DESC, c.id) AS rank
    FROM case_chunks c JOIN cases k ON k.id = c.case_id, to_tsquery('simple', %(tq)s) q
    WHERE c.tsv @@ q AND %(use_kw)s
      AND (%(types)s::text[] IS NULL OR k.case_type = ANY(%(types)s))
    ORDER BY ts_rank_cd(c.tsv, q, 1) DESC, c.id
    LIMIT %(n)s
),
fused AS (
    SELECT COALESCE(vec.id, kw.id) AS id, vec.rank AS vec_rank, kw.rank AS kw_rank,
           COALESCE(1.0 / (%(k)s + vec.rank), 0) + COALESCE(1.0 / (%(k)s + kw.rank), 0) AS rrf
    FROM vec FULL OUTER JOIN kw ON vec.id = kw.id
    ORDER BY rrf DESC
    LIMIT %(n)s
)
SELECT f.id, c.case_id, k.case_no, k.court, k.decided_at, k.case_type, c.section::text,
       c.content, f.vec_rank, f.kw_rank, f.rrf
FROM fused f JOIN case_chunks c ON c.id = f.id JOIN cases k ON k.id = c.case_id
ORDER BY f.rrf DESC, f.id
"""


@dataclass
class Hit:
    chunk_id: int
    case_id: int
    case_no: str
    court: str | None
    decided_at: date | None
    case_type: str | None
    section: str
    content: str
    vec_rank: int | None
    kw_rank: int | None
    rrf: float
    rerank: float | None = None          # 리랭커 점수 (rerank.py 가 채움)


def _tsquery(terms: list[str]) -> str:
    """핵심어 → `'좌회전':* | '교차로':*`. 특수문자는 제거해 쿼리 주입을 막는다."""
    clean = [t for t in (_SAFE.sub("", t) for t in terms) if len(t) >= 2]
    # 핵심어가 없으면(짧은 자유 서술 등) 아무것도 맞지 않는 말을 넣는다. 빈 문자열 `''` 은 to_tsquery 에서 문법 오류가 난다.
    return " | ".join(f"'{t}':*" for t in clean) or "'핵심어없음zz'"


def hybrid_search(query: Query, *, top_n: int = CANDIDATES, rrf_k: int = RRF_K,
                  case_types: list[str] | None = None, mode: str = "hybrid",
                  dedupe: bool = True) -> list[Hit]:
    """mode: hybrid | vector | keyword  (ablation 용). dedupe: 같은 본문 청크 제거."""
    if mode not in ("hybrid", "vector", "keyword"):
        raise ValueError(mode)
    qv = to_vector_literal(embed_query(query.text)) if mode != "keyword" else None
    params = dict(qv=qv or "[" + ",".join(["0"] * 1024) + "]", tq=_tsquery(query.terms),
                  types=case_types, n=top_n * 2 if dedupe else top_n, k=rrf_k,
                  use_vec=mode != "keyword", use_kw=mode != "vector")
    with psycopg.connect(get_dsn()) as conn, conn.cursor() as cur:
        cur.execute(_SQL, params)
        rows = cur.fetchall()

    hits, seen = [], set()
    for r in rows:
        if dedupe:
            if r[7] in seen:               # 같은 문구가 여러 판례에 반복되는 청크(최대 33개) 제거
                continue
            seen.add(r[7])
        hits.append(Hit(*r))
        if len(hits) == top_n:
            break
    return hits


def group_by_case(hits: list[Hit]) -> list[Hit]:
    """판례당 가장 앞선 청크 하나만 남긴다. 순서는 유지. Recall@10 은 이 단위로 센다."""
    seen, out = set(), []
    for h in hits:
        if h.case_id not in seen:
            seen.add(h.case_id)
            out.append(h)
    return out
