"""
data/raw/cases/*.json → cases, case_chunks 적재 (임베딩은 별도 배치).

실행:
  python -m ai.scripts.load_cases --dry-run     # DB 없이 통계만 (청킹 확인용)
  python -m ai.scripts.load_cases                # DATABASE_URL로 적재

멱등이다. 다시 실행해도 중복이 생기지 않으며, 내용이 바뀌지 않은 청크는
기존 임베딩을 보존한다. 청킹 전략을 바꾸면 바뀐 청크만 embedding이 NULL이 되어
embed 배치가 다시 채운다.

중복 사건번호: 법제처가 같은 판결을 일련번호만 달리해 두 번 내려주는 경우가 있다
(실측 61종). cases.case_no가 UNIQUE라서 전문이 가장 긴 쪽 하나만 남긴다.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src.chunking import chunk_case          # noqa: E402
from ai.src.citation import strip_html           # noqa: E402

CASE_DIR = Path("data/raw/cases")
EXCLUDED = Path(__file__).resolve().parents[1] / "data" / "corpus_v2_excluded.json"
SOURCE_URL = "https://www.law.go.kr/LSW/precInfoP.do?precSeq={seq}"

# 교통사고 판별. 수집 검색어가 이미 교통사고 계열이지만 형사·기타가 섞여 있어 표시해 둔다.
_TRAFFIC = re.compile(r"교통사고|손해배상\(자\)|자동차손해배상|도로교통법|교통사고처리")


def unwrap(d: dict) -> dict:
    if len(d) == 1:
        inner = next(iter(d.values()))
        if isinstance(inner, dict):
            return inner
    return d


def parse_date(s: str | None) -> date | None:
    s = (s or "").strip()
    if len(s) == 8 and s.isdigit():
        try:
            return date(int(s[:4]), int(s[4:6]), int(s[6:]))
        except ValueError:
            return None
    return None


def to_row(d: dict) -> dict:
    holding = strip_html(str(d.get("판시사항") or ""))
    summary = strip_html(str(d.get("판결요지") or ""))
    referenced = strip_html(str(d.get("참조조문") or ""))
    ref_cases = strip_html(str(d.get("참조판례") or ""))
    full = strip_html(str(d.get("판례내용") or ""))
    title = str(d.get("사건명") or "")
    court = str(d.get("법원명") or "")
    probe = f"{title} {holding} {summary} {full[:3000]}"
    return {
        "case_no": str(d["사건번호"]).strip(),
        "court": court or None,
        "decided_at": parse_date(d.get("선고일자")),
        "case_type": str(d.get("사건종류명") or "") or None,
        "instance": "3심" if court == "대법원" else None,
        "title": title or None,
        "holding": holding or None,
        "summary": summary or None,
        "referenced": referenced or None,
        "referenced_cases": ref_cases or None,
        "full_text": full or None,
        "source_url": SOURCE_URL.format(seq=d.get("판례정보일련번호")),
        "is_traffic": bool(_TRAFFIC.search(probe)),
    }


def _excluded() -> set[str]:
    """코퍼스에서 뺄 사건번호. 본문 검색으로 함께 걸린 무관한 판례 (규칙은 파일 안에 적혀 있다)."""
    if not EXCLUDED.exists():
        return set()
    return {e["case_no"] for e in json.loads(EXCLUDED.read_text(encoding="utf-8"))["excluded"]}


def load_rows() -> tuple[list[dict], int]:
    """파일을 읽어 사건번호 기준으로 중복을 제거한다. (행 목록, 제거한 중복 수)"""
    best: dict[str, dict] = {}
    total = 0
    skip = _excluded()
    for f in sorted(CASE_DIR.glob("*.json")):
        d = unwrap(json.loads(f.read_text(encoding="utf-8")))
        if not d.get("사건번호"):
            continue
        row = to_row(d)
        if row["case_no"] in skip:
            continue
        total += 1
        cur = best.get(row["case_no"])
        if cur is None or len(row["full_text"] or "") > len(cur["full_text"] or ""):
            best[row["case_no"]] = row
    return list(best.values()), total - len(best)


def chunks_of(row: dict):
    return chunk_case(holding=row["holding"], summary=row["summary"],
                      referenced=row["referenced"], full_text=row["full_text"])


def report(rows: list[dict], dups: int) -> None:
    secs, per_case, lens = Counter(), [], []
    for r in rows:
        cs = chunks_of(r)
        per_case.append(len(cs))
        for sec, _, content in cs:
            secs[sec] += 1
            lens.append(len(content))
    lens.sort()
    n = len(lens)
    print(f"판례 {len(rows)}건 (중복 {dups}건 제거) · 교통사고 표시 "
          f"{sum(r['is_traffic'] for r in rows)}건")
    print(f"청크 {n}개 · 판례당 중앙값 {sorted(per_case)[len(per_case)//2]}개")
    print("섹션별: " + " · ".join(f"{k} {v}" for k, v in secs.most_common()))
    print(f"청크 길이(자): 중앙값 {lens[n//2]} · P95 {lens[int(n*.95)]} · 최대 {lens[-1]}")


UPSERT_CASE = """
INSERT INTO cases (case_no, court, decided_at, case_type, instance, title, holding,
                   summary, referenced, referenced_cases, full_text, source_url, is_traffic)
