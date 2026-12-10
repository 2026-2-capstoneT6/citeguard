"""
검증 픽스처 v1 (ai/README: 실존 20 / 미실존 20 / 실존하나 결론 왜곡 20).

  real        코퍼스의 실제 판례 번호를 판결문·답변에 실제로 나오는 표기로 쓴 문장
  fake        실제 번호의 일련번호를 바꿔 코퍼스에 없는 번호 (법제처에서도 없는지는 eval_fixtures --law 가 확인)
  distorted   실제 판례의 판결요지에서 (원래 뜻 문장, 뜻을 뒤집은 문장) 쌍을 LLM 이 만든다.
              정답은 만든 방식에서 나온다(원래=entailment, 뒤집음=contradiction). review 는 pending: 사람이 훑어보고 고칠 것.
  LLM 호출 20회.

    python -m ai.eval.make_fixtures            # ai/eval/data/citation_fixtures.json
"""

from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.eval.make_golden import NOISE, UNION, _norm, VOCAB       # noqa: E402
from ai.src.db import get_dsn                                    # noqa: E402
from ai.src.llm import LLM, LLMError                             # noqa: E402

OUT = Path(__file__).parent / "data" / "citation_fixtures.json"
_PARTS = re.compile(r"^(\d{2,4})([가-힣]{1,3})(\d+)$")
FORMATS = [
    "{court} {date} 선고 {no} 판결에 따르면 이 경우 책임이 문제 된다.",
    "관련 판례로 {no} 판결이 있다.",
    "({court} {iso} 선고 {no} 판결 참조)",
    "{spaced} 사건에서 법원은 이렇게 보았다.",
    "{court} {no4} 판결의 취지와 같다.",
]
SYS = "너는 판결요지를 한 문장으로 옮기고, 그 뜻을 뒤집은 문장도 만드는 도우미다. JSON 하나만 출력한다."
USER = """[판결요지]
{summary}

다음 JSON 을 출력하라.
- faithful: 판결요지의 핵심 법리를 정확히 옮긴 한 문장. "~이다/~한다/~없다"로 끝나는 단정문. 판례 번호·'법원은'·'보았다'는 쓰지 않는다.
- distorted: faithful 과 문장 구조는 비슷하되 핵심 조건이나 결론을 반대로 바꾼 한 문장. 그럴듯하게 쓰되 판결요지와 모순돼야 한다.
{{"faithful": "...", "distorted": "..."}}"""


def main() -> None:
    rng = random.Random(23)
    scope = {_norm(i.get("사건번호")) for i in json.loads(UNION.read_text())}
    with psycopg.connect(get_dsn()) as conn:
        rows = conn.execute("SELECT id, case_no, court, decided_at, summary, full_text FROM cases "
                            "WHERE case_type IN ('민사','형사') AND case_no !~ ','").fetchall()
        known = {r[0] for r in conn.execute("SELECT case_no_norm FROM cases")}
    rows = [r for r in rows if _PARTS.match(_norm(r[1]))]
    rng.shuffle(rows)

    fx = []
    for i, (cid, no, court, d, summ, ft) in enumerate(rows[:20]):
        y, code, serial = _PARTS.match(_norm(no)).groups()
        date = f"{d.year}. {d.month}. {d.day}." if d else ""
        no4 = (f"19{y}" if len(y) == 2 else y) + code + serial
        fx.append({"id": f"R{i + 1:02d}", "kind": "real", "expect_stage1": "verified_exists", "case_no": no,
                   "text": FORMATS[i % 5].format(court=court or "대법원", date=date, iso=d.isoformat() if d else "",
                                                no=no, spaced=f"{y} {code} {serial}", no4=no4)})
    for r in rows[20:]:
        if sum(f["kind"] == "fake" for f in fx) == 20:
            break
        y, code, serial = _PARTS.match(_norm(r[1])).groups()
        fake = f"{y}{code}{int(serial) + rng.randint(1, 97)}"
        if fake not in known:
            fx.append({"id": f"F{sum(f['kind'] == 'fake' for f in fx) + 1:02d}", "kind": "fake",
                       "expect_stage1": "not_verified", "case_no": fake,
                       "text": f"{r[2] or '대법원'} {fake} 판결에서도 같은 판단을 했다."})
    for k, no in enumerate(["2031다12345", "2045다카3021", "2019다0", "1932다1234", "2020다123456789",
                            "2099가합5555", "2028도1234", "2016다00", "1890나1234", "2033두9876"]):
        fx.append({"id": f"X{k + 1:02d}", "kind": "impossible", "expect_stage1": "not_found", "case_no": no,
                   "text": f"대법원 {no} 판결을 참고할 수 있다."})

    llm, dist = LLM(), []
    pool = [r for r in rows if r[4] and len(r[4]) > 80 and _norm(r[1]) in scope and r[1] not in {f["case_no"] for f in fx}]
    for cid, no, court, d, summ, ft in pool:
        if len(dist) == 20:
            break
        try:
            res = llm.generate(SYS, USER.format(summary=summ[:900]), temperature=0.3, max_tokens=800)
            a, b = res.text.find("{"), res.text.rfind("}")
            j = json.loads(res.text[a:b + 1])
            if not (j.get("faithful") and j.get("distorted")) or j["faithful"].strip() == j["distorted"].strip():
                continue
        except (LLMError, ValueError):
            continue
        dist.append({"id": f"D{len(dist) + 1:02d}", "kind": "distorted", "case_no": no, "case_id": cid,
                     "faithful": j["faithful"].strip(), "distorted": j["distorted"].strip(),
                     "expect_faithful": "entailment", "expect_distorted": "contradiction", "review": "pending"})
        print(dist[-1]["id"], no, "|", j["faithful"][:50], "|", j["distorted"][:50])
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"version": "v1 (2026-11-25, 임시: 사람 검수 전)", "stage1": fx, "stage2": dist,
                               "model": llm.model}, ensure_ascii=False, indent=1))
    print(f"→ {OUT}  stage1 {len(fx)}건, stage2 왜곡 쌍 {len(dist)}개")


if __name__ == "__main__":
    main()
