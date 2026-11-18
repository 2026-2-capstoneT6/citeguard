"""
인용 판례의 실존 여부를 법제처 판례 API(사건번호 검색)로 확인한다. eval_citations 결과에 붙인다.

법제처 판례 DB에 없다고 해서 존재하지 않는 판례라고 단정할 수는 없다(공개되지 않은 판결도 있다).
그래서 '법제처 확인'과 '법제처에 없음'으로만 나눈다. OC 는 .env 의 LAW_OC 를 쓰고 출력하지 않는다.

    python -m ai.eval.check_existence                 # ai/eval/results/citations_v0.json 갱신
    python -m ai.eval.check_existence --coverage      # 대조군: 실존이 확실한 판례 30건의 법제처 검색률
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src.citation import extract_case_numbers     # noqa: E402
from ai.src.db import get_dsn                        # noqa: E402

RESULT = Path(__file__).parent / "results" / "citations_v0.json"
COVERAGE = Path(__file__).parent / "results" / "law_go_kr_coverage_v0.json"
URL = "http://www.law.go.kr/DRF/lawSearch.do"


def lookup(client: httpx.Client, oc: str, case_no: str, tries: int = 3) -> list[dict] | None:
    """찾은 판례 목록. 응답을 끝내 못 받으면 None (확인 실패)."""
    for i in range(tries):
        try:
            r = client.get(URL, params={"OC": oc, "target": "prec", "type": "JSON", "nb": case_no})
            break
        except httpx.TransportError:
            if i == tries - 1:
                return None
            time.sleep(2)
    try:
        d = r.json()
    except ValueError:
        raise RuntimeError(f"법제처 응답이 JSON 이 아니다 (HTTP {r.status_code}). OC·IP 등록을 확인할 것.") from None
    inner = next(iter(d.values())) if len(d) == 1 else d
    items = inner.get("prec") or []
    items = [items] if isinstance(items, dict) else items
    return [{"case_no": i.get("사건번호"), "court": i.get("법원명"), "date": i.get("선고일자"),
             "title": i.get("사건명")} for i in items]


def coverage(oc: str, n: int = 30, seed: int = 3) -> None:
    """법제처가 실존 판례를 얼마나 찾아 주는지. 코퍼스 판결문이 인용한(그래서 실존이 확실한) 판례 중
    코퍼스 밖의 것을 뽑아 조회한다. LLM 인용의 '법제처에 없음' 비율을 해석하는 기준선이다."""
    import psycopg
    with psycopg.connect(get_dsn()) as conn:
        texts = conn.execute("SELECT referenced_cases FROM cases WHERE referenced_cases IS NOT NULL").fetchall()
        known = {r[0] for r in conn.execute("SELECT case_no_norm FROM cases")}
    pool = sorted({c["ref_no"] for (t,) in texts for c in extract_case_numbers(t)} - known)
    pool = [p for p in pool if "다" in p or "도" in p]          # LLM 이 인용한 것과 같은 종류(민사·형사)
    sample = random.Random(seed).sample(pool, n)
    res = {}
    with httpx.Client(timeout=30) as client:
        for ref in sample:
            res[ref] = lookup(client, oc, ref)
            time.sleep(0.2)
    found = sum(1 for v in res.values() if v)
    missing = [k for k, v in res.items() if v == []]
    print(f"실존 판례 {n}건 중 법제처 검색됨 {found}건, 없음 {missing}")
    COVERAGE.write_text(json.dumps({"sample": sample, "found": found, "missing": missing},
                                   ensure_ascii=False, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--coverage", action="store_true")
    args = ap.parse_args()
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    oc = os.environ.get("LAW_OC", "")
    if not oc:
        sys.exit("LAW_OC 가 .env 에 없다.")
    if args.coverage:
        return coverage(oc)
    d = json.loads(RESULT.read_text())
    refs = sorted({c for r in d["rows"] for k in ("bare_cases", "citeguard_cases") for c in r[k]})

    found: dict[str, list[dict] | None] = {}
    with httpx.Client(timeout=30) as client:
        for ref in refs:
            found[ref] = lookup(client, oc, ref)
            print(f"  {ref:16s} {'확인 실패' if found[ref] is None else len(found[ref])}", flush=True)
            time.sleep(0.2)                                  # 공공 API 라 천천히

    for key in ("bare", "citeguard"):
        cites = [c for r in d["rows"] for c in r[f"{key}_cases"]]
        hit = [c for c in cites if found[c]]
        err = [c for c in cites if found[c] is None]
        miss = [c for c in cites if found[c] == []]
        d["summary"][key].update(law_go_kr_found=len(hit), law_go_kr_missing=sorted(set(miss)),
                                 law_go_kr_error=sorted(set(err)))
        print(f"{key:9s} 판례 인용 {len(cites)}건 중 법제처 확인 {len(hit)}건, 없음 {len(miss)}건, "
              f"확인 실패 {len(err)}건  없음: {sorted(set(miss))}")
    d["law_go_kr"] = found
    RESULT.write_text(json.dumps(d, ensure_ascii=False, indent=2))
    print(f"→ {RESULT}")


if __name__ == "__main__":
    main()
