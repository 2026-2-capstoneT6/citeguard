"""위저드 문장 / 자유 서술 / 태그가 검색에 각각 얼마나 기여하는지 가른다 (골든셋 50). LLM 호출 없음.

  A 위저드 문장+글(서비스 현재 질의)  B 위저드 문장만  C 글만  D 글 첫 문장만(짧게 쓴 사용자 흉내)
  실행: python ai/eval/exp_search_text.py ai/eval/results/exp_search_text_v1.json  (2026-12-10 Runpod RTX 4090 에서 약 1분)
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2])); sys.path.insert(0, str(Path(__file__).parent))
from exp_search import case_tags, rank, GOLDEN, TYPES
from ai.src.pipeline import warmup
from ai.src.query import build_query, Query, _domain_terms
from ai.src.rerank import rerank
from ai.src.retrieval import group_by_case, hybrid_search
from ai.src.tags import query_tags, text_tags
items = [json.loads(l) for l in GOLDEN.read_text().splitlines() if l.strip()]
ctags = case_tags(); warmup()
def soft(v, t): return sorted(v[:30], key=lambda h: -len(t & ctags.get(h.case_id, set()))) + v[30:]
def rr(q, base, n=10):
    top = rerank(q.text, list(base), top_k=50, max_candidates=n); seen = {h.case_id for h in top}
    return top + [h for h in base[n:] if h.case_id not in seen]
def vec(q): return group_by_case(hybrid_search(q, case_types=TYPES, mode="vector", top_n=200))
ranks = {}; detail = []
for s in items:
    gold = set(s.get("gold_case_ids") or [s["gold_case_id"]]); full = s["request"]; d = full["description"]
    wiz_only = {**full, "description": ""}
    q_full, q_wiz = build_query(full), build_query(wiz_only)
    q_desc = Query(text=d, terms=_domain_terms(d)[:10] or ["사고"])
    first = d.split(".")[0].strip() + "."            # 짧게 쓴 사용자 흉내: 첫 문장만
    q_short = Query(text=first, terms=_domain_terms(first)[:10] or ["사고"]); noterm = globals().get("noterm", 0) + (not _domain_terms(first)); globals()["noterm"] = noterm
    wt, tt, st = query_tags(full), text_tags(d), text_tags(first)
    v_full, v_wiz, v_desc, v_short = vec(q_full), vec(q_wiz), vec(q_desc), vec(q_short)
    res = {
      "A 위저드문장+글": v_full, "A +위저드태그": soft(v_full, wt),
      "B 위저드문장만": v_wiz, "B +위저드태그": soft(v_wiz, wt),
      "C 글만": v_desc, "C +글태그": soft(v_desc, tt), "C +위저드태그": soft(v_desc, wt), "C +태그합집합": soft(v_desc, wt | tt),
      "C +글태그+리랭커10": rr(q_desc, soft(v_desc, tt)), "C +태그합집합+리랭커10": rr(q_desc, soft(v_desc, wt | tt)),
      "D 글 첫문장만": v_short, "D +글태그": soft(v_short, st), "D +위저드태그": soft(v_short, wt), "D +위저드태그+리랭커10": rr(q_short, soft(v_short, wt)),
    }
    row = {"id": s["id"], "first": first[:60], "wt": sorted(wt), "tt": sorted(tt), "st": sorted(st)}
    for c, h in res.items(): ranks.setdefault(c, []).append(rank(h, gold)); row[c] = ranks[c][-1]
    detail.append(row)
n = len(items)
def m(r):
    hit = lambda k: sum(1 for x in r if x and x <= k)
    return {"top1": hit(1), "top5": hit(5), "top10": hit(10), "mrr": round(sum(1 / x for x in r if x) / n, 3)}
summary = {c: m(r) for c, r in ranks.items()}
for c in summary: print(f"{c:28s}", summary[c])
import statistics
print("글 길이 중앙값", statistics.median(len(s["request"]["description"]) for s in items), "첫문장 길이 중앙값", statistics.median(len(d["first"]) for d in detail))
print("첫문장 태그 없음", sum(not d["st"] for d in detail), "첫문장에서 위저드 태그 빠짐", sum(bool(set(d["wt"]) - set(d["st"])) for d in detail))
Path(sys.argv[1]).write_text(json.dumps({"n": n, "summary": summary, "detail": detail}, ensure_ascii=False, indent=1))
print("첫문장에서 검색어 0개", noterm)
