"""
질의 → 검색 → (리랭커) → 프롬프트 → LLM → 인용 추출. 백엔드가 부르는 진입점은
generate_answer()(한 번에)와 stream_pipeline()(토큰 단위 스트리밍)이다.

generate_answer() 의 반환 형식은 backend/app/main.py 의 옛 스텁과 같다.
  {"answer": str, "retrieved_count": int,
   "raw_citations": [{"raw", "ref_type", "ref_no", "char_offset", "in_context"}]}
`in_context`(인용이 제공한 근거 문서에 있던 것인가)는 스텁에는 없던 필드로, Citation Gate 가 쓴다.
근거가 부족하면 에러가 아니라 인용 없는 안내문을 돌려준다 (api.md D-1).

설정 (.env, 모두 선택)
  RETRIEVE_CASE_TYPES   검색에 쓸 사건 종류, 쉼표 구분 (기본 민사,형사). 빈 값이면 전부.   (D-F)
                        형사는 처벌 여부, 민사는 손해배상을 다룬다. 프롬프트가 둘을 구분해 설명하게 한다 (2026-11-19 범위 결정).
  RETRIEVE_MODE         hybrid(벡터+키워드 RRF, 기본) | vector(벡터만) | keyword. 11/5·11/25 두 번의 측정에서
                        벡터만이 정답 순위와 지연 모두 더 좋았다(ai/eval/results/golden_v1_retrieval.json).
  RETRIEVE_TAG_BOOST    1 이면 위저드 태그(좌회전·유턴·신호 없는 교차로·오토바이 등)가 맞는 판례를 상위 30건 안에서 위로 올린다
                        (기본 0). 골든셋 50건에서 정답이 상위 5건 안에 든 경우가 벡터 25 → 33건 (ai/eval/exp_search.py, ai/src/tags.py).
  RERANK_ENABLED        0 이면 리랭커를 건너뛴다 (기본 1)
  RERANK_CANDIDATES     리랭커에 넘길 후보 수 (기본 10, fp32 기준 약 1초). 지연은 후보 수에 거의 비례한다.
  RERANK_MIN_SCORE      근거 부족 판정 하한 (기본 0.2). 골든셋으로 보정 전의 임시값.
  ANSWER_TOP_K          답변에 쓸 판례 수 (기본 5)
"""

from __future__ import annotations

import logging
import os
import re
import time
from dataclasses import dataclass, field
from typing import Iterator

import psycopg
from dotenv import load_dotenv

from .citation import extract_case_numbers, extract_citations, extract_statutes
from .db import get_dsn
from .llm import LLM
from .prompt import (INSUFFICIENT, INSUFFICIENT_FOLLOWUP, SYSTEM, SYSTEM_FOLLOWUP, Doc,
                     build_followup_prompt, build_user_prompt)
from .query import Query, _domain_terms, build_query
from .retrieval import Hit, group_by_case, hybrid_search

__all__ = ["PipelineResult", "run_pipeline", "run_followup", "stream_pipeline", "generate_answer", "warmup"]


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
        """백엔드로 넘기는 값. query_text·retrieved·model·latency_ms 는 상담 기록(consultations)에 저장하는 용도다."""
        return {"answer": self.answer, "retrieved_count": self.retrieved_count,
                "raw_citations": self.raw_citations,
                "query_text": self.query_text,
                "retrieved": [{"case_no": h.case_no, "court": h.court,
                               "decided_at": h.decided_at.isoformat() if h.decided_at else None,
                               "rrf": round(float(h.rrf), 5), "rerank": None if h.rerank is None else round(h.rerank, 4)}
                              for h in self.hits],
                "model": self.model or None,
                "latency_ms": int(self.timings["total"] * 1000) if "total" in self.timings else None}


def _settings() -> dict:
    load_dotenv()
    env = os.environ.get
    types = [t.strip() for t in env("RETRIEVE_CASE_TYPES", "민사,형사").split(",") if t.strip()]
    mode = env("RETRIEVE_MODE", "hybrid")
    return dict(types=types or None, mode=mode if mode in ("hybrid", "vector", "keyword") else "hybrid",
                rerank=env("RERANK_ENABLED", "1") != "0",
                tag_boost=env("RETRIEVE_TAG_BOOST", "0") == "1",
                cands=int(env("RERANK_CANDIDATES", "10")),
                min_score=float(env("RERANK_MIN_SCORE", "0.2")),
                top_k=int(env("ANSWER_TOP_K", "5")))


