"""
CiteGuard 검증 도구를 MCP 서버로 연다 (CITEGUARD_MCP=1 일 때만, 주소는 /mcp).

다른 AI 앱이 우리 Citation Gate 를 도구로 쓸 수 있다. 앱의 답변 생성과는 별개 경로다.
  verify_citations(text)          글 속 판례·조문 인용을 뽑아 실존 여부와 내용 일치를 판정
  search_cases(query)             사고 상황 문장으로 판례 검색
  get_case(case_no)               사건번호로 판시사항·판결요지
  get_statute(law_name, article)  조문 원문
같은 검증을 REST(`POST /api/verify`)로도 부를 수 있다(main.py).
"""

from __future__ import annotations

import asyncio
import os

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

# DNS rebinding 보호는 켜 둔다. 기본은 이 컴퓨터에서 온 요청만 받고, 공개 주소로 열 때는 그 호스트 이름을
# MCP_ALLOWED_HOSTS 에 적는다 (쉼표로 구분. 예: example-8000.proxy.runpod.net).
_EXTRA_HOSTS = [h.strip() for h in os.environ.get("MCP_ALLOWED_HOSTS", "").split(",") if h.strip()]
_SECURITY = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=["127.0.0.1:*", "localhost:*", "[::1]:*", *_EXTRA_HOSTS],
    allowed_origins=["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*", *(f"https://{h}" for h in _EXTRA_HOSTS)],
)

mcp = FastMCP(
    "CiteGuard",
    instructions=("한국 교통사고(교차로 중심) 판례·법령 인용 검증 도구입니다. 법률 답변에 사건번호나 조문이 나오면 "
                  "verify_citations 로 실존 여부와 내용 일치를 확인하세요. 검증 결과는 참고용이며 법률 자문이 아닙니다."),
    stateless_http=True, json_response=True, streamable_http_path="/mcp",
    transport_security=_SECURITY,
)


def _source_name(src: dict | None) -> str | None:
    """판례는 사건번호(법원), 조문은 법령명과 조문 번호."""
    if not src:
        return None
    if src.get("case_no"):
        return src["case_no"] + (f" ({src['court']})" if src.get("court") else "")
    return " ".join(x for x in (src.get("law_name"), src.get("article_no")) if x) or None


def verify_text(text: str) -> dict:
    """글에서 인용을 뽑아 Citation Gate(1단계 실존, 켜져 있으면 2단계 정합성)로 검증한다."""
    from ai.src.citation import extract_citations
    from ai.src.gate import summarize, verify_citations
    text = (text or "")[:6000]
    raw = extract_citations(text)
    cites, flags = verify_citations(raw, text, external=True)
    label = {"verified_exists": "실존 확인", "not_found": "DB에서 찾지 못함", "unverifiable": "확인 불가 (DB에 없는 번호)"}
    out = [{"인용": c.get("raw"), "종류": "판례" if c.get("ref_type") == "court_case" else "법령",
            "실존": label.get(c.get("verification"), c.get("verification")),
            "내용_일치": {"entailment": "일치", "neutral": "확인 필요", "contradiction": "모순 의심",
                       "not_checked": "검사 안 함"}.get(c.get("consistency"), c.get("consistency")),
            "검사한_문장": c.get("claim_text"),
            "출처": _source_name(c.get("source")), "출처_URL": (c.get("source") or {}).get("url")} for c in cites]
    s = summarize(cites, flags, external=True)
    return {"인용_수": len(out), "실존_확인": sum(c.get("verification") == "verified_exists" for c in cites),
            "찾지_못함": sum(c.get("verification") != "verified_exists" for c in cites),
            "신뢰도": s["trust_band"], "인용": out,
            "안내": "DB 범위는 교통사고(교차로 중심) 판례 1,783건과 관련 법령 조문입니다. 범위 밖 판례는 실존해도 '찾지 못함'으로 나옵니다."}


def _search(query: str) -> list[dict]:
    from ai.src.pipeline import _load_docs, _retrieve
    from ai.src.prompt import _cut
    from ai.src.query import Query, _domain_terms
    q = Query(text=query[:500], terms=_domain_terms(query) or ["사고"])
    _, hits, _, _ = _retrieve({"description": query}, q)
    return [{"사건번호": d.case_no, "법원": d.court, "선고일": str(d.decided_at or ""), "사건종류": d.case_type,
             "사건명": d.title, "판시사항": _cut(d.holding, 400), "판결요지": _cut(d.summary, 600)}
            for d in (_load_docs(hits) if hits else [])]


@mcp.tool()
async def verify_citations(text: str) -> dict:
    """법률 답변 글에 들어 있는 판례 사건번호와 법령 조문 인용을 검증한다. 각 인용이 실제로 존재하는지,
    그 인용이 붙은 문장이 판례 내용과 맞는지 돌려준다. AI 가 쓴 법률 답변을 사용자에게 보여 주기 전에 부른다."""
    return await asyncio.to_thread(verify_text, text)


@mcp.tool()
async def search_cases(query: str) -> list[dict]:
    """교통사고 판례를 검색한다. 사고 상황(장소, 신호, 진행 방향, 상대)과 쟁점을 한국어 문장으로 넣는다. 판례 최대 5건."""
    return await asyncio.to_thread(_search, query)


@mcp.tool()
async def get_case(case_no: str) -> dict:
    """사건번호(예: 94다8693)로 판례의 판시사항과 판결요지를 가져온다. DB 에 없으면 found=false."""
    def run() -> dict:
        from fastapi import HTTPException
        from .main import get_case as _get
        try:
            return {"found": True, **_get(case_no)}
        except HTTPException:
            return {"found": False, "case_no": case_no}
    return await asyncio.to_thread(run)


@mcp.tool()
async def get_statute(law_name: str, article: str) -> dict:
    """법령 조문 원문을 가져온다. 예: law_name='도로교통법', article='제25조'."""
    def run() -> dict:
        from ai.src.agent import _statute
        text, key = _statute(law_name, article)
        return {"found": key is not None, "ref": key, "text": text}
    return await asyncio.to_thread(run)
