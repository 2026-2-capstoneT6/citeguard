"""
Citation Gate 2단계 분류기(NLI)를 법률 문장으로 학습시킬 데이터를 만든다.

판결요지 한 건마다 LLM 이 세 종류의 주장 문장을 쓴다.
  entailment    판결요지를 다르게 풀어 쓴 문장 (뜻이 같다)
  contradiction 핵심 조건이나 결론을 반대로 바꾼 문장
  neutral       판결요지와 관련은 있지만 거기에 적히지 않은 내용
정답은 만든 방식에서 나온다. 사람이 훑어보기 전의 데이터라 review 는 pending 이다.

- 검증 픽스처(ai/eval/data/citation_fixtures.json)에 쓴 판례는 뺀다. 그 문장들이 학습 데이터와 겹치면 평가가 부풀려진다.
- 판례 단위로 학습(90%) / 검증(10%)을 나눈다. 같은 판례가 양쪽에 들어가면 외워서도 맞힌다.
- 결과: ai/eval/data/nli_legal_v0.jsonl  (한 줄 = 전제, 주장, 라벨, case_id, split)

    python -m ai.scripts.make_nli_data -n 250      # LLM 호출 N회
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src.db import get_dsn          # noqa: E402
from ai.src.llm import LLM, LLMError   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "ai" / "eval" / "data" / "citation_fixtures.json"
OUT = ROOT / "ai" / "eval" / "data" / "nli_legal_v0.jsonl"

SYS = "너는 판결요지를 읽고 법률 문장 판정용 학습 데이터를 만드는 도우미다. JSON 하나만 출력한다."
USER = """[판결요지]
{summary}

다음 JSON 을 출력하라. 모든 문장은 "~이다/~한다/~없다"로 끝나는 단정문 한 문장이고, 판례 번호·'법원은'·'보았다'는 쓰지 않는다.
- entailment: 판결요지를 다른 말로 풀어 쓴 문장 2개 (뜻은 같고 표현은 다르게)
- contradiction: 판결요지의 핵심 조건이나 결론을 반대로 바꾼 문장 2개. 서로 다른 방식으로 바꾼다 (결론 뒤집기, 조건 바꾸기, 예외를 일반 원칙으로 만들기 등)
- neutral: 판결요지와 관련은 있지만 판결요지에는 적혀 있지 않은 문장 1개 (맞는지 틀린지 판결요지만으로는 알 수 없다)
{{"entailment": ["...", "..."], "contradiction": ["...", "..."], "neutral": ["..."]}}"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=250, help="판례 수 (LLM 호출 수)")
    ap.add_argument("--seed", type=int, default=31)
    args = ap.parse_args()

    banned = {p["case_id"] for p in json.loads(FIXTURES.read_text())["stage2"]}
    with psycopg.connect(get_dsn()) as conn:
        rows = [r for r in conn.execute(
            "SELECT id, case_no, case_type, summary FROM cases WHERE case_type IN ('민사','형사') "
            "AND summary IS NOT NULL AND length(summary) BETWEEN 120 AND 1100") if r[0] not in banned]
    random.Random(args.seed).shuffle(rows)

    llm, out, used, fails, calls = LLM(), [], 0, 0, 0
    for cid, no, ct, summ in rows:
        if used >= args.n:
            break
        calls += 1
        try:
            res = llm.generate(SYS, USER.format(summary=summ), temperature=0.5, max_tokens=900)
            j = json.loads(res.text[res.text.find("{"):res.text.rfind("}") + 1])
        except (LLMError, ValueError) as e:
            fails += 1
            if fails >= 5:          # 할당량 초과(429) 등으로 계속 실패하면 남은 판례를 다 돌지 않고 멈춘다
                print(f"연속 {fails}회 실패로 중단: {type(e).__name__}: {str(e)[:100]}", flush=True)
                break
            continue
        fails = 0
        used += 1
        split = "dev" if used % 10 == 0 else "train"
        for label in ("entailment", "contradiction", "neutral"):
            for claim in j.get(label) or []:
                if isinstance(claim, str) and len(claim) > 15:
                    out.append({"premise": summ, "claim": claim.strip(), "label": label, "case_id": cid, "case_no": no,
                                "split": split, "review": "pending"})
        if used % 25 == 0:
            print(f"  {used}/{args.n}판례 · {len(out)}쌍", flush=True)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(json.dumps(o, ensure_ascii=False) for o in out) + "\n")
    from collections import Counter
    print(f"→ {OUT}  {len(out)}쌍", dict(Counter((o["split"], o["label"]) for o in out)), "모델", llm.model, f"요청 {calls}회")


if __name__ == "__main__":
    main()
