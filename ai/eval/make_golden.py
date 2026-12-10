"""
골든셋 v1 (임시판): 교차로 범위 판례(민사+형사)에서 시나리오를 역작성한다. 새 위저드 형식(D-8)으로 만든다.

  - 대상: 법제처 교차로 검색(교차로·좌회전·우회전·신호위반·비보호) 결과 중 코퍼스 v2 에 들어온 판례
  - 사고 형태(우회전·좌회전·신호 교차로·신호 없는 교차로·횡단보도 등)별로 번갈아 뽑아 한쪽으로 쏠리지 않게 한다
  - 정답은 그 판례. 비슷한 다른 판례가 나오는 경우는 eval_golden.py 가 따로 판정한다 (멘토 피드백: 미검색 ≠ 손실)
  - review 칸은 모두 'pending'. 사람이 훑어보고 고쳐야 정식 골든셋이 된다.

    python -m ai.eval.make_golden -n 30        # ai/eval/data/golden_set_v1.jsonl (LLM 호출 N회)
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
from ai.src.db import get_dsn          # noqa: E402
from ai.src.llm import LLM             # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent / "data" / "golden_set_v1.jsonl"
UNION = ROOT / "data" / "raw" / "lists_scope" / "_union.json"

NOISE = re.compile(r"국가보안법|내란|반란|뇌물|공직선거|정보통신망|부정경쟁|성폭력|집회|노동조합|직권남용|업무방해|임금|위증|사기|횡령|배임|방송방해|살인|공무집행")
VOCAB = re.compile(r"교차로|충돌|운전|차량|승용차|화물차|오토바이|이륜차|보행자|횡단보도|신호|좌회전|우회전|진행|차로|중앙선|추돌")

# 사고 형태 → 판결문에서 찾을 말. 앞에 있는 것이 더 구체적이다.
SHAPES = [("no_signal", ("신호등이 설치되어 있지 않", "신호기가 설치되어 있지 않", "신호등이 없는")),
          ("unprotected", ("비보호",)),
          ("right_turn", ("우회전",)),
          ("left_turn", ("좌회전",)),
          ("crosswalk", ("횡단보도",)),
          ("signal", ("신호",))]

SYSTEM = """너는 교통사고를 겪은 일반 운전자 역할이다. 판결문을 읽고, 그 사고를 겪은 당사자가 법률 정보 서비스의 입력 화면에
고를 선택지와 자유 서술을 만든다. 규칙:
- 사건번호, 법원, 판결 결과, 과실 비율, 법률 용어(과실상계, 주의의무, 손해배상책임, 업무상과실 등)를 쓰지 않는다.
- 자유 서술은 판결문 문장을 베끼지 말고 일반인이 말하듯 쉬운 말로 2~4문장으로 쓴다. 판결 이유의 결론을 암시하지 않는다.
- '나'는 사고 당사자 중 한 명이다.
- 판결문에서 알 수 없는 값은 unknown 으로 두거나 해당 키를 null 로 둔다.
- 판결이 구체적인 차량·보행자 충돌 사고의 상황(어디서, 누가 어떻게 움직였는지)을 다루면 usable 을 true 로 한다.
  보험금·구상금·보증·소송 절차·양형·보험 가입 문제처럼 사고 상황 자체가 중심이 아니거나, 상황을 입력 화면으로 옮길 수 없으면 false 로 한다.
JSON 하나만 출력한다."""

USER = """[판결 요지]
{summary}

[판결문 일부]
{body}

