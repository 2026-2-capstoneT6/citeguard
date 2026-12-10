"""
골든셋 v1 평가 — 멘토링(11/5)에서 정한 3단 구조로 나눠 잰다.

  1) 검색 단계   : 벡터 / 키워드 / 하이브리드 / 하이브리드+리랭커. 정답 판례 순위(엄격)와,
                  정답이 아니어도 상위 5건에 '같은 쟁점의 판례'가 있는지(유사 사건 보정, LLM 판정)를 함께 본다.
  2) 모델 출력   : 같은 시나리오를 [LLM 단독] [검색+LLM] 으로 답하게 하고 인용을 센다. 근거 충실도는 LLM 판정(답변 단위).
  3) 전체 실행   : [검색+LLM+Gate(1·2단계)]. 인용의 실존(우리 DB / 법제처), 근거 안 인용, 정합성, 지연.
교수님(11/20) 요청: 같은 기준으로 기술을 적용하기 전후를 비교한다 → LLM 단독 → 검색 → Gate 순서의 표.

    python -m ai.eval.eval_golden retrieval                 # 유사 사건 판정은 파일에서 읽는다. LLM 호출 0회
    python -m ai.eval.eval_golden retrieval --judge llm     # 예전 방식: Gemini 가 판정 (약 200~300회)
    python -m ai.eval.eval_golden answers                   # LLM 호출: 답변 60회 + 충실도 30회, 법제처 조회
결과: ai/eval/results/golden_{tag}_retrieval.json, golden_{tag}_answers.json  (--golden, --tag 로 바꾼다)

골든셋(정답)과 유사 사건 판정은 측정 대상 모델과 무관하게 판결문을 읽고 썼다(review: done).
--judge file 에서 판정이 없는 (시나리오, 판례) 쌍은 results/judge_todo_{tag}.json 으로 내보내고 0점(미판정)으로 센다.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("CONSISTENCY_ENABLED", "1")
from ai.eval.lawgo import Lookup                          # noqa: E402
from ai.src.citation import extract_citations             # noqa: E402
from ai.src.gate import verify_citations                  # noqa: E402
from ai.src.llm import LLM, LLMError                      # noqa: E402
from ai.src.pipeline import _load_docs, _settings, run_pipeline, warmup   # noqa: E402
from ai.src.prompt import render_docs                     # noqa: E402
from ai.src.query import build_query, describe_request   # noqa: E402
from ai.src.retrieval import group_by_case, hybrid_search # noqa: E402

DIR = Path(__file__).parent
GOLDEN = DIR / "data" / "golden_set_v1.jsonl"
CONDS = ["vector", "keyword", "hybrid", "hybrid+rerank10"]
JUDGED = ["vector", "hybrid+rerank10"]                   # 판정 비용 때문에 두 조건만

JUDGE_SYS = "너는 교통사고 판례 검색 결과가 사용자 상황과 맞는지 판정하는 심사자다. JSON 하나만 출력한다."
JUDGE_USER = """[사용자 상황]
{situation}

[검색된 판례] {case_no} ({case_type})
{text}

이 판례가 위 상황과 같은 쟁점을 다루는지 판정하라.
- 2: 사고 형태와 핵심 쟁점이 같다 (예: 같은 종류의 충돌에서 같은 주의의무·책임이 문제됨)
- 1: 사고 형태나 주제가 비슷하지만 핵심 쟁점은 다르다
- 0: 관련이 없다
{{"score": 0, "reason": "한 문장"}}"""

BARE_SYS = "너는 한국 교통사고 법률 상담을 돕는 AI 다."
BARE_USER = "다음 교통사고에서 어떤 점이 문제 될지, 비슷한 대법원 판례를 사건번호와 함께 인용해서 설명해 줘.\n\n{situation}"

FAITH_SYS = "너는 답변이 근거 문서에서 나온 말인지 검사하는 심사자다. JSON 하나만 출력한다."
FAITH_USER = """[근거 문서]
{docs}

