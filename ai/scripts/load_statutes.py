"""
교통사고 관련 법령 조문을 법제처에서 받아 statutes 테이블에 적재한다 (Citation Gate 의 법령 대조, GET /api/statutes/{ref_key}).

  - 법령: 도로교통법, 교통사고처리 특례법, 자동차손해배상 보장법 (전체)
          특정범죄 가중처벌 등에 관한 법률 제5조의3·제5조의11, 형법 제268조, 민법 제396조·제750조~제766조 (필요한 조문만)
  - 행: 조문 한 줄(ref_key = 도로교통법제25조) + 항마다 한 줄(도로교통법제25조제1항). 호는 항 안에 포함한다.
        ref_key 규칙은 ai/src/citation.py normalize_statute 와 같다.
  - 원문 JSON 은 data/raw/statutes/ 에 저장한다(git 제외). 다시 실행하면 파일이 있는 법령은 API 를 부르지 않는다.
  - 임베딩은 채우지 않는다. 현재 법령은 검색이 아니라 실존 대조·조회에만 쓴다.

    python -m ai.scripts.load_statutes --dry-run     # 받아서 행 수만 센다
    python -m ai.scripts.load_statutes               # 적재
OC 는 .env 의 LAW_OC 를 쓰고 출력하지 않는다.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
from datetime import date
from pathlib import Path

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src.citation import normalize_statute      # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "statutes"
SEARCH, BODY = "http://www.law.go.kr/DRF/lawSearch.do", "http://www.law.go.kr/DRF/lawService.do"

# 법령명 → 받을 조문 번호(None 이면 전체). 번호는 '5의3' 형식.
LAWS: dict[str, set[str] | None] = {
    "도로교통법": None,
    "교통사고처리 특례법": None,
    "자동차손해배상 보장법": None,
    "특정범죄 가중처벌 등에 관한 법률": {"5의3", "5의11"},
    "형법": {"268"},
    "민법": {"396"} | {str(n) for n in range(750, 767)},
}


def circled(s: str) -> str | None:
    """①→'1', ⑳→'20', ㉑→'21' ... 항 번호 기호를 숫자로."""
    if not s:
        return None
    c = ord(s[0])
    if 0x2460 <= c <= 0x2473:
        return str(c - 0x2460 + 1)
    if 0x3251 <= c <= 0x325F:
        return str(c - 0x3251 + 21)
    if 0x32B1 <= c <= 0x32BF:
        return str(c - 0x32B1 + 36)
    m = re.match(r"\d+", s)
    return m.group(0) if m else None


def fetch(client: httpx.Client, oc: str, name: str) -> dict:
    f = RAW / (name.replace(" ", "_") + ".json")
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    r = client.get(SEARCH, params={"OC": oc, "target": "law", "type": "JSON", "query": name, "display": 20})
    d = r.json()
    d = next(iter(d.values())) if len(d) == 1 else d
    items = d.get("law") or []
    items = [items] if isinstance(items, dict) else items
    hit = next((i for i in items if i.get("법령명한글") == name and i.get("현행연혁코드") == "현행"), None)
    if not hit:
        raise RuntimeError(f"법령을 찾지 못함: {name}")
    time.sleep(1.0)
    r = client.get(BODY, params={"OC": oc, "target": "law", "type": "JSON", "MST": hit["법령일련번호"]})
    body = r.json()
    body = next(iter(body.values())) if len(body) == 1 else body
    RAW.mkdir(parents=True, exist_ok=True)
    out = {"name": name, "mst": hit["법령일련번호"], "시행일자": hit.get("시행일자"), "body": body}
    f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    time.sleep(1.0)
    return out


def _d(s: str | None) -> date | None:
    return date(int(s[:4]), int(s[4:6]), int(s[6:8])) if s and re.fullmatch(r"\d{8}", s) else None


def rows_of(law: dict, only: set[str] | None) -> list[dict]:
    name = law["name"]
    url = "https://www.law.go.kr/법령/" + urllib.parse.quote(name.replace(" ", ""))
    units = law["body"]["조문"]["조문단위"]
    units = [units] if isinstance(units, dict) else units
    out = []
    for u in units:
        if u.get("조문여부") != "조문":                       # '전문'(장·절 제목)은 건너뛴다
            continue
        num = str(u["조문번호"]) + (f"의{u['조문가지번호']}" if u.get("조문가지번호") else "")
        if only is not None and num not in only:
            continue
        eff = _d(u.get("조문시행일자")) or _d(law.get("시행일자"))
        head = (u.get("조문내용") or "").strip()
        paras = u.get("항") or []
        paras = [paras] if isinstance(paras, dict) else paras
        texts = []
        for p in paras:
            pc = (p.get("항내용") or "").strip()
            items = p.get("호") or []
            items = [items] if isinstance(items, dict) else items
            body = "\n".join([pc] + [(i.get("호내용") or "").strip() for i in items if isinstance(i, dict)]).strip()
            texts.append((circled(p.get("항번호") or ""), body))
        article_text = "\n".join([head] + [t for _, t in texts if t]).strip()
        art = normalize_statute(name, num, None, None)
        out.append({"law_name": name, "article_no": f"제{num.split('의')[0]}조" + (f"의{num.split('의')[1]}" if "의" in num else ""),
                    "paragraph_no": None, "item_no": None, "ref_key": art, "content": article_text,
                    "effective_date": eff, "source_url": url})
        for pn, t in texts:
            if pn and t:
                out.append({**out[-1], "paragraph_no": f"제{pn}항", "ref_key": normalize_statute(name, num, pn, None),
                            "content": t})
    return out


UPSERT = """
INSERT INTO statutes (law_name, article_no, paragraph_no, item_no, ref_key, content, effective_date, source_url)
VALUES (%(law_name)s, %(article_no)s, %(paragraph_no)s, %(item_no)s, %(ref_key)s, %(content)s, %(effective_date)s, %(source_url)s)
ON CONFLICT (ref_key) DO UPDATE SET content = EXCLUDED.content, effective_date = EXCLUDED.effective_date,
    source_url = EXCLUDED.source_url
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    load_dotenv(ROOT / ".env")
    oc = os.environ.get("LAW_OC", "")
    if not oc:
        sys.exit("LAW_OC 가 .env 에 없다.")
    rows = []
    with httpx.Client(timeout=60) as client:
        for name, only in LAWS.items():
            law = fetch(client, oc, name)
            r = rows_of(law, only)
            print(f"{name:20s} 조문 {sum(1 for x in r if x['paragraph_no'] is None):4d} · 항 {sum(1 for x in r if x['paragraph_no']):4d}"
                  f"  (시행 {law.get('시행일자')})", flush=True)
            rows += r
    seen = {}
    for r in rows:
        seen[r["ref_key"]] = r                              # 같은 key 는 뒤의 것을 쓴다
    rows = list(seen.values())
    print(f"합계 {len(rows)}행")
    if args.dry_run:
        return
    import psycopg
    from ai.src.db import get_dsn
    with psycopg.connect(get_dsn()) as conn:
        conn.cursor().executemany(UPSERT, rows)
        n = conn.execute("SELECT count(*) FROM statutes").fetchone()[0]
    print(f"적재 완료: statutes {n}행")


if __name__ == "__main__":
    main()