다음 형식의 JSON 을 출력하라. 값은 반드시 보기 안에서 고른다.
{{
  "usable": true,
  "signal": "green|green_arrow|yellow|red|flashing|unknown",
  "road_type": "intersection_signal|intersection_no_signal|intersection_unprotected|roundabout|straight_road|crosswalk|alley|parking_lot|highway",
  "accident_type": "rear_end|head_on|side_impact|sideswipe|door_open",
  "weather": "clear|rain|snow|fog|icy",
  "is_night": true,
  "my_vehicle": "car|van_bus|truck|motorcycle|bicycle|pm|pedestrian",
  "my_movement": "straight|left_turn|right_turn|u_turn|lane_change|reversing|stopped|starting|parked|crossing_crosswalk|jaywalking|on_sidewalk|on_roadway",
  "other_vehicle": "car|van_bus|truck|motorcycle|bicycle|pm|pedestrian",
  "other_movement": "(my_movement 와 같은 보기)",
  "road_width": "mine_wider|other_wider|similar|unknown|null  (신호 없는 교차로일 때만)",
  "first_entry": "me|other|simultaneous|unknown|null  (신호 없는 교차로일 때만)",
  "centerline": "yes|no|unknown|null  (직선 도로일 때만)",
  "injury_party": "none|me|other|both",
  "my_violations": ["drunk|speeding|centerline_violation|signal_violation|phone_use|unlicensed 중 판결문에서 확인되는 것만, 없으면 빈 배열"],
  "other_violations": [],
  "description": "일반인 말투의 사고 설명 2~4문장"
}}"""

_ENUM = {
    "signal": {"green", "green_arrow", "yellow", "red", "flashing", "unknown"},
    "road_type": {"intersection_signal", "intersection_no_signal", "intersection_unprotected", "roundabout",
                  "straight_road", "crosswalk", "alley", "parking_lot", "highway"},
    "accident_type": {"rear_end", "head_on", "side_impact", "sideswipe", "door_open"},
    "weather": {"clear", "rain", "snow", "fog", "icy"},
    "injury_party": {"none", "me", "other", "both"},
}
_VIOL = {"drunk", "speeding", "centerline_violation", "signal_violation", "phone_use", "unlicensed"}


def _norm(no: str) -> str:
    return re.sub(r"[^0-9가-힣]", "", (no or "").split(",")[0])


def pool() -> list[dict]:
    scope = {_norm(i.get("사건번호")) for i in json.loads(UNION.read_text())}
    rows = []
    with psycopg.connect(get_dsn()) as conn:
        for cid, no, ct, title, summ, hold, ft in conn.execute(
                "SELECT id, case_no, case_type, title, summary, holding, full_text FROM cases "
                "WHERE case_type IN ('민사','형사') AND length(full_text) > 2500"):
            if _norm(no) not in scope or NOISE.search(title or ""):
                continue
            if len(VOCAB.findall(ft)) / (len(ft) / 1000) < 5:
                continue
            shape = next((k for k, words in SHAPES if any(w in ft for w in words)), "signal")
            rows.append({"id": cid, "case_no": no, "case_type": ct, "title": title, "shape": shape,
                         "summary": summ or hold, "full_text": ft})
    return rows


def shape_of(req: dict) -> str:
    """만들어진 입력에서 사고 형태를 다시 정한다 (판결문 낱말로 정한 것보다 정확하다)."""
    mv = {req["my_movement"], req["other_movement"]}
    if "right_turn" in mv:
        return "right_turn"
    if "left_turn" in mv:
        return "left_turn"
    if req["road_type"] in ("intersection_no_signal", "intersection_unprotected"):
        return "no_signal"
    if req["road_type"] == "crosswalk" or mv & {"crossing_crosswalk", "jaywalking"}:
        return "crosswalk"
    return "signal"


def pick(rows: list[dict], n: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    by = {k: [r for r in rows if r["shape"] == k] for k, _ in SHAPES}
    for v in by.values():
        rng.shuffle(v)
    order = ["right_turn", "left_turn", "signal", "no_signal", "crosswalk", "unprotected"]   # 우회전·좌회전을 앞에 둔다
    out, i = [], 0
    while len(out) < n and any(by.values()):
        shape = order[i % len(order)]
        i += 1
        if by[shape]:
            out.append(by[shape].pop())
    return out


def _body(ft: str, limit: int = 3500) -> str:
    j = ft.find("이유")
    return ft[j if j >= 0 else 0:][:limit]


def clean(req: dict) -> dict:
    out = {}
    for k, allowed in _ENUM.items():
        v = req.get(k)
        out[k] = v if v in allowed else ("unknown" if k == "signal" else "clear" if k == "weather" else None)
    for k in ("my_vehicle", "other_vehicle"):
        out[k] = req.get(k) if req.get(k) in {"car", "van_bus", "truck", "motorcycle", "bicycle", "pm", "pedestrian"} else "car"
    mv = {"straight", "left_turn", "right_turn", "u_turn", "lane_change", "reversing", "stopped", "starting",
          "parked", "crossing_crosswalk", "jaywalking", "on_sidewalk", "on_roadway"}
    for k in ("my_movement", "other_movement"):
        out[k] = req.get(k) if req.get(k) in mv else "straight"
    out["is_night"] = bool(req.get("is_night"))
    nosig = out["road_type"] in ("intersection_no_signal", "intersection_unprotected")
    out["road_width"] = req.get("road_width") if nosig and req.get("road_width") in {"mine_wider", "other_wider", "similar", "unknown"} else None
    out["first_entry"] = req.get("first_entry") if nosig and req.get("first_entry") in {"me", "other", "simultaneous", "unknown"} else None
    out["centerline"] = req.get("centerline") if out["road_type"] == "straight_road" and req.get("centerline") in {"yes", "no", "unknown"} else None
    for k in ("my_violations", "other_violations"):
        out[k] = [v for v in (req.get(k) or []) if v in _VIOL]
    out["has_injury"] = out["injury_party"] not in (None, "none")
    out["description"] = str(req.get("description") or "").strip()
    return out


def _json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("JSON 없음")
    return json.loads(m.group(0))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=19)
    args = ap.parse_args()

    rows = pool()
    print(f"후보 {len(rows)}건:", {k: sum(r["shape"] == k for r in rows) for k, _ in SHAPES})
    llm, out, skipped = LLM(), [], 0
    for r in pick(rows, args.n * 3, args.seed):          # 쓸 수 없는 판례를 건너뛰어야 해서 넉넉히 훑는다
        if len(out) >= args.n:
            break
        try:
            res = llm.generate(SYSTEM, USER.format(summary=r["summary"] or "(요지 없음)", body=_body(r["full_text"])),
                               temperature=0.4, max_tokens=1500)
            raw = _json(res.text)
            req = clean(raw)
        except Exception as e:                           # 한 건이 실패해도 나머지는 계속한다
            print("  건너뜀", r["case_no"], type(e).__name__)
            continue
        if raw.get("usable") is not True or len(req["description"]) < 30:
            skipped += 1
            continue
        shape = shape_of(req)
        leak = _norm(r["case_no"]) in re.sub(r"[^0-9가-힣]", "", req["description"])
        out.append({"id": f"G{len(out) + 1:02d}", "request": req, "gold_case_id": r["id"], "gold_case_no": r["case_no"],
                    "case_type": r["case_type"], "shape": shape, "source": "reverse", "case_no_leak": leak,
                    "review": "pending"})
        print(f"{out[-1]['id']} [{shape:9s}] {r['case_type']} {r['case_no']:14s} {req['description'][:58]}")
    print(f"쓸 수 없어 건너뜀 {skipped}건")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(json.dumps(o, ensure_ascii=False) for o in out) + "\n")
    print(f"→ {OUT} ({len(out)}건, 모델 {llm.model})")


if __name__ == "__main__":
    main()
