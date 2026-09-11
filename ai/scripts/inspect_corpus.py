"""
수집한 판례 코퍼스의 품질을 점검한다.

청킹 전략을 정하기 전에 "어떤 필드가 얼마나 채워져 있는가"를 알아야 한다.
판결요지가 절반이나 비어 있다면 그걸 전제로 한 청킹은 못 쓴다.

실행:  python ai/scripts/inspect_corpus.py
"""

import json
import re
from collections import Counter
from pathlib import Path
from statistics import median

CASE_DIR = Path("data/raw/cases")
FIELDS = ["판시사항", "판결요지", "참조조문", "참조판례", "판례내용"]
# 판례 전문의 구조 경계. 안쪽 공백이 불규칙해서 \s*로 받는다.
MARKER = re.compile(r"【\s*([^】]{1,20}?)\s*】")
CASE_NO = re.compile(r"\d{4}[가-힣]{1,3}\d+")


def unwrap(d: dict) -> dict:
    if len(d) == 1:
        inner = next(iter(d.values()))
        if isinstance(inner, dict):
            return inner
    return d


def main() -> None:
    files = sorted(CASE_DIR.glob("*.json"))
    if not files:
        print(f"{CASE_DIR}/ 가 비어 있다. collect_cases.py를 먼저 실행할 것.")
        return

    cases = [unwrap(json.loads(f.read_text(encoding="utf-8"))) for f in files]
    n = len(cases)
    print(f"판례 {n}건\n")

    # ---------- 1. 사건 종류 ----------
    print("[1] 사건종류")
    for k, c in Counter(str(x.get("사건종류명", "?")) for x in cases).most_common():
        print(f"  {k:<8} {c:>5}건  ({c/n:>5.1%})")

    print("\n[2] 법원")
    for k, c in Counter(str(x.get("법원명", "?")) for x in cases).most_common(6):
        print(f"  {k:<16} {c:>5}건  ({c/n:>5.1%})")

    # ---------- 3. 필드 충족률 ----------
    print("\n[3] 필드 충족률  (50자 초과를 '있음'으로 본다)")
    print(f"  {'필드':<10} {'있음':>6} {'비율':>7} {'중앙값':>8} {'최대':>8}")
    print("  " + "-" * 45)
    for f in FIELDS:
        lens = [len(str(x.get(f) or "")) for x in cases]
        filled = [L for L in lens if L > 50]
        rate = len(filled) / n
        med = int(median(filled)) if filled else 0
        print(f"  {f:<10} {len(filled):>6} {rate:>6.1%} {med:>8} {max(lens):>8}")

    # ---------- 4. 전문 구조 마커 ----------
    print("\n[4] 판례내용의 구조 마커  (구조 단위 청킹의 경계)")
    marks = Counter()
    for x in cases:
        marks.update(set(MARKER.findall(str(x.get("판례내용") or ""))))
    for k, c in marks.most_common(10):
        print(f"  【{k}】{'':<{max(0, 10-len(k))}} {c:>5}건  ({c/n:>5.1%})")

    # ---------- 5. 참조판례로 뽑을 수 있는 실존 인용 ----------
    print("\n[5] 참조판례에서 추출되는 사건번호  (인용 픽스처 재료)")
    total, have = 0, 0
    samples = []
    for x in cases:
        found = CASE_NO.findall(str(x.get("참조판례") or ""))
        total += len(found)
        if found:
            have += 1
            if len(samples) < 3:
                samples.append(str(x.get("참조판례")).replace("<br/>", " ").strip())
    print(f"  참조판례가 있는 판례: {have}/{n} ({have/n:.1%})")
    print(f"  추출된 사건번호 총계: {total}건")
    for s in samples:
        print(f"    예) {s[:80]}")

    # ---------- 6. 청킹 시 예상 조각 수 ----------
    print("\n[6] 구조 단위로 쪼갰을 때 예상 청크 수")
    per = []
    for x in cases:
        c = sum(1 for f in ["판시사항", "판결요지", "참조조문"]
                if len(str(x.get(f) or "")) > 50)
        c += max(1, len(MARKER.findall(str(x.get("판례내용") or ""))))
        per.append(c)
    print(f"  판례당 중앙값 {median(per):.0f}개 → 전체 {n}건이면 약 {int(median(per) * n):,}개 청크")
    print(f"  1670건 전체 수집 시 약 {int(median(per) * 1670):,}개 청크 예상")


if __name__ == "__main__":
    main()
