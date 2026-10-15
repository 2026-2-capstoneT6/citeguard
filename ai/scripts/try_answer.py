"""
generate_answer 파이프라인을 끝까지 돌려 본다. 기본은 LLM_PROVIDER=mock 이라 모델 호출이 없다.

  python -m ai.scripts.try_answer              # 가짜 LLM, 내장 시나리오 3개
  python -m ai.scripts.try_answer --real       # .env 의 실제 LLM 을 호출한다 (한도·비용 주의)
  python -m ai.scripts.try_answer --no-rerank  # 리랭커 없이
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.scripts.try_search import SCENARIOS        # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true", help="실제 LLM 호출")
    ap.add_argument("--no-rerank", action="store_true")
    ap.add_argument("-n", type=int, default=0, help="시나리오 번호(1부터). 0이면 전부")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING, format="[로그] %(message)s")
    logging.getLogger("citeguard.llm").setLevel(logging.INFO)      # LLM 호출의 토큰 사용량만 출력

    if not args.real:
        os.environ["LLM_PROVIDER"] = "mock"
    if args.no_rerank:
        os.environ["RERANK_ENABLED"] = "0"

    from ai.src.pipeline import run_pipeline
    todo = [SCENARIOS[args.n - 1]] if args.n else SCENARIOS
    for i, req in enumerate(todo, 1):
        print("=" * 100)
        r = run_pipeline(req)
        print(f"질의: {r.query_text}")
        print(f"근거 부족: {r.insufficient} · 검색된 판례 {r.retrieved_count}건 · 사용 {len(r.hits)}건 · 모델 {r.model or '-'}")
        for h in r.hits:
            sc = f" rerank={h.rerank:.3f}" if h.rerank is not None else ""
            print(f"  - {h.case_no:<14} {h.case_type or '-':<3} {h.section:<10}{sc}  {h.content.replace(chr(10), ' ')[:60]}")
        print("\n--- 답변\n" + r.answer)
        print("\n--- raw_citations", r.raw_citations)
        if r.out_of_context:
            print("!! 제공 근거에 없는 인용:", r.out_of_context)
        print("--- 단계별 시간(초):", {k: round(v, 2) for k, v in r.timings.items()})


if __name__ == "__main__":
    main()
