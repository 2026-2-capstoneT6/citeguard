"""
인용 비교 (예비): 같은 시나리오를 ① LLM 단독 ② CiteGuard(RAG + Gate)로 답하게 하고 인용을 센다.
LLM 을 시나리오당 2회 호출한다 (실제 비용 발생). 순서대로 하나씩 호출하므로 서버 부하는 없다.

세는 것 (판례 인용 기준)
  corpus      코퍼스(DB)에서 확인된 인용
  impossible  형식상 존재할 수 없는 번호 (Gate not_found)
  unverified  코퍼스 밖이라 확인 불가. 실제로 없는 판례인지는 법제처 API 대조가 필요하다(LAW_OC, 후속).
  in_context  ② 에서 제공한 근거 문서 안의 판례를 인용한 것. 밖이면 Gate 가 '근거 밖' 으로 표시한다.
②의 지연(첫 토큰·전체)은 stream_pipeline 의 실측값이다.

    python -m ai.eval.eval_citations                 # ai/eval/results/citations_v0.json
    python -m ai.eval.eval_citations --rescore       # 저장된 답변으로 인용만 다시 센다 (LLM 호출 없음)
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src.citation import extract_citations        # noqa: E402
from ai.src.gate import grade, verify_citations      # noqa: E402
from ai.src.llm import LLM, LLMError                 # noqa: E402
from ai.src.pipeline import stream_pipeline, warmup  # noqa: E402
from ai.src.query import describe_request            # noqa: E402

DATA = Path(__file__).parent / "data" / "scenarios_v0.json"
OUT = Path(__file__).parent / "results" / "citations_v0.json"

# 일반 사용자가 범용 챗봇에 묻는 방식. 판례 번호를 달라고 명시한다(서비스가 해결하려는 상황).
BARE_SYSTEM = "너는 한국 교통사고 법률 상담을 돕는 AI 다."
BARE_USER = """다음 교통사고에서 과실 책임이 어떻게 판단될지, 비슷한 대법원 판례를 사건번호와 함께 인용해서 설명해 줘.

{situation}"""


def _count(cites: list[dict]) -> dict:
    cases = [c for c in cites if c["ref_type"] == "court_case"]
    v = [c["verification"] for c in cases]
    return {"case_cites": len(cases),
            "corpus": v.count("verified_exists"), "impossible": v.count("not_found"),
            "unverified": v.count("unverifiable"),
            "in_context": sum(1 for c in cases if c["in_context"]),
            "statute_cites": len(cites) - len(cases),
            "grades": [grade(c) for c in cases]}


def _total(rows: list[dict], key: str) -> dict:
    keys = ("case_cites", "corpus", "impossible", "unverified", "in_context", "statute_cites")
    t = {k: sum(r[key][k] for r in rows) for k in keys}
    n = t["case_cites"] or 1
    t["corpus_rate"] = round(t["corpus"] / n, 3)
    t["unverified_rate"] = round((t["unverified"] + t["impossible"]) / n, 3)
    t["in_context_rate"] = round(t["in_context"] / n, 3)
    t["answers_without_case_cite"] = sum(1 for r in rows if r[key]["case_cites"] == 0)
    return t


def _pct(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, round(p * (len(xs) - 1)))]


def _run_both(llm: LLM, req: dict, tries: int = 2):
    """① LLM 단독과 ② CiteGuard 를 한 번씩. 연결 실패(타임아웃 등)는 한 번 더 시도한다."""
    for i in range(tries):
        try:
            # ① LLM 단독: 근거 문서가 없으므로 모든 인용이 '근거 밖'이다
            t = time.time()
            bare = llm.generate(BARE_SYSTEM, BARE_USER.format(situation=describe_request(req)),
                                temperature=0.2, max_tokens=2000)
            bare_s = time.time() - t
            # ② CiteGuard
            final = None
            for kind, val in stream_pipeline(req, llm=llm):
                if kind == "final":
                    final = val
            return bare, bare_s, final
        except LLMError:
            if i == tries - 1:
                raise


def rescore() -> None:
    """저장된 답변 원문으로 인용 추출·검증만 다시 한다. ②의 근거 안 여부는 원래 결과를 쓴다(근거 문서는 저장 안 함)."""
    d = json.loads(OUT.read_text())
    for r in d["rows"]:
        bare = [{**c, "in_context": False} for c in extract_citations(r["bare_answer"])]
        bare_cites, _ = verify_citations(bare)
        r["bare"] = _count(bare_cites)
        r["bare_cases"] = [c["ref_no"] for c in bare_cites if c["ref_type"] == "court_case"]
    d["summary"]["bare"] = _total(d["rows"], "bare")
    OUT.write_text(json.dumps(d, ensure_ascii=False, indent=2))
    print(json.dumps(d["summary"]["bare"], ensure_ascii=False, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exclude", nargs="*", default=[])
    ap.add_argument("--rescore", action="store_true", help="추출기·Gate 수정 후 저장된 답변으로 다시 센다")
    args = ap.parse_args()
    if args.rescore:
        return rescore()

    items = [s for s in json.loads(DATA.read_text()) if s["id"] not in args.exclude]
    llm, rows, failed = LLM(), [], []
    warmup()
    for s in items:
        req = s["request"]
        try:
            bare, bare_s, final = _run_both(llm, req)
        except LLMError as e:
            print(f"{s['id']}  실패 ({e}) → 건너뜀")
            failed.append(s["id"])
            continue
        raw = [{**c, "in_context": False} for c in extract_citations(bare.text)]
        bare_cites, _ = verify_citations(raw)
        cg_cites, _ = verify_citations(final.raw_citations)

        row = {"id": s["id"], "bare": _count(bare_cites), "citeguard": _count(cg_cites),
               "citeguard_insufficient": final.insufficient,
               "bare_cases": [c["ref_no"] for c in bare_cites if c["ref_type"] == "court_case"],
               "citeguard_cases": [c["ref_no"] for c in cg_cites if c["ref_type"] == "court_case"],
               "latency": {"bare_total": round(bare_s, 2),
                           "first_token": round(final.timings.get("first_token", 0), 2),
                           "total": round(final.timings.get("total", 0), 2)},
               "bare_answer": bare.text, "citeguard_answer": final.answer}
        rows.append(row)
        b, c = row["bare"], row["citeguard"]
        print(f"{s['id']}  LLM단독 판례 {b['case_cites']}(DB {b['corpus']})  "
              f"CiteGuard 판례 {c['case_cites']}(근거 안 {c['in_context']}, DB {c['corpus']})  "
              f"첫토큰 {row['latency']['first_token']}s 전체 {row['latency']['total']}s")

    ft = [r["latency"]["first_token"] for r in rows if not r["citeguard_insufficient"]]
    tot = [r["latency"]["total"] for r in rows if not r["citeguard_insufficient"]]
    summary = {"bare": _total(rows, "bare"), "citeguard": _total(rows, "citeguard"),
               "citeguard_insufficient": sum(r["citeguard_insufficient"] for r in rows),
               "failed": failed,
               "latency": {"n": len(ft), "first_token_p50": round(statistics.median(ft), 2),
                           "first_token_p95": round(_pct(ft, 0.95), 2),
                           "total_p50": round(statistics.median(tot), 2),
                           "total_p95": round(_pct(tot, 0.95), 2)},
               "model": llm.model}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"scenarios": DATA.name, "excluded": args.exclude,
                               "summary": summary, "rows": rows}, ensure_ascii=False, indent=2))
    print(f"→ {OUT}")


if __name__ == "__main__":
    main()
