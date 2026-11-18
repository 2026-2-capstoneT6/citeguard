"""
검색 비교 (예비): 시나리오의 원래 판례(gold)가 몇 위에 나오는가. LLM 호출 없음.

조건: 벡터만 / 키워드만 / 하이브리드(RRF) / 하이브리드·벡터 + 리랭커(후보 N개).
순위는 판례 단위(group_by_case)로 센다. 정답이 1건뿐이라 다른 관련 판례가 나와도 틀린 것으로 센다(보수적).

    python -m ai.eval.eval_retrieval                  # ai/eval/results/retrieval_v0.json
    python -m ai.eval.eval_retrieval --cands 10 30
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src.pipeline import warmup                   # noqa: E402
from ai.src.query import build_query                 # noqa: E402
from ai.src.rerank import rerank                     # noqa: E402
from ai.src.retrieval import group_by_case, hybrid_search   # noqa: E402

DATA = Path(__file__).parent / "data" / "scenarios_v0.json"
OUT = Path(__file__).parent / "results" / "retrieval_v0.json"
TYPES = ["민사"]


def _rank(hits, gold: int) -> int | None:
    for i, h in enumerate(hits, 1):
        if h.case_id == gold:
            return i
    return None


def _metrics(ranks: list[int | None]) -> dict:
    n = len(ranks)
    hit = lambda k: sum(1 for r in ranks if r and r <= k) / n        # noqa: E731
    return {"n": n, "recall@1": round(hit(1), 3), "recall@5": round(hit(5), 3),
            "recall@10": round(hit(10), 3),
            "mrr": round(sum(1 / r for r in ranks if r) / n, 3)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", type=int, nargs="+", default=[10, 30], help="리랭커 후보 수")
    ap.add_argument("--exclude", nargs="*", default=[], help="뺄 시나리오 id (예: S05 S15)")
    args = ap.parse_args()

    items = [s for s in json.loads(DATA.read_text()) if s["id"] not in args.exclude]
    conds = (["vector", "keyword", "hybrid"] + [f"hybrid+rerank{c}" for c in args.cands]
             + [f"vector+rerank{c}" for c in args.cands])
    ranks = {c: [] for c in conds}
    secs = {c: [] for c in conds}
    rows = []

    warmup()                                          # 모델 로딩 시간이 첫 시나리오에 섞이지 않게
    for s in items:
        q, gold, row, base = build_query(s["request"]), s["gold_case_id"], {"id": s["id"]}, {}
        for mode in ("vector", "keyword", "hybrid"):
            t = time.time()
            hits = group_by_case(hybrid_search(q, case_types=TYPES, mode=mode))
            secs[mode].append(time.time() - t)
            ranks[mode].append(_rank(hits, gold))
            row[mode] = ranks[mode][-1]
            base[mode] = hits
        for src, c in [(m, c) for m in ("hybrid", "vector") for c in args.cands]:
            name = f"{src}+rerank{c}"
            t = time.time()
            rr = rerank(q.text, list(base[src]), top_k=50, max_candidates=c)
            rest = [h for h in base[src][c:] if h.case_id not in {x.case_id for x in rr}]   # 후보 밖은 원래 순서
            secs[name].append(time.time() - t)
            ranks[name].append(_rank(rr + rest, gold))
            row[name] = ranks[name][-1]
        rows.append(row)
        print(s["id"], {k: v for k, v in row.items() if k != "id"})

    summary = {c: {**_metrics(ranks[c]),
                   "median_ms": round(statistics.median(secs[c]) * 1000)} for c in conds}
    print()
    for c, m in summary.items():
        print(f"{c:18s} R@1 {m['recall@1']:.2f}  R@5 {m['recall@5']:.2f}  R@10 {m['recall@10']:.2f}  "
              f"MRR {m['mrr']:.3f}  {m['median_ms']}ms")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"scenarios": str(DATA.name), "excluded": args.exclude,
                               "summary": summary, "rows": rows}, ensure_ascii=False, indent=2))
    print(f"→ {OUT}")


if __name__ == "__main__":
    main()