def _retrieve(req: dict, q=None):
    """검색 + 리랭커. (질의, 답변에 쓸 근거, 검색된 판례 수, 단계별 시간)."""
    cfg, t = _settings(), {}
    t0 = time.time()
    q = q or build_query(req)
    hits = group_by_case(hybrid_search(q, case_types=cfg["types"], mode=cfg["mode"]))
    if hits and cfg["tag_boost"]:
        from .tags import boost_by_tags
        with psycopg.connect(get_dsn()) as conn:
            hits = boost_by_tags(hits, req, conn)
    t["search"] = time.time() - t0
    retrieved_count = len(hits)

    if hits and cfg["rerank"]:
        from .rerank import rerank
        t1 = time.time()
        hits = rerank(q.text, hits, top_k=cfg["top_k"], max_candidates=cfg["cands"])
        t["rerank"] = time.time() - t1
        if hits and (hits[0].rerank or 0) < cfg["min_score"]:
            hits = []                                     # 관련성이 너무 낮으면 근거 부족으로 본다
    else:
        hits = hits[:cfg["top_k"]]
    return q, hits, retrieved_count, t


def _load_docs(hits: list[Hit]) -> list[Doc]:
    with psycopg.connect(get_dsn()) as conn, conn.cursor() as cur:
        cur.execute("SELECT id, title, holding, summary, referenced FROM cases WHERE id = ANY(%s)",
                    ([h.case_id for h in hits],))
        meta = {r[0]: r[1:] for r in cur.fetchall()}
    docs = []
    for i, h in enumerate(hits, 1):
        title, holding, summary, referenced = meta.get(h.case_id, (None,) * 4)
        docs.append(Doc(i, h.case_no, h.court, h.decided_at, h.case_type,
                        title, holding, summary, h.content, referenced))
    return docs


def _context_refs(hits: list[Hit], docs: list[Doc]) -> tuple[set[str], list[str]]:
    """제공한 근거에 있던 사건번호 집합과 법령 ref_no 목록."""
    cases: set[str] = set()
    for h in hits:
        cases.update(c["ref_no"] for c in extract_case_numbers(h.case_no))   # '98다14252, 14269' 도 풀어서
        cases.add(re.sub(r"[^0-9가-힣]", "", h.case_no))
    text = " ".join(" ".join(x for x in (d.referenced, d.holding, d.summary, d.excerpt) if x) for d in docs)
    return cases, [s["ref_no"] for s in extract_statutes(text)]


def _statute_in_context(ref_no: str, context: list[str]) -> bool:
    # 답변이 '제25조 제1항'처럼 더 구체적이거나 덜 구체적이어도 같은 조문으로 본다
    return any(ref_no.startswith(c) or c.startswith(ref_no) for c in context)


def _assemble(answer: str, hits: list[Hit], docs: list[Doc], q, retrieved_count: int,
              model: str, t: dict) -> PipelineResult:
    cites = extract_citations(answer)
    cases, statutes = _context_refs(hits, docs)
    stray = []
    for c in cites:
        if c["ref_type"] == "court_case":
            c["in_context"] = c["ref_no"] in cases
            if not c["in_context"]:
                stray.append(c["ref_no"])
        else:
            c["in_context"] = _statute_in_context(c["ref_no"], statutes)
    return PipelineResult(answer=answer, retrieved_count=retrieved_count, raw_citations=cites,
                          query_text=q.text, hits=hits, out_of_context=stray, model=model, timings=t)


def run_pipeline(req: dict, *, llm: LLM | None = None) -> PipelineResult:
    t0 = time.time()
    q, hits, retrieved_count, t = _retrieve(req)
    if not hits:
        return PipelineResult(answer=INSUFFICIENT, retrieved_count=0, raw_citations=[],
                              query_text=q.text, insufficient=True, timings=t)
    docs = _load_docs(hits)
    t1 = time.time()
    res = (llm or LLM()).generate(SYSTEM, build_user_prompt(req, docs))
    t["llm"] = time.time() - t1
    out = _assemble(res.text.strip(), hits, docs, q, retrieved_count, res.model, t)
    t["total"] = time.time() - t0
    return out


