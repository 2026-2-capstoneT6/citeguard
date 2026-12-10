"""
검색 구조 실험 (4차 멘토링 11/25 피드백). LLM 호출 0회.

멘토 의견: 모델을 더 붙이기보다 방향을 정할 것. 위저드 질문 항목을 키워드 검색에 써서 판례를 그 항목 기준으로
걸러 내면 틀리기 힘든 필터링이 된다. 리랭커는 실제로 순위를 어떻게 바꾸는지 보고 판단할 것.

비교 조건 (골든셋 50건, 정답 판례 순위 기준)
  vector            벡터 검색만
  hybrid            벡터 + 키워드(tsvector) RRF            ← 현재 서비스 1단계
  hybrid+rerank10   위 상위 10건 리랭커                    ← 현재 서비스 기본값
  vector+tag_hard   벡터 순위에서 위저드 태그가 모두 있는 판례만 남김
  vector+tag_soft   벡터 상위 30건 안에서 태그가 많이 맞는 판례를 위로
  vector+rerank10 / vector+rerank20 / vector+tag_soft+rerank10

위저드 태그: 판례 본문에서 규칙(정규식)으로 미리 뽑아 둘 수 있는 항목만 쓴다 (좌회전·우회전·유턴·신호 없는 교차로·점멸·
보행자·오토바이·자전거). 질의 쪽 태그는 위저드 선택값에서 그대로 나온다.

    python -m ai.eval.exp_search          # → ai/eval/results/exp_search_v1.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src.db import get_dsn                              # noqa: E402
from ai.src.pipeline import warmup                         # noqa: E402
from ai.src.query import build_query                       # noqa: E402
from ai.src.rerank import rerank                           # noqa: E402
from ai.src.retrieval import group_by_case, hybrid_search  # noqa: E402

DIR = Path(__file__).parent
GOLDEN = DIR / "data" / "golden_set_v1.jsonl"
TYPES = ["민사", "형사"]

from ai.src.tags import TAGS, query_tags          # noqa: E402  (서비스와 같은 태그 정의)


def case_tags() -> dict[int, set[str]]:
    out = {}
    with psycopg.connect(get_dsn()) as c:
        for cid, hold, summ, ft in c.execute("SELECT id, holding, summary, full_text FROM cases"):
            text = " ".join(x for x in (hold, summ, ft) if x)
            out[cid] = {k for k, rx in TAGS.items() if rx.search(text)}
    return out


def rank(hits, gold: set[int]):
    return next((i for i, h in enumerate(hits, 1) if h.case_id in gold), None)


def main() -> None:
    items = [json.loads(l) for l in GOLDEN.read_text().splitlines() if l.strip()]
    ctags = case_tags()
    warmup()
    conds = ["vector", "hybrid", "hybrid+rerank10", "vector+tag_hard", "vector+tag_soft",
             "vector+rerank10", "vector+rerank20", "vector+tag_soft+rerank10", "hybrid+tag_soft", "hybrid+tag_soft+rerank10"]
    top5 = {c: {} for c in conds}
    ranks = {c: [] for c in conds}
    detail, gold_pass, cand_left = [], 0, []
    for s in items:
        q, gold = build_query(s["request"]), set(s.get("gold_case_ids") or [s["gold_case_id"]])
        qt = query_tags(s["request"])
        vec = group_by_case(hybrid_search(q, case_types=TYPES, mode="vector", top_n=200))
        hyb = group_by_case(hybrid_search(q, case_types=TYPES, mode="hybrid"))
        hard = [h for h in vec if qt <= ctags.get(h.case_id, set())]
        head = sorted(vec[:30], key=lambda h: -len(qt & ctags.get(h.case_id, set())))     # 안정 정렬: 같은 수면 벡터 순위 유지
        soft = head + vec[30:]
        hsoft = sorted(hyb[:30], key=lambda h: -len(qt & ctags.get(h.case_id, set()))) + hyb[30:]

        def rr(base, n):
            top = rerank(q.text, list(base), top_k=50, max_candidates=n)
            seen = {h.case_id for h in top}
            return top + [h for h in base[n:] if h.case_id not in seen]

        res = {"vector": vec, "hybrid": hyb, "hybrid+rerank10": rr(hyb, 10), "vector+tag_hard": hard, "vector+tag_soft": soft,
               "vector+rerank10": rr(vec, 10), "vector+rerank20": rr(vec, 20), "vector+tag_soft+rerank10": rr(soft, 10),
               "hybrid+tag_soft": hsoft, "hybrid+tag_soft+rerank10": rr(hsoft, 10)}
        for c in conds:
            ranks[c].append(rank(res[c], gold))
            top5[c][s["id"]] = [h.case_id for h in res[c][:5]]
        gold_pass += any(qt <= ctags.get(g, set()) for g in gold)
        cand_left.append(len(hard))
        detail.append({"id": s["id"], "gold": s["gold_case_no"], "query_tags": sorted(qt),
                       **{c: ranks[c][-1] for c in conds}})

    n = len(items)

    def m(r):
        hit = lambda k: sum(1 for x in r if x and x <= k)              # noqa: E731
        return {"top1": hit(1), "top5": hit(5), "top10": hit(10), "mrr": round(sum(1 / x for x in r if x) / n, 3)}
    summary = {c: m(ranks[c]) for c in conds}
    # 리랭커가 순위를 어떻게 바꿨나 (하이브리드 상위 10건 안에 정답이 있던 경우만 바뀔 수 있다)
    before, after = ranks["hybrid"], ranks["hybrid+rerank10"]
    in10 = [(b, a) for b, a in zip(before, after) if b and b <= 10]
    rr_change = {"정답이 리랭커 대상(상위 10) 안": len(in10), "순위 오름": sum(a < b for b, a in in10),
                 "그대로": sum(a == b for b, a in in10), "순위 내림": sum(a > b for b, a in in10),
                 "상위5 밖→안": sum(b > 5 >= a for b, a in in10), "상위5 안→밖": sum(a > 5 >= b for b, a in in10)}
    bv, av = ranks["vector"], ranks["vector+rerank10"]
    in10v = [(b, a) for b, a in zip(bv, av) if b and b <= 10]
    rr_change_vec = {"정답이 리랭커 대상(상위 10) 안": len(in10v), "순위 오름": sum(a < b for b, a in in10v),
                     "그대로": sum(a == b for b, a in in10v), "순위 내림": sum(a > b for b, a in in10v),
                     "상위5 밖→안": sum(b > 5 >= a for b, a in in10v), "상위5 안→밖": sum(a > 5 >= b for b, a in in10v)}
    out = {"n": n, "summary": summary, "tag_filter": {"정답 판례가 태그 조건을 통과": gold_pass,
                                                      "태그 없는 질문": sum(1 for d in detail if not d["query_tags"]),
                                                      "필터 뒤 남은 판례 수(중앙값)": sorted(cand_left)[n // 2]},
           "reranker_on_hybrid": rr_change, "reranker_on_vector": rr_change_vec, "detail": detail, "top5": top5}
    for c in conds:
        print(f"{c:28s}", summary[c])
    print("태그 필터", out["tag_filter"])
    print("리랭커(하이브리드 위)", rr_change)
    print("리랭커(벡터 위)", rr_change_vec)
    (DIR / "results" / "exp_search_v1.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