VALUES (%(case_no)s, %(court)s, %(decided_at)s, %(case_type)s, %(instance)s, %(title)s,
        %(holding)s, %(summary)s, %(referenced)s, %(referenced_cases)s, %(full_text)s,
        %(source_url)s, %(is_traffic)s)
ON CONFLICT (case_no) DO UPDATE SET
    court = EXCLUDED.court, decided_at = EXCLUDED.decided_at,
    case_type = EXCLUDED.case_type, instance = EXCLUDED.instance,
    title = EXCLUDED.title, holding = EXCLUDED.holding, summary = EXCLUDED.summary,
    referenced = EXCLUDED.referenced, referenced_cases = EXCLUDED.referenced_cases,
    full_text = EXCLUDED.full_text, source_url = EXCLUDED.source_url,
    is_traffic = EXCLUDED.is_traffic
RETURNING id
"""

# 내용이 같으면 기존 임베딩을 지키고, 달라졌을 때만 NULL로 되돌려 재임베딩 대상이 되게 한다.
UPSERT_CHUNK = """
INSERT INTO case_chunks (case_id, section, seq, content)
VALUES (%s, %s::chunk_section, %s, %s)
ON CONFLICT (case_id, section, seq) DO UPDATE SET
    content = EXCLUDED.content,
    embedding = CASE WHEN case_chunks.content = EXCLUDED.content
                     THEN case_chunks.embedding ELSE NULL END
"""

# 청킹이 바뀌어 사라진 조각을 정리한다.
DELETE_STALE = """
DELETE FROM case_chunks
WHERE case_id = %s AND (section::text || ':' || seq::text) <> ALL(%s)
"""


def load_db(rows: list[dict]) -> None:
    import psycopg
    from ai.src.db import get_dsn

    with psycopg.connect(get_dsn()) as conn, conn.cursor() as cur:
        for i, row in enumerate(rows, 1):
            cur.execute(UPSERT_CASE, row)
            case_id = cur.fetchone()[0]
            chunks = chunks_of(row)
            cur.executemany(UPSERT_CHUNK,
                            [(case_id, sec, seq, text) for sec, seq, text in chunks])
            cur.execute(DELETE_STALE,
                        (case_id, [f"{sec}:{seq}" for sec, seq, _ in chunks]))
            if i % 200 == 0:
                print(f"  {i}/{len(rows)}")
        conn.commit()
        cur.execute("SELECT count(*) FROM cases")
        n_cases = cur.fetchone()[0]
        cur.execute("SELECT count(*), count(embedding) FROM case_chunks")
        n_chunks, n_emb = cur.fetchone()
    print(f"적재 완료: cases {n_cases} · case_chunks {n_chunks} (임베딩 {n_emb})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="DB 없이 청킹 통계만 출력")
    args = ap.parse_args()

    if not CASE_DIR.exists():
        sys.exit(f"{CASE_DIR}/ 가 없다. 레포 루트에서 실행할 것.")
    rows, dups = load_rows()
    report(rows, dups)
    if not args.dry_run:
        load_db(rows)


if __name__ == "__main__":
    main()