def _prior_cases(prev_answer: str, have: set[int]) -> list[Hit]:
    """이전 답변이 인용한 판례를 DB에서 다시 불러와 근거로 쓴다(후속 답변이 이전 답변과 모순되지 않고,
    그 판례를 인용해도 근거 밖 인용이 되지 않게). 코퍼스에 없는 번호는 건너뛴다."""
    refs = {re.sub(r"[^0-9가-힣]", "", c["ref_no"]) for c in extract_case_numbers(prev_answer)}
    if not refs:
        return []
    with psycopg.connect(get_dsn()) as conn, conn.cursor() as cur:
        cur.execute("""SELECT id, case_no, court, decided_at, case_type, coalesce(summary, holding, '')
                       FROM cases
                       WHERE case_no_norm = ANY(%(r)s)
                          OR regexp_replace(split_part(case_no, ',', 1), '[^0-9가-힣]', '', 'g') = ANY(%(r)s)
                       LIMIT 3""", {"r": list(refs)})
        rows = cur.fetchall()
    return [Hit(0, i, no, court, dt, ct, "summary", text, None, None, 0.0)
            for i, no, court, dt, ct, text in rows if i not in have]


def run_followup(req: dict, prev_answer: str, history: list[dict], question: str,
                 *, llm: LLM | None = None, _agent: bool = True) -> PipelineResult:
    """후속 질문. 사고 정보 + 질문으로 다시 검색하고, 이전 답변이 인용한 판례도 근거에 포함해 답한다.
    FOLLOWUP_MODE=agent 면 도구 호출 하네스(agent.py)로 넘긴다. 거기서 실패하면 이 방식으로 돌아온다."""
    load_dotenv()
    if _agent and llm is None and os.environ.get("FOLLOWUP_MODE") == "agent":
        try:
            from .agent import run_followup_agent
            return run_followup_agent(req, prev_answer, history, question)
        except Exception:
            logging.getLogger("citeguard.agent").exception("도구 호출 후속 질문 실패, 기존 방식으로 답한다")
    t0 = time.time()
    base = build_query(req)
    terms = _domain_terms(question) or base.terms
    q = Query(text=f"{question} (사고 상황: {base.text})", terms=terms)
    q, hits, retrieved_count, t = _retrieve(req, q)
    hits = hits + _prior_cases(prev_answer, {h.case_id for h in hits})
    if not hits:
        return PipelineResult(answer=INSUFFICIENT_FOLLOWUP, retrieved_count=0, raw_citations=[],
                              query_text=q.text, insufficient=True, timings=t)
    docs = _load_docs(hits)
    t1 = time.time()
    res = (llm or LLM()).generate(SYSTEM_FOLLOWUP,
                                  build_followup_prompt(req, docs, prev_answer, history, question))
    t["llm"] = time.time() - t1
    out = _assemble(res.text.strip(), hits, docs, q, retrieved_count, res.model, t)
    t["total"] = time.time() - t0
    return out


def stream_pipeline(req: dict, *, llm: LLM | None = None) -> Iterator[tuple[str, object]]:
    """토큰 단위 스트리밍. 이벤트를 (종류, 값)으로 내보낸다.
      ("retrieval", {"retrieved_count": n})  검색 완료
      ("token", "글자 조각")                 생성 중 (반복)
      ("final", PipelineResult)             마지막. result.answer 는 토큰을 이어 붙인 것과 같다
    answer 를 strip 하지 않는 이유: 화면에 이어 붙인 글과 citations.char_offset 이 어긋나지 않게 하려는 것."""
    t0 = time.time()
    q, hits, retrieved_count, t = _retrieve(req)
    yield "retrieval", {"retrieved_count": retrieved_count if hits else 0}

    if not hits:
        for piece in re.findall(r"\S+\s*", INSUFFICIENT):
            yield "token", piece
        yield "final", PipelineResult(answer=INSUFFICIENT, retrieved_count=0, raw_citations=[],
                                      query_text=q.text, insufficient=True, timings=t)
        return

    docs = _load_docs(hits)
    llm = llm or LLM()
    t1, parts, first = time.time(), [], None
    for piece in llm.stream(SYSTEM, build_user_prompt(req, docs)):
        if first is None:
            first = time.time() - t0
        parts.append(piece)
        yield "token", piece
    t["llm"] = time.time() - t1
    t["first_token"] = first if first is not None else 0.0
    out = _assemble("".join(parts), hits, docs, q, retrieved_count, llm.model, t)
    t["total"] = time.time() - t0
    yield "final", out


def generate_answer(req) -> dict:
    """백엔드 진입점(한 번에). ConsultationRequest(pydantic) 와 dict 둘 다 받는다."""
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
