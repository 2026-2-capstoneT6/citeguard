"""
판례 본격 수집 스크립트 (오프라인 적재 배치의 1단계).

법제처 API 이용약관상 "짧은 시간 내 과도한 호출"은 이용 제한 사유다.
이 스크립트는 세 가지로 그 위험을 없앤다.

  1. 요청 사이에 딜레이를 둔다 (기본 1.0초)
  2. 이미 받은 판례는 건너뛴다 — 재실행해도 API를 다시 때리지 않는다
  3. 판례 1건 = 파일 1개로 저장한다 — 중간에 끊겨도 거기서 이어받는다

한 번 수집한 뒤에는 API를 다시 부르지 말고 data/raw/cases/ 의 파일로만 작업할 것.
청킹·임베딩·디버깅은 전부 로컬 파일 상대로 한다.

실행:
    export LAW_OC=<발급받은 OC>

    # 1) 먼저 소량으로 확인
    python ai/scripts/collect_cases.py --limit 20

    # 2) 문제 없으면 전체 (중간에 Ctrl+C 해도 됨, 다시 실행하면 이어받음)
    python ai/scripts/collect_cases.py

    # 3) 여러 검색어
    python ai/scripts/collect_cases.py --query "손해배상(자)"

    # 4) 본문 검색 + 사건 종류 제한 (교차로 범위, 2026-11-19)
    python ai/scripts/collect_cases.py --fulltext --type 민사 --type 형사 \
        --query 교차로 --query 좌회전 --query 우회전 --query 신호위반 --query 비보호
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE_LIST = "http://www.law.go.kr/DRF/lawSearch.do"
BASE_BODY = "http://www.law.go.kr/DRF/lawService.do"
CASE_DIR = Path("data/raw/cases")
LIST_DIR = Path("data/raw/lists")

# 기본 검색어. 교통사고 민사 판례는 사건명이 '손해배상(자)'인 경우가 많다.
DEFAULT_QUERIES = ["교통사고", "손해배상(자)", "과실비율", "자동차손해배상"]


class RateLimited(Exception):
    """서버가 호출 제한을 걸었을 때."""


def call(url: str, params: dict, delay: float, retries: int = 3) -> dict:
    """API 1회 호출. 실패하면 점점 더 오래 기다렸다가 재시도한다."""
    full = f"{url}?{urllib.parse.urlencode(params, encoding='utf-8')}"

    for attempt in range(retries):
        try:
            with urllib.request.urlopen(full, timeout=30) as res:
                raw = res.read().decode("utf-8", errors="replace")
            time.sleep(delay)          # 성공해도 반드시 쉰다
            return json.loads(raw)

        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                wait = delay * (4 ** (attempt + 1))   # 4초 → 16초 → 64초
                print(f"    HTTP {e.code}. {wait:.0f}초 대기 후 재시도 "
                      f"({attempt + 1}/{retries})")
                time.sleep(wait)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            wait = delay * (4 ** (attempt + 1))
            print(f"    네트워크 오류({e}). {wait:.0f}초 대기 후 재시도")
            time.sleep(wait)
            continue
        except json.JSONDecodeError:
            # OC가 틀리면 JSON 대신 HTML 에러 페이지가 온다. 재시도해도 소용없다.
            print("\n[중단] JSON이 아닌 응답. OC 값을 확인할 것.")
            sys.exit(1)

    raise RateLimited(f"{retries}회 재시도 실패. 잠시 후 다시 실행할 것: {url}")   # full 에는 OC 가 들어 있다


def unwrap(data: dict) -> dict:
    if len(data) == 1:
        inner = next(iter(data.values()))
        if isinstance(inner, dict):
            return inner
    return data


def as_list(v) -> list:
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def fetch_list(oc: str, query: str, delay: float, fulltext: bool = False) -> list:
    """검색어 하나에 대한 판례 목록 전체를 페이지 넘겨가며 받는다.
    기본은 사건명 검색이다. fulltext=True 면 본문 검색(search=2)이라 훨씬 많이 걸린다."""
    collected, page = [], 1
    while True:
        params = {"OC": oc, "target": "prec", "type": "JSON",
                  "query": query, "display": 100, "page": page}
        if fulltext:
            params["search"] = 2
        data = unwrap(call(BASE_LIST, params, delay))

        items = as_list(data.get("prec"))
        if not items:
            break
        collected.extend(items)

        total = int(data.get("totalCnt", 0) or 0)
        print(f"    page {page}: {len(items)}건 (누적 {len(collected)}/{total})")
        if total and len(collected) >= total:
            break
        page += 1

    LIST_DIR.mkdir(parents=True, exist_ok=True)
    safe = ("본문_" if fulltext else "") + urllib.parse.quote(query, safe="")
    (LIST_DIR / f"{safe}.json").write_text(
        json.dumps(collected, ensure_ascii=False, indent=2), encoding="utf-8")
    return collected


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", action="append", help="검색어 (여러 번 지정 가능)")
    ap.add_argument("--delay", type=float, default=1.0,
                    help="요청 사이 대기 초. 낮추지 말 것 (기본 1.0)")
    ap.add_argument("--limit", type=int, help="본문을 받을 최대 건수 (테스트용)")
    ap.add_argument("--fulltext", action="store_true", help="사건명 대신 본문 검색")
    ap.add_argument("--type", action="append", dest="types",
                    help="받을 사건 종류 (목록의 사건종류명, 예: 민사). 여러 번 지정 가능. 없으면 전부")
    ap.add_argument("--oc", default=os.environ.get("LAW_OC", ""))
    args = ap.parse_args()

    if not args.oc:
        print("LAW_OC가 비어 있다.  export LAW_OC=<발급받은 OC>")
        sys.exit(1)
    if args.delay < 0.5:
        print("[거부] --delay는 0.5초 미만으로 낮출 수 없다. 이용 제한 사유가 된다.")
        sys.exit(1)

    queries = args.query or DEFAULT_QUERIES
    CASE_DIR.mkdir(parents=True, exist_ok=True)

    # ---------- 1. 목록 수집 ----------
    print(f"[1] 목록 수집  검색어 {len(queries)}개")
    index = {}                      # 판례일련번호 -> 목록 항목 (중복 자동 제거)
    for q in queries:
        print(f"  · {q!r}")
        for it in fetch_list(args.oc, q, args.delay, args.fulltext):
            cid = it.get("판례일련번호") or it.get("판례정보일련번호")
            if cid:
                index[str(cid)] = it

    print(f"\n  중복 제거 후 고유 판례: {len(index)}건")
    if args.types:
        index = {k: v for k, v in index.items() if v.get("사건종류명") in args.types}
        print(f"  사건 종류 {args.types} 만 남김: {len(index)}건")

    # ---------- 2. 이미 받은 것 제외 ----------
    have = {p.stem for p in CASE_DIR.glob("*.json")}
    todo = [cid for cid in index if cid not in have]

    print(f"  이미 보유: {len(have)}건 → 이번에 받을 것: {len(todo)}건")
    if args.limit:
        todo = todo[:args.limit]
        print(f"  --limit 적용: {len(todo)}건만 받는다")

    if not todo:
        print("\n  받을 게 없다. 이미 전부 수집됨.")
        return

    eta = len(todo) * args.delay / 60
    print(f"  예상 소요: 약 {eta:.1f}분 (딜레이 {args.delay}초)\n")

    # ---------- 3. 본문 수집 ----------
    print("[2] 본문 수집  (Ctrl+C로 중단해도 다음 실행 때 이어받는다)")
    ok = fail = 0
    try:
        for i, cid in enumerate(todo, 1):
            try:
                body = unwrap(call(BASE_BODY, {
                    "OC": args.oc, "target": "prec", "type": "JSON", "ID": cid,
                }, args.delay))
            except RateLimited as e:
                print(f"\n[중단] {e}")
                break

            # API는 없는 판례에도 200으로 {"Law": "일치하는 판례가 없습니다..."}를 준다.
            # 그대로 저장하면 빈 레코드가 코퍼스에 섞이고, 재실행해도 '보유'로 건너뛴다.
            if not body.get("사건번호"):
                fail += 1
                continue

            (CASE_DIR / f"{cid}.json").write_text(
                json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
            ok += 1

            if i % 25 == 0 or i == len(todo):
                meta = index[cid]
                print(f"  {i}/{len(todo)}  {meta.get('사건번호','?'):<16} "
                      f"{str(meta.get('사건명',''))[:24]}")
    except KeyboardInterrupt:
        print("\n  중단됨. 지금까지 받은 건 저장되어 있다.")

    print(f"\n[완료] 신규 {ok}건, 실패 {fail}건.  총 보유 {len(list(CASE_DIR.glob('*.json')))}건")
    print(f"       저장 위치: {CASE_DIR}/")
    print("\n  이제 API를 다시 부르지 말고 이 파일들로 작업할 것.")


if __name__ == "__main__":
    main()