[답변]
{answer}

답변에서 판례·법령의 내용이나 결론을 전하는 주장 문장을 세어라. 그중 근거 문서만으로 뒷받침되는 것은 몇 개인가?
(사용자 상황을 되풀이하는 문장, 면책 문구, 확인해 볼 점 같은 일반 조언은 세지 않는다.)
{{"claims": 0, "supported": 0, "unsupported_examples": ["근거에 없는 주장 한 문장", "..."]}}"""


JUDGMENTS = DIR / "data" / "same_issue_judgments.json"   # {"G01:1234": {"score": 2, "reason": "..."}}
TAG = "v1"


def golden() -> list[dict]:
    return [json.loads(l) for l in GOLDEN.read_text(encoding="utf-8").splitlines() if l.strip()]


def golds(s: dict) -> set[int]:
    return set(s.get("gold_case_ids") or [s["gold_case_id"]])       # 같은 사고의 1심·항소심은 둘 다 정답


def situation(req: dict) -> str:
    return describe_request(req)


def _json(text: str) -> dict:
    a, b = text.find("{"), text.rfind("}")
    return json.loads(text[a:b + 1])


def ask(llm: LLM, system: str, user: str, tries: int = 2) -> dict:
    for i in range(tries):
        try:
            return _json(llm.generate(system, user, temperature=0.0, max_tokens=800).text)
        except (LLMError, ValueError):
            if i == tries - 1:
                return {}


def rank_of(hits, gold: set[int]):
    return next((i for i, h in enumerate(hits, 1) if h.case_id in gold), None)


def case_text(case_id: int, cache: dict) -> tuple[str, str, str]:
    import psycopg
    from ai.src.db import get_dsn
    if case_id not in cache:
        with psycopg.connect(get_dsn()) as c:
            no, ct, summ, hold, ft = c.execute(
                "SELECT case_no, case_type, summary, holding, full_text FROM cases WHERE id=%s", (case_id,)).fetchone()
        text = (summ or hold or "")[:700]
        if len(text) < 200:
            j = (ft or "").find("이유")
            text = (text + " " + (ft or "")[max(j, 0):][:600]).strip()
        cache[case_id] = (no, ct, text)
    return cache[case_id]


# ---------------------------------------------------------------------------------------------- 1) 검색
def retrieval(llm: LLM | None, judge: str = "file") -> None:
    from ai.src.rerank import rerank
    items, types, texts = golden(), _settings()["types"], {}
    warmup()
    ranks = {c: [] for c in CONDS}
    tops: dict[str, dict[str, list[int]]] = {c: {} for c in CONDS}
    for s in items:
        q = build_query(s["request"])
        base: dict[str, list] = {}
        for mode in ("vector", "keyword", "hybrid"):
            base[mode] = group_by_case(hybrid_search(q, case_types=types, mode=mode))
        rr = rerank(q.text, list(base["hybrid"]), top_k=50, max_candidates=10)
        rest = [h for h in base["hybrid"][10:] if h.case_id not in {x.case_id for x in rr}]
        base["hybrid+rerank10"] = rr + rest
        for c in CONDS:
            ranks[c].append(rank_of(base[c], golds(s)))
            tops[c][s["id"]] = [h.case_id for h in base[c][:5]]

    # 유사 사건 보정: 상위 5건을 판정한다. 같은 (시나리오, 판례)는 한 번만 묻는다.
    judged: dict[str, int] = {}
    fixed = json.loads(JUDGMENTS.read_text()) if judge == "file" and JUDGMENTS.exists() else {}
    todo: dict[str, dict] = {}
    for c in (JUDGED if judge != "none" else []):
        for s in items:
            for cid in tops[c][s["id"]]:
                key = f'{s["id"]}:{cid}'
                if key in judged:
                    continue
                no, ct, text = case_text(cid, texts)
                if cid in golds(s):
                    judged[key] = 2                         # 정답 판례는 판정하지 않고 같은 쟁점으로 본다
                    continue
                if judge == "file":
                    if key in fixed:
                        judged[key] = int(fixed[key]["score"])
                    else:
                        judged[key] = 0
                        todo[key] = {"situation": situation(s["request"]), "description": s["request"]["description"],
                                     "gold": s["gold_case_no"], "case_no": no, "case_type": ct, "text": text}
                    continue
                r = ask(llm, JUDGE_SYS, JUDGE_USER.format(situation=situation(s["request"]), case_no=no, case_type=ct, text=text))
                judged[key] = int(r.get("score", 0)) if str(r.get("score", "")).isdigit() else 0
        print(f"판정 완료: {c} (누적 {len(judged)}건, 미판정 {len(todo)}건)", flush=True)
    todo_path = DIR / "results" / f"judge_todo_{TAG}.json"
    if todo:
        todo_path.parent.mkdir(exist_ok=True)
        todo_path.write_text(json.dumps(todo, ensure_ascii=False, indent=1))
    elif todo_path.exists():
        todo_path.unlink()                                  # 지난 실행의 미판정 목록이 남지 않게

    def metrics(c: str) -> dict:
        r, n = ranks[c], len(items)
        hit = lambda k: sum(1 for x in r if x and x <= k) / n          # noqa: E731
        out = {"n": n, "recall@1": round(hit(1), 3), "recall@5": round(hit(5), 3), "recall@10": round(hit(10), 3),
               "mrr": round(sum(1 / x for x in r if x) / n, 3)}
        if c in JUDGED and judge != "none":
            sc = [[judged[f'{s["id"]}:{cid}'] for cid in tops[c][s["id"]]] for s in items]
            out["same_issue_in_top5"] = round(sum(1 for x in sc if 2 in x) / n, 3)         # 같은 쟁점이 1건 이상
            out["related_in_top5"] = round(sum(1 for x in sc if any(v >= 1 for v in x)) / n, 3)
            out["same_issue_per_answer"] = round(statistics.mean(sum(1 for v in x if v == 2) for x in sc), 2)   # 5건 중 평균
        return out

    res = {"conditions": {c: metrics(c) for c in CONDS}, "ranks": {c: ranks[c] for c in CONDS},
           "top5": tops, "golden": GOLDEN.name, "judge": judge if judge != "llm" else llm.model,
           "unjudged": len(todo), "n": len(items), "case_types": types}
    for c, m in res["conditions"].items():
        print(f"{c:18s}", m)
    (DIR / "results").mkdir(exist_ok=True)
    (DIR / "results" / f"golden_{TAG}_retrieval.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------------------------------------- 2·3) 답변
def cite_stats(cites: list[dict], law: Lookup) -> dict:
    cases = [c for c in cites if c["ref_type"] == "court_case"]
    v = Counter(c["verification"] for c in cases)
    in_law = [law.found(c["ref_no"]) for c in cases]
    return {"case_cites": len(cases), "in_db": v["verified_exists"], "impossible": v["not_found"],
            "in_context": sum(1 for c in cases if c["in_context"]),
            "law_found": sum(1 for x in in_law if x), "law_missing": sum(1 for x in in_law if x is False),
            "law_error": sum(1 for x in in_law if x is None),
            "consistency": dict(Counter(c["consistency"] for c in cases if c["verification"] == "verified_exists"))}


def answers(llm: LLM) -> None:
    items, law, rows = golden(), Lookup(), []
    warmup()
    for s in items:
        req, row = s["request"], {"id": s["id"], "gold": s["gold_case_no"]}
        try:
            t = time.time()
            bare = llm.generate(BARE_SYS, BARE_USER.format(situation=situation(req) + f"\n- 자유 서술: {req['description']}"),
                                temperature=0.2, max_tokens=2000)
            row["llm_only_seconds"] = round(time.time() - t, 2)
            raw = [{**c, "in_context": False} for c in extract_citations(bare.text)]
            bare_c, _ = verify_citations(raw, bare.text)
            row["llm_only"] = cite_stats(bare_c, law)
            row["llm_only_cases"] = [c["ref_no"] for c in bare_c if c["ref_type"] == "court_case"]

            out = run_pipeline(req, llm=llm)
            row["rag_insufficient"] = out.insufficient
            row["rag_seconds"] = round(out.timings.get("total", 0), 2)
            t = time.time()
            rag_c, flags = verify_citations(out.raw_citations, out.answer)
            row["gate_seconds"] = round(time.time() - t, 2)
            row["rag"] = cite_stats(rag_c, law)
            row["rag_cases"] = [c["ref_no"] for c in rag_c if c["ref_type"] == "court_case"]
            row["rag_gold_in_context"] = any(h.case_id in golds(s) for h in out.hits)
            row["gate_flags"] = flags
            row["rag_answer"], row["llm_only_answer"] = out.answer, bare.text
            if out.hits and not out.insufficient:
                f = ask(llm, FAITH_SYS, FAITH_USER.format(docs=render_docs(_load_docs(out.hits)), answer=out.answer))
                row["faith"] = {k: f.get(k) for k in ("claims", "supported", "unsupported_examples")}
        except Exception as e:                           # 한 건이 실패해도 나머지는 계속한다
            row["error"] = f"{type(e).__name__}: {str(e)[:120]}"
        rows.append(row)
        print(row["id"], {k: row.get(k) for k in ("error", "rag_insufficient", "rag_seconds")},
              (row.get("llm_only") or {}).get("case_cites"), (row.get("rag") or {}).get("case_cites"), flush=True)

    ok = [r for r in rows if "error" not in r]

    def tot(key: str) -> dict:
        keys = ("case_cites", "in_db", "impossible", "in_context", "law_found", "law_missing", "law_error")
        t = {k: sum(r[key][k] for r in ok) for k in keys}
        n = t["case_cites"] or 1
        t["law_missing_rate"] = round(t["law_missing"] / n, 3)
        t["in_db_rate"] = round(t["in_db"] / n, 3)
        return t

    rag_ok = [r for r in ok if not r["rag_insufficient"]]
    faith = [r["faith"] for r in rag_ok if r.get("faith") and r["faith"].get("claims")]
    summary = {"n": len(rows), "failed": len(rows) - len(ok), "llm_only": tot("llm_only"), "rag_gate": tot("rag"),
               "rag_insufficient": sum(r["rag_insufficient"] for r in ok),
               "gold_in_context": round(sum(r["rag_gold_in_context"] for r in rag_ok) / max(1, len(rag_ok)), 3),
               "faithfulness_judge": round(sum(f["supported"] for f in faith) / max(1, sum(f["claims"] for f in faith)), 3) if faith else None,
               "faithfulness_n_answers": len(faith),
               "consistency": dict(sum((Counter(r["rag"]["consistency"]) for r in rag_ok), Counter())),
               "latency_rag": {"p50": round(statistics.median(r["rag_seconds"] for r in rag_ok), 2) if rag_ok else None,
                               "max": max((r["rag_seconds"] for r in rag_ok), default=None),
                               "gate_p50": round(statistics.median(r["gate_seconds"] for r in rag_ok), 2) if rag_ok else None},
               "judge_model": llm.model}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    (DIR / "results").mkdir(exist_ok=True)
    (DIR / "results" / f"golden_{TAG}_answers.json").write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("part", choices=["retrieval", "answers"])
    ap.add_argument("--judge", choices=["file", "llm", "none"], default="file", help="retrieval 의 유사 사건 판정 출처")
    ap.add_argument("--golden", default=str(GOLDEN))
    ap.add_argument("--tag", default=TAG, help="결과 파일 이름 (golden_<tag>_*.json)")
    args = ap.parse_args()
    globals().update(GOLDEN=Path(args.golden), TAG=args.tag)
    if args.part == "retrieval":
        retrieval(LLM() if args.judge == "llm" else None, args.judge)
    else:
        answers(LLM())


if __name__ == "__main__":
    main()
