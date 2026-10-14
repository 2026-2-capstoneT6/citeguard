"""
검색 결과를 눈으로 확인하는 스크립트. 벡터 단독 / 키워드 단독 / 하이브리드(RRF)를 나란히 본다.

  python -m ai.scripts.try_search                 # 내장 시나리오 3개
  python -m ai.scripts.try_search -q "횡단보도 보행자 사망 사고 과실"   # 자유 질의(벡터는 이 문장 그대로)
  python -m ai.scripts.try_search --types 민사     # 형사 제외 (D-F 확인용)
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src.query import Query, build_query        # noqa: E402
from ai.src.retrieval import group_by_case, hybrid_search   # noqa: E402

SCENARIOS = [
    dict(signal="green", road_type="intersection_signal", accident_type="left_turn",
         my_vehicle="car", my_movement="straight", other_vehicle="car", other_movement="left_turn",
         has_injury=False, description="직진 신호에 교차로를 지나는데 맞은편에서 좌회전하던 차와 부딪혔습니다."),
    dict(signal="none", road_type="crosswalk", accident_type="pedestrian",
         my_vehicle="car", my_movement="straight", other_vehicle="pedestrian", other_movement="straight",
         has_injury=True, description="횡단보도가 아닌 곳에서 갑자기 보행자가 튀어나와 치었습니다."),
    dict(signal="none", road_type="parking_lot", accident_type="reversing",
         my_vehicle="car", my_movement="reversing", other_vehicle="car", other_movement="parked",
         has_injury=False, description="주차장에서 후진하다가 주차된 차를 긁었습니다."),
]


def show(title: str, hits, n: int) -> None:
    print(f"\n  ── {title}")
    for i, h in enumerate(group_by_case(hits)[:n], 1):
        snip = h.content.replace("\n", " ")[:70]
        print(f"  {i:2}. {h.case_no:<12} {h.case_type or '-':<3} {h.section:<10}"
              f" v={h.vec_rank or '-':>3} k={h.kw_rank or '-':>3} rrf={h.rrf:.4f}  {snip}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-q", "--query", help="자유 질의 (구조화 입력 대신)")
    ap.add_argument("--types", nargs="*", help="case_type 필터. 예: 민사")
    ap.add_argument("-n", type=int, default=8)
    ap.add_argument("--no-rerank", action="store_true")
    ap.add_argument("--cands", type=int, default=30, help="리랭커에 넘길 후보 수")
    args = ap.parse_args()

    qs = ([Query(text=args.query, terms=[w for w in args.query.split() if len(w) >= 2][:8])]
          if args.query else [build_query(s) for s in SCENARIOS])
    for q in qs:
        print("\n" + "=" * 100 + f"\n질의: {q.text}\n핵심어: {q.terms}")
        for mode, title in (("vector", "벡터 단독"), ("keyword", "키워드 단독"), ("hybrid", "하이브리드 RRF")):
            hits = hybrid_search(q, mode=mode, case_types=args.types)
            show(title, hits, args.n)
        if not args.no_rerank:
            from ai.src.rerank import rerank
            rerank(q.text, hits, top_k=1)            # 모델 로드·워밍업은 시간에서 제외
            t = time.time()
            top = rerank(q.text, hits, top_k=args.n, max_candidates=args.cands)
            dt = time.time() - t
            print(f"\n  ── RRF + 리랭커 (후보 {args.cands}건 재채점, {dt:.2f}초)")
            for i, h in enumerate(top, 1):
                print(f"  {i:2}. {h.case_no:<12} {h.case_type or '-':<3} {h.section:<10}"
                      f" rerank={h.rerank:.3f} rrf순위={hits.index(h) + 1:>2}  {h.content.replace(chr(10), ' ')[:70]}")


if __name__ == "__main__":
    main()
