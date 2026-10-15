"""
Citation Gate v1 — 1단계 실존 검증과 신뢰 등급 요약. 규칙은 docs/architecture.md, docs/api.md 기준.

  verification   verified_exists | not_found | unverifiable
  consistency    v1 에서는 항상 not_checked (2단계 정합성은 Phase 3)

판정 원칙 (D-3)
  판례  코퍼스에 있으면 verified_exists. 없다고 환각이라 단정하지 않는다. 코퍼스는 교통사고 판례만 모아서
        답변이 인용하는 판례의 상당수가 코퍼스 밖에 있다(실측 66.6%). 그래서 형식상 존재할 수 없는
        번호(미래 연도, 일련번호 0 등)만 not_found 로 하고, 나머지는 unverifiable 로 둔다.
        `대법원 사법정보공개포털 허위사건번호 확인` 같은 외부 확인은 붙이지 않았다 (후속 과제).
  법령  statutes 테이블이 비어 있어 DB 대조를 못 한다. 제공한 근거 판례의 참조조문 등에 실제로 나온
        조문(in_context)이면 실존으로 보고, 아니면 unverifiable 로 둔다.

in_context 는 파이프라인이 근거 문서와 비교해 raw_citations 에 미리 넣어 준다.
"""

from __future__ import annotations

import re
from datetime import date

import psycopg

from .db import get_dsn

__all__ = ["verify_citations", "grade", "summarize"]

_NORM = re.compile(r"[^0-9가-힣]")
_CASE_PARTS = re.compile(r"^(\d{2,4})([가-힣]{1,3})(\d+)$")
_STATUTE_PARTS = re.compile(r"^(.+?)(제\d+조(?:의\d+)?)(제\d+항)?(제\d+호)?$")

_FIND = """
SELECT case_no_norm,
       regexp_replace(split_part(case_no, ',', 1), '[^0-9가-힣]', '', 'g') AS first_norm,
       case_no, court, decided_at, source_url
FROM cases
WHERE case_no_norm = ANY(%(r)s)
   OR regexp_replace(split_part(case_no, ',', 1), '[^0-9가-힣]', '', 'g') = ANY(%(r)s)
"""


def _norm(s: str) -> str:
    return _NORM.sub("", s or "")


def _impossible(ref_no: str) -> bool:
    """형식상 존재할 수 없는 사건번호인가. 보수적으로만 true 를 낸다."""
    m = _CASE_PARTS.match(_norm(ref_no))
    if not m:
        return False
    year_s, _, serial_s = m.groups()
    year, serial = int(year_s), int(serial_s)
    if serial == 0 or len(serial_s) > 7:
        return True
    if len(year_s) == 4:
        ok = (1948 <= year <= date.today().year) or (4281 <= year <= 4333)    # 단기 연호도 존재했다
        return not ok
    return False


def _lookup_cases(refs: set[str]) -> dict[str, tuple]:
    found: dict[str, tuple] = {}
    if not refs:
        return found
    with psycopg.connect(get_dsn()) as conn, conn.cursor() as cur:
        cur.execute(_FIND, {"r": list(refs)})
        for norm, first, case_no, court, decided_at, url in cur.fetchall():
            row = (case_no, court, decided_at, url)
            found.setdefault(norm, row)
            found.setdefault(first, row)
    return found


def _statute_source(ref_no: str) -> dict:
    m = _STATUTE_PARTS.match(ref_no)
    if not m:
        return {"law_name": ref_no, "article_no": None, "url": None}
    law, article, para, item = m.groups()
    return {"law_name": law, "article_no": article + (para or "") + (item or ""), "url": None}


def verify_citations(raw: list[dict]) -> tuple[list[dict], list[str]]:
    """raw_citations → (검증 결과가 붙은 인용, 추가 flags). DB 오류가 나도 예외를 던지지 않는다."""
    flags: list[str] = []
    refs = {_norm(c["ref_no"]) for c in raw if c.get("ref_type") == "court_case"}
    try:
        found = _lookup_cases(refs)
    except Exception:                                   # 검증이 일부 실패해도 답변은 유효하다 (api.md)
        found, flags = {}, ["gate_partial_failure"]

    out = []
    for c in raw:
        in_context = bool(c.get("in_context", True))
        source = None
        if c.get("ref_type") == "statute":
            verification = "verified_exists" if in_context else "unverifiable"
            if verification == "verified_exists":
                source = _statute_source(c["ref_no"])
        else:
            row = found.get(_norm(c["ref_no"]))
            if row:
                verification = "verified_exists"
                case_no, court, decided_at, url = row
                source = {"case_no": case_no, "court": court,
                          "decided_at": decided_at.isoformat() if decided_at else None, "url": url}
            elif "gate_partial_failure" in flags:
                verification = "unverifiable"
            elif _impossible(c["ref_no"]):
                verification = "not_found"
            else:
                verification = "unverifiable"
        out.append({**c, "in_context": in_context, "verification": verification,
                    "consistency": "not_checked", "consistency_score": None,
                    "claim_text": None, "source": source})
    return out, flags


def grade(c: dict) -> str:
    """verified | partial | contradict | halluc. 프론트 citationGrade.ts 와 같은 우선순위."""
    if c["verification"] == "not_found":
        return "halluc"
    if not c["in_context"]:
        return "contradict"
    if c["verification"] == "verified_exists" and c["consistency"] == "contradiction":
        return "contradict"
    if c["verification"] == "verified_exists" and c["consistency"] == "entailment":
        return "verified"
    return "partial"


_SCORE = {"verified": 1.0, "partial": 0.5, "contradict": 0.25, "halluc": 0.0}


def summarize(citations: list[dict], extra_flags: list[str] | None = None) -> dict:
    """상담 단위 trust_score / trust_band / flags (api.md 의 trust_band 표).
    v1 은 consistency 가 not_checked 라 verified 등급이 나오지 않아 band 가 최대 medium 이다."""
    flags = list(extra_flags or [])
    if not citations:
        return {"trust_score": 0.0, "trust_band": "unverified",
                "flags": ["insufficient_evidence"] + flags}
    grades = [grade(c) for c in citations]
    score = round(sum(_SCORE[g] for g in grades) / len(grades), 2)
    if "halluc" in grades:
        band = "unverified"
    elif "contradict" in grades:
        band = "low"
    elif all(g == "verified" for g in grades):
        band = "high"
    else:
        band = "medium"
    return {"trust_score": score, "trust_band": band, "flags": flags}
