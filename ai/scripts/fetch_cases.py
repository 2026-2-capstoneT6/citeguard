"""
Phase 1: 판례 데이터 확보 검증 스크립트.

목적은 "수집"이 아니라 "확인"이다.
법제처 국가법령정보 공동활용 API가 교통사고 판례를 실제로 내려주는지,
그리고 어떤 필드가 들어 있는지(특히 판결요지·전문)를 눈으로 보기 위한 것.
이 결과로 설계 결정 D-B(full_text 확보 가능 여부)를 확정한다.

의존성 없음. 표준 라이브러리만 쓴다.

실행:
    export LAW_OC=<본인 OC>
    python ai/scripts/fetch_cases.py
    python ai/scripts/fetch_cases.py --query 과실비율 --display 50
"""

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

BASE_LIST = "http://www.law.go.kr/DRF/lawSearch.do"
BASE_BODY = "http://www.law.go.kr/DRF/lawService.do"
OUT_DIR = Path("data/raw")


def call(url: str, params: dict) -> dict:
    """API를 호출해 JSON으로 파싱한다. 실패하면 원문을 보여주고 종료."""
    qs = urllib.parse.urlencode(params, encoding="utf-8")
    full = f"{url}?{qs}"
    print(f"  → {full}")
    with urllib.request.urlopen(full, timeout=30) as res:
        raw = res.read().decode("utf-8", errors="replace")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # OC가 틀리면 JSON 대신 HTML 에러 페이지가 온다.
        print("\n[실패] JSON이 아닌 응답을 받았다. 앞부분:\n")
        print(raw[:500])
        sys.exit(1)


def unwrap(data: dict) -> dict:
    """응답이 {'PrecSearch': {...}} 처럼 한 겹 싸여 있으면 벗긴다."""
    if len(data) == 1:
        inner = next(iter(data.values()))
        if isinstance(inner, dict):
            return inner
    return data


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", default="교통사고", help="검색어")
    ap.add_argument("--display", type=int, default=20, help="가져올 건수")
    ap.add_argument("--oc", default=os.environ.get("LAW_OC", ""), help="법제처 OC 값")
    args = ap.parse_args()

    if not args.oc:
        print("LAW_OC가 비어 있다. open.law.go.kr > API인증키관리에서 OC를 확인한 뒤:")
        print('  export LAW_OC="본인OC"')
        sys.exit(1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # ---------- 1. 목록 조회 ----------
    print(f"\n[1] 판례 목록 조회  query={args.query!r}")
    listing = unwrap(call(BASE_LIST, {
        "OC": args.oc, "target": "prec", "type": "JSON",
        "query": args.query, "display": args.display,
    }))

    total = listing.get("totalCnt", "?")
    items = listing.get("prec", [])
    if isinstance(items, dict):      # 1건이면 리스트가 아니라 dict로 온다
        items = [items]

    print(f"\n  전체 검색 건수: {total}")
    print(f"  이번에 받은 건수: {len(items)}")

    if not items:
        print("\n  [주의] 결과가 0건이다. 검색어를 바꿔서 다시 시도해 볼 것.")
        sys.exit(0)

    print(f"\n  목록 항목에 들어있는 필드: {list(items[0].keys())}")
    print("\n  앞 5건:")
    for it in items[:5]:
        print(f"    - {it.get('사건번호','?'):<18} {it.get('법원명','?'):<10} "
              f"{it.get('선고일자','?'):<10} {str(it.get('사건명',''))[:30]}")

    (OUT_DIR / "prec_list.json").write_text(
        json.dumps(listing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n  저장: {OUT_DIR/'prec_list.json'}")

    # ---------- 2. 본문 조회 (D-B 판단용) ----------
    first = items[0]
    case_id = first.get("판례일련번호") or first.get("판례정보일련번호")
    if not case_id:
        print("\n  [주의] 판례일련번호를 못 찾았다. 위 필드 목록을 보고 키 이름을 확인할 것.")
        sys.exit(0)

    print(f"\n[2] 본문 조회  판례일련번호={case_id}")
    body = unwrap(call(BASE_BODY, {
        "OC": args.oc, "target": "prec", "type": "JSON", "ID": case_id,
    }))

    (OUT_DIR / "prec_body.json").write_text(
        json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  저장: {OUT_DIR/'prec_body.json'}")

    # ---------- 3. D-B 판정 ----------
    print("\n[3] 본문 필드 점검  (이 표가 D-B 결정의 근거)")
    print(f"\n  {'필드':<14} {'길이':>8}   미리보기")
    print("  " + "-" * 60)
    for key, val in body.items():
        if isinstance(val, str):
            preview = val.replace("\n", " ").strip()[:40]
            print(f"  {key:<14} {len(val):>8}   {preview}")

    need = ["판시사항", "판결요지", "참조조문", "판례내용"]
    print("\n  핵심 필드 확보 여부:")
    for k in need:
        v = body.get(k) or ""
        mark = "O" if len(str(v)) > 50 else "X"
        print(f"    [{mark}] {k}  ({len(str(v))}자)")

    print("\n  → 판시사항·판결요지가 O면 청킹 가능. 판례내용(전문)까지 O면 D-B는 '확보 가능'.")


if __name__ == "__main__":
    main()
