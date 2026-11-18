"""
예비 평가용 시나리오 만들기: 판례 → 일반인이 쓴 사고 상황 (역작성).

코퍼스의 민사 교통사고 판례에서 사고 유형이 겹치지 않게 N건을 고르고, 판결문의 사실관계로
위저드 입력(ConsultationRequest)을 LLM 으로 만든다. 원래 판례가 그 시나리오의 정답이다.
사건번호·법률 용어·판결 결론은 넣지 않게 했지만, 판결문 표현을 닮을 수 있으니 사람이 한 번 훑어볼 것.

    python -m ai.eval.make_scenarios -n 20       # ai/eval/data/scenarios_v0.json (실제 LLM 호출 N회)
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

OUT = Path(__file__).parent / "data" / "scenarios_v0.json"

# 사고 유형이 고루 들어가게 키워드마다 돌아가며 한 건씩 뽑는다
_KEYS = ["중앙선", "오토바이", "차로", "정차", "야간", "추돌", "신호", "주차", "고속도로", "교차로",
         "음주", "횡단보도", "보행자", "어린이", "무단횡단", "후진", "안전거리", "자전거"]

_PICK = """
SELECT id, case_no, court, title, summary, holding, full_text
FROM cases
WHERE case_type = '민사' AND is_traffic AND summary IS NOT NULL
  AND length(full_text) > 2000
  AND (summary || coalesce(holding, '')) LIKE '%%과실%%'
  AND (summary || coalesce(holding, '')) LIKE %(kw)s
ORDER BY id
"""

SYSTEM = """너는 교통사고를 겪은 일반 운전자 역할이다. 판결문을 읽고, 그 사고를 겪은 당사자가 법률 상담 서비스에
입력할 내용을 만든다. 규칙:
- 사건번호, 법원, 판결 결과, 과실 비율, 법률 용어(과실상계, 주의의무, 손해배상책임 등)를 쓰지 않는다.
- 판결문 문장을 베끼지 말고, 일반인이 말하듯 쉬운 말로 2~4문장으로 쓴다.
- '나'는 사고 당사자 중 한 명(보통 손해배상을 청구한 쪽)이다.
- 판결문에서 알 수 없는 값은 unknown 으로 둔다.
JSON 하나만 출력한다."""

USER = """[판결 요지]
{summary}

[판결문 일부]
{body}

다음 형식의 JSON 을 출력하라. 선택지 밖의 값이 꼭 필요하면 짧은 한국어로 써도 된다.
{{
  "signal": "green|yellow|red|none|unknown",
  "road_type": "intersection_signal|intersection_no_signal|intersection_unprotected|straight_road|crosswalk|alley|parking_lot|highway",
  "accident_type": "rear_end|side_impact|head_on|lane_change|right_turn|left_turn|u_turn|reversing|pedestrian|door_open",
  "weather": "clear|rain|snow|fog|night",
  "my_vehicle": "car|truck|motorcycle|bicycle|pedestrian",
  "my_movement": "straight|left_turn|right_turn|u_turn|stopped|reversing|lane_change|parked",
  "other_vehicle": "car|truck|motorcycle|bicycle|pedestrian",
  "other_movement": "straight|left_turn|right_turn|u_turn|stopped|reversing|lane_change|parked",
  "has_injury": true,
  "has_dashcam": false,
  "description": "일반인 말투의 사고 설명 2~4문장"
}}"""


def _facts(full_text: str, limit: int = 3500) -> str:
    """판결문에서 '이유' 이후(사실관계가 있는 곳)를 잘라 쓴다."""
    i = full_text.find("이유")
    return full_text[i if i >= 0 else 0:][:limit]


def pick(n: int, seed: int) -> list[tuple]:
    rng = random.Random(seed)
    pools = []
    with psycopg.connect(get_dsn()) as conn, conn.cursor() as cur:
        for kw in _KEYS:
            cur.execute(_PICK, {"kw": f"%{kw}%"})
            rows = cur.fetchall()
            rng.shuffle(rows)
            pools.append((kw, rows))
    chosen, seen = [], set()
    while len(chosen) < n and any(rows for _, rows in pools):
        for kw, rows in pools:
            while rows and rows[-1][0] in seen:
                rows.pop()
            if rows and len(chosen) < n:
                r = rows.pop()
                seen.add(r[0])
                chosen.append((kw, r))
    return chosen


def _json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("JSON 없음")
    return json.loads(m.group(0))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    llm, out = LLM(), []
    for i, (kw, (cid, case_no, court, title, summary, holding, full)) in enumerate(pick(args.n, args.seed), 1):
        res = llm.generate(SYSTEM, USER.format(summary=summary or holding, body=_facts(full)),
                           temperature=0.4, max_tokens=1500)
        req = _json(res.text)
        leak = re.sub(r"[^0-9가-힣]", "", case_no.split(",")[0]) in re.sub(r"[^0-9가-힣]", "", req.get("description", ""))
        out.append({"id": f"S{i:02d}", "keyword": kw, "gold_case_id": cid, "gold_case_no": case_no,
                    "court": court, "title": title, "request": req, "case_no_leak": leak})
        print(f"{i:2d} [{kw}] {case_no}  {req.get('description', '')[:70]}")

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"→ {OUT} ({len(out)}건, 모델 {llm.model})")


if __name__ == "__main__":
    main()
