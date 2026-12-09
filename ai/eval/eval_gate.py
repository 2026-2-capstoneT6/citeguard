"""
Citation Gate 1단계 판별 (예비): 문장 속 사건번호를 뽑아 실존 판정을 맞게 내는가. LLM 호출 없음.

픽스처 세 종류
  real        코퍼스의 실제 판례 번호를 여러 표기로 쓴 문장       → verified_exists 여야 한다
  fake        실제 번호의 일련번호를 바꿔 코퍼스에 없게 만든 번호 → verified_exists 이면 안 된다
              (v1 은 코퍼스 밖 번호를 unverifiable 로 둔다. 실제로 없는 번호인지는 외부 대조가 필요하다)
  impossible  미래 연도·일련번호 0 등 존재할 수 없는 번호       → not_found 여야 한다

    python -m ai.eval.eval_gate                       # ai/eval/results/gate_v0.json
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src.citation import extract_citations        # noqa: E402
from ai.src.db import get_dsn                        # noqa: E402
from ai.src.gate import verify_citations             # noqa: E402

OUT = Path(__file__).parent / "results" / "gate_v0.json"
_PARTS = re.compile(r"^(\d{2,4})([가-힣]{1,3})(\d+)$")

# 답변·판결문에서 실제로 보이는 표기들
_FORMATS = [
    "{court} {date} 선고 {no} 판결에 따르면 과실이 인정된다.",
    "관련 판례로 {no} 판결이 있다.",
    "({court} {iso} 선고 {no} 판결 참조)",
    "{spaced} 사건에서 법원은 이렇게 보았다.",
    "{court} {no4} 판결의 취지와 같다.",
]


def _date(d) -> tuple[str, str]:
    return (f"{d.year}. {d.month}. {d.day}." if d else "", d.isoformat() if d else "")


def build(n: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    with psycopg.connect(get_dsn()) as conn:
        rows = conn.execute("SELECT case_no, court, decided_at FROM cases WHERE case_no !~ ','"
                            " AND case_type = '민사' ORDER BY id").fetchall()
        known = {r[0] for r in conn.execute("SELECT case_no_norm FROM cases")}
    rows = [r for r in rows if _PARTS.match(re.sub(r"[^0-9가-힣]", "", r[0]))]
    rng.shuffle(rows)
    fx = []

    for i, (no, court, d) in enumerate(rows[:n]):
        y, code, serial = _PARTS.match(re.sub(r"[^0-9가-힣]", "", no)).groups()
        date, iso = _date(d)
        no4 = (f"19{y}" if len(y) == 2 else y) + code + serial          # 1999년 이전도 네 자리로 써 본다
        text = _FORMATS[i % len(_FORMATS)].format(court=court or "대법원", date=date, iso=iso, no=no,
                                                  spaced=f"{y} {code} {serial}", no4=no4)
        fx.append({"kind": "real", "expect": "verified_exists", "ref": no, "text": text})

    for no, court, _ in rows[n:]:
        if len([f for f in fx if f["kind"] == "fake"]) == n:
            break
        y, code, serial = _PARTS.match(re.sub(r"[^0-9가-힣]", "", no)).groups()
        fake = f"{y}{code}{int(serial) + rng.randint(1, 97)}"
        if fake in known:
            continue
        fx.append({"kind": "fake", "expect": "not_verified", "ref": fake,
                   "text": f"{court or '대법원'} {fake} 판결에서도 같은 판단을 했다."})

    impossible = ["2031다12345", "2045다카3021", "2019다0", "1932다1234", "2020다123456789",
                  "2099가합5555", "2028도1234", "2016다00", "1890나1234", "2033두9876"]
    for no in impossible[:max(1, n // 2)]:
        fx.append({"kind": "impossible", "expect": "not_found", "ref": no,
                   "text": f"대법원 {no} 판결을 참고할 수 있다."})
    return fx


def _ok(expect: str, got: str | None) -> bool:
    if expect == "not_verified":
        return got is not None and got != "verified_exists"
    return got == expect


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=11)
    args = ap.parse_args()

    fx, by = build(args.n, args.seed), {}
    for f in fx:
        cases = [c for c in extract_citations(f["text"]) if c["ref_type"] == "court_case"]
        got = verify_citations(cases)[0][0]["verification"] if cases else None
        f.update(extracted=cases[0]["ref_no"] if cases else None, got=got, ok=_ok(f["expect"], got))
        by.setdefault(f["kind"], []).append(f["ok"])
        if not f["ok"]:
            print("  ✗", f["kind"], f["ref"], "→", got, "|", f["text"])

    summary = {k: {"n": len(v), "correct": sum(v), "accuracy": round(sum(v) / len(v), 3)} for k, v in by.items()}
    allv = [x for v in by.values() for x in v]
    summary["all"] = {"n": len(allv), "correct": sum(allv), "accuracy": round(sum(allv) / len(allv), 3)}
    for k, m in summary.items():
        print(f"{k:10s} {m['correct']}/{m['n']}  {m['accuracy']:.3f}")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"summary": summary, "fixtures": fx}, ensure_ascii=False, indent=2, default=str))
    print(f"→ {OUT}")


if __name__ == "__main__":
    main()
