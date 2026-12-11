"""
검증 픽스처(ai/eval/data/citation_fixtures.json)로 Citation Gate 를 잰다. LLM 호출 없음.

  1단계(실존): 문장에서 사건번호를 뽑아 실존 판정이 기대와 같은가 (real → verified_exists, fake → verified_exists 가 아니어야,
              impossible → not_found)
  2단계(정합성): 판결요지에서 만든 (원래 뜻 / 뒤집은 뜻) 문장을 판례와 비교한 판정. NLI 만 쓸 때와
              NLI + LLM 재판정(불확실한 것만)을 같은 문장으로 비교한다. 화면에 내보내는 판정 기준(NLI 의 모순은 neutral 로 낮춤).

    python -m ai.eval.eval_fixtures           # ai/eval/results/fixtures_v2_nli.json
"""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src import consistency as C                       # noqa: E402
from ai.src.citation import extract_citations             # noqa: E402
from ai.src.db import get_dsn                             # noqa: E402
from ai.src.gate import verify_citations                  # noqa: E402

DIR = Path(__file__).parent
FX = DIR / "data" / "citation_fixtures.json"
OUT = DIR / "results" / "fixtures_v2_nli.json"


def stage1(items: list[dict]) -> dict:
    by, rows = {}, []
    for f in items:
        cases = [c for c in extract_citations(f["text"]) if c["ref_type"] == "court_case"]
        got = verify_citations(cases)[0][0]["verification"] if cases else None
        ok = (got not in (None, "verified_exists")) if f["expect_stage1"] == "not_verified" else got == f["expect_stage1"]
        by.setdefault(f["kind"], []).append(ok)
        rows.append({"id": f["id"], "kind": f["kind"], "got": got, "ok": ok})
    s = {k: {"n": len(v), "correct": sum(v), "acc": round(sum(v) / len(v), 3)} for k, v in by.items()}
    allv = [x for v in by.values() for x in v]
    s["all"] = {"n": len(allv), "correct": sum(allv), "acc": round(sum(allv) / len(allv), 3)}
    return {"summary": s, "rows": rows}


def stage2(pairs: list[dict], llm_judge: bool, llm_min: str = "0.97") -> dict:
    """llm_judge=False: NLI 만. True: NLI 가 확신하지 못한 것만 LLM 이 다시 판정(CONSISTENCY_LLM=1)."""
    os.environ["CONSISTENCY_LLM"] = "1" if llm_judge else "0"
    os.environ["CONSISTENCY_LLM_MIN"] = llm_min
    rows, llm_calls, llm_failed = [], 0, 0
    with psycopg.connect(get_dsn()) as conn:
        for p in pairs:
            for kind, claim, gold in (("faithful", p["faithful"], p["expect_faithful"]),
                                      ("distorted", p["distorted"], p["expect_distorted"])):
                prem = C._premises(conn, p["case_id"], claim)
                if not prem:
                    rows.append({"id": p["id"], "kind": kind, "gold": gold, "model": "not_checked", "shown": "not_checked"})
                    continue
                r = C.judge_claim(claim, prem)
                llm_calls += r["judged_by"] == "llm"
                llm_failed += r["judged_by"] == "nli_llm_failed"
                rows.append({"id": p["id"], "kind": kind, "type": p.get("type"), "gold": gold, "model": r["model_verdict"], "shown": r["consistency"],
                             "judged_by": r["judged_by"], "nli": r["nli_verdict"], "score": r["consistency_score"]})

    def rate(kind: str, field: str, test) -> dict:
        r = [x for x in rows if x["kind"] == kind]
        n = sum(1 for x in r if test(x[field]))
        return {"n": len(r), "k": n, "rate": round(n / len(r), 3)}
    s = {
        "faithful_shown_verified": rate("faithful", "shown", lambda v: v == "entailment"),           # 맞는 인용이 초록이 되는 비율
        "faithful_shown_contradiction": rate("faithful", "shown", lambda v: v == "contradiction"),   # 맞는 인용에 왜곡 경고가 뜬 비율(오경보)
        "distorted_shown_contradiction": rate("distorted", "shown", lambda v: v == "contradiction"), # 왜곡에 경고가 뜬 비율
        "distorted_not_verified": rate("distorted", "shown", lambda v: v != "entailment"),           # 왜곡이 초록이 안 된 비율
        "distorted_passed_as_verified": rate("distorted", "shown", lambda v: v == "entailment"),     # 왜곡이 초록으로 통과(위험)
    }
    pair_ok = sum(1 for p in pairs
                  if {x["kind"]: x["shown"] for x in rows if x["id"] == p["id"]} == {"faithful": "entailment", "distorted": "contradiction"})
    s["pair_exact"] = {"n": len(pairs), "k": pair_ok, "rate": round(pair_ok / len(pairs), 3)}
    types = sorted({p.get("type") for p in pairs if p.get("type")})
    if types:                                               # 왜곡 방식별: 경고가 뜬 수 / 초록으로 통과한 수
        s["distorted_by_type"] = {t: {"n": sum(1 for x in rows if x["kind"] == "distorted" and x["type"] == t),
                                      "contradiction": sum(1 for x in rows if x["kind"] == "distorted" and x["type"] == t and x["shown"] == "contradiction"),
                                      "passed": sum(1 for x in rows if x["kind"] == "distorted" and x["type"] == t and x["shown"] == "entailment")}
                                  for t in types}
    s["llm_calls"] = llm_calls
    s["llm_failed"] = llm_failed                            # 0 이 아니면 이 결과는 LLM 장애가 섞여 믿을 수 없다
    return {"summary": s, "rows": rows}


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--nli-only", action="store_true", help="LLM 재판정 조건을 건너뛴다 (LLM 호출 0회)")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    d = json.loads(FX.read_text())
    out = {"fixtures": d["version"], "stage1": stage1(d["stage1"]), "model": C.MODEL, "stage2_nli": stage2(d["stage2"], False)}
    if not args.nli_only:
        out["stage2_nli_llm"] = stage2(d["stage2"], True)
        out["stage2_llm_always"] = stage2(d["stage2"], True, "1.01")     # NLI 확신도와 무관하게 전부 LLM 이 판정
    print("1단계", json.dumps(out["stage1"]["summary"], ensure_ascii=False))
    for k in ("stage2_nli", "stage2_nli_llm", "stage2_llm_always"):
        if k in out:
            print(k, {a: (f'{b["k"]}/{b["n"]}' if isinstance(b, dict) and "k" in b else b) for a, b in out[k]["summary"].items()})
    o = Path(args.out)
    o.parent.mkdir(exist_ok=True)
    o.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("→", o)


if __name__ == "__main__":
    main()
