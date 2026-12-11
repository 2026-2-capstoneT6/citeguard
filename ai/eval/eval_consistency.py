"""
Citation Gate 2단계(정합성) 예비 점검. 저장된 CiteGuard 답변에 Gate 를 2단계까지 돌리고,
사람이 판정을 붙일 수 있는 표(TSV)를 만든다. LLM 호출 없음 (로컬 NLI 모델만 씀).

    python -m ai.eval.eval_consistency ai/eval/results/citations_v0.json
      → ai/eval/results/consistency_v0.json, consistency_v0_label.tsv

TSV 의 human 칸에 entailment / neutral / contradiction 을 적어 넣으면 --score 로 일치율을 낸다.
    python -m ai.eval.eval_consistency --score ai/eval/results/consistency_v0_label.tsv
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ["CONSISTENCY_ENABLED"] = "1"
from ai.src.citation import extract_citations       # noqa: E402
from ai.src.consistency import MODEL, check          # noqa: E402
from ai.src.gate import _lookup_cases, _norm         # noqa: E402

OUT = Path(__file__).parent / "results" / "consistency_v0.json"
TSV = Path(__file__).parent / "results" / "consistency_v0_label.tsv"


def run(src: Path) -> None:
    rows = json.loads(src.read_text())["rows"]
    out, t0 = [], time.time()
    for r in rows:
        answer = r["citeguard_answer"]
        cites = [c for c in extract_citations(answer) if c["ref_type"] == "court_case"]
        found = _lookup_cases({_norm(c["ref_no"]) for c in cites})
        items = [(c, found[_norm(c["ref_no"])]) for c in cites if _norm(c["ref_no"]) in found]
        res = check(answer, [{"case_id": row[4], "char_offset": c["char_offset"], "raw": c["raw"]}
                             for c, row in items])
        for (c, row), x in zip(items, res):
            out.append({"id": r["id"], "case_no": row[0], **x})
    secs = time.time() - t0

    shown = Counter(x["consistency"] for x in out)
    model = Counter(x["model_verdict"] for x in out)
    summary = {"model": MODEL, "n": len(out), "shown": dict(shown), "model_verdict": dict(model),
               "seconds": round(secs, 1), "seconds_per_citation": round(secs / max(1, len(out)), 2)}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"source": src.name, "summary": summary, "rows": out}, ensure_ascii=False, indent=2))
    with TSV.open("w", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["id", "case_no", "model_verdict", "score", "premise_source", "claim_text", "human"])
        for x in out:
            w.writerow([x["id"], x["case_no"], x["model_verdict"], x["consistency_score"],
                        x["premise_source"], x["claim_text"], ""])
    print(f"→ {OUT}\n→ {TSV}  (human 칸을 채운 뒤 --score)")


def score(tsv: Path) -> None:
    rows = [r for r in csv.DictReader(tsv.open(), delimiter="\t") if r["human"].strip()]
    if not rows:
        sys.exit("human 칸이 비어 있다.")
    hit = sum(r["model_verdict"] == r["human"].strip() for r in rows)
    print(f"사람 판정과 일치: {hit}/{len(rows)} = {hit / len(rows):.3f}")
    print("혼동 (모델 → 사람):", dict(Counter((r["model_verdict"], r["human"].strip()) for r in rows)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", nargs="?", type=Path)
    ap.add_argument("--score", type=Path)
    args = ap.parse_args()
    if args.score:
        return score(args.score)
    if not args.src:
        sys.exit("저장된 인용 비교 결과(citations_v0.json) 경로를 줄 것")
    run(args.src)


if __name__ == "__main__":
    main()
