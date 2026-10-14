"""
질의 → 검색 → (리랭커) → 프롬프트 → LLM → 인용 추출. 백엔드가 부르는 진입점은 generate_answer().

반환 형식은 backend/app/main.py 의 generate() 스텁과 같다 (백엔드는 import 만 바꾸면 된다).
  {"answer": str, "retrieved_count": int,
   "raw_citations": [{"raw", "ref_type", "ref_no", "char_offset"}]}
근거가 부족하면 에러가 아니라 인용 없는 안내문을 돌려준다 (api.md D-1).
백엔드는 raw_citations 가 비면 flags 에 insufficient_evidence 를 붙인다.

설정 (.env, 모두 선택)
  RETRIEVE_CASE_TYPES   검색에 쓸 사건 종류, 쉼표 구분 (기본 민사). 빈 값이면 전부.   (D-F)
  RERANK_ENABLED        0 이면 리랭커를 건너뛴다 (기본 1)
  RERANK_CANDIDATES     리랭커에 넘길 후보 수 (기본 10, fp32 기준 약 1초). 지연은 후보 수에 거의 비례한다.
  RERANK_MIN_SCORE      근거 부족 판정 하한 (기본 0.2). 골든셋으로 보정 전의 임시값.
  ANSWER_TOP_K          답변에 쓸 판례 수 (기본 5)
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field

import psycopg
from dotenv import load_dotenv

from .citation import extract_case_numbers, extract_citations
from .db import get_dsn
from .llm import LLM
from .prompt import INSUFFICIENT, SYSTEM, Doc, build_user_prompt
from .query import build_query
from .retrieval import Hit, group_by_case, hybrid_search

__all__ = ["PipelineResult", "run_pipeline", "generate_answer", "warmup"]


@dataclass
class PipelineResult:
    answer: str
    retrieved_count: int
    raw_citations: list[dict]
    query_text: str = ""
    hits: list[Hit] = field(default_factory=list)        # 답변에 쓴 근거 (판례당 1개)
    insufficient: bool = False
    out_of_context: list[str] = field(default_factory=list)   # 인용했지만 제공 근거에 없던 사건번호
    model: str = ""
    timings: dict = field(default_factory=dict)

    def to_contract(self) -> dict:
        return {"answer": self.answer, "retrieved_count": self.retrieved_count,
                "raw_citations": self.raw_citations}


def _settings() -> dict:
    load_dotenv()
    env = os.environ.get
    types = [t.strip() for t in env("RETRIEVE_CASE_TYPES", "민사").split(",") if t.strip()]
    return dict(types=types or None,
                rerank=env("RERANK_ENABLED", "1") != "0",
                cands=int(env("RERANK_CANDIDATES", "10")),
                min_score=float(env("RERANK_MIN_SCORE", "0.2")),
                top_k=int(env("ANSWER_TOP_K", "5")))


def _load_docs(hits: list[Hit]) -> list[Doc]:
    with psycopg.connect(get_dsn()) as conn, conn.cursor() as cur:
        cur.execute("SELECT id, title, holding, summary FROM cases WHERE id = ANY(%s)",
                    ([h.case_id for h in hits],))
        meta = {r[0]: r[1:] for r in cur.fetchall()}
    docs = []
    for i, h in enumerate(hits, 1):
        title, holding, summary = meta.get(h.case_id, (None, None, None))
        docs.append(Doc(i, h.case_no, h.court, h.decided_at, h.case_type,
                        title, holding, summary, h.content))
    return docs


def _provided_ref_nos(hits: list[Hit]) -> set[str]:
    """제공한 근거의 사건번호들 (합쳐진 표기 '98다14252, 14269' 도 풀어서)."""
    out: set[str] = set()
    for h in hits:
        out.update(c["ref_no"] for c in extract_case_numbers(h.case_no))
        out.add(re.sub(r"[^0-9가-힣]", "", h.case_no))
    return out


def run_pipeline(req: dict, *, llm: LLM | None = None) -> PipelineResult:
    cfg, t = _settings(), {}
    t0 = time.time()

    q = build_query(req)
    t["query"] = time.time() - t0

    t1 = time.time()
    hits = group_by_case(hybrid_search(q, case_types=cfg["types"]))
    t["search"] = time.time() - t1
    retrieved_count = len(hits)

    if hits and cfg["rerank"]:
        from .rerank import rerank
        t2 = time.time()
        hits = rerank(q.text, hits, top_k=cfg["top_k"], max_candidates=cfg["cands"])
        t["rerank"] = time.time() - t2
        if hits and (hits[0].rerank or 0) < cfg["min_score"]:
            hits = []                                     # 관련성이 너무 낮으면 근거 부족으로 본다
    else:
        hits = hits[:cfg["top_k"]]

    if not hits:
        return PipelineResult(answer=INSUFFICIENT, retrieved_count=0, raw_citations=[],
                              query_text=q.text, insufficient=True, timings=t)

    docs = _load_docs(hits)
    llm = llm or LLM()
    t3 = time.time()
    res = llm.generate(SYSTEM, build_user_prompt(req, docs))
    t["llm"] = time.time() - t3
    answer = res.text.strip()

    cites = extract_citations(answer)
    provided = _provided_ref_nos(hits)
    stray = [c["ref_no"] for c in cites if c["ref_type"] == "court_case" and c["ref_no"] not in provided]
    t["total"] = time.time() - t0
    return PipelineResult(answer=answer, retrieved_count=retrieved_count, raw_citations=cites,
                          query_text=q.text, hits=hits, out_of_context=stray,
                          model=res.model, timings=t)


def generate_answer(req) -> dict:
    """백엔드 진입점. ConsultationRequest(pydantic) 와 dict 둘 다 받는다."""
    data = req.model_dump() if hasattr(req, "model_dump") else dict(req)
    return run_pipeline(data).to_contract()


def warmup() -> dict:
    """서버 시작 때 한 번 부른다. 첫 요청이 모델 로딩(약 15초)을 떠안지 않게 임베딩·리랭커를 미리 올린다."""
    t = time.time()
    from .embedding import embed_query
    embed_query("워밍업")
    if _settings()["rerank"]:
        from .rerank import _scores
        _scores("워밍업", [Hit(0, 0, "", None, None, None, "reasoning", "워밍업 문장", None, None, 0.0)], 1)
    return {"warmup_seconds": round(time.time() - t, 1)}
