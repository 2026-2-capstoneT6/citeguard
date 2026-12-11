"""법제처 판례 API 로 사건번호가 실제로 있는지 조회한다 (평가 전용). 결과는 파일에 쌓아 같은 번호를 다시 부르지 않는다.

OC 는 .env 의 LAW_OC. 출력하지 않는다. 응답을 끝내 못 받으면 None (확인 실패), 없으면 [] .
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

URL = "http://www.law.go.kr/DRF/lawSearch.do"
CACHE = Path(__file__).parent / "results" / "lawgo_cache.json"


class Lookup:
    def __init__(self) -> None:
        load_dotenv(Path(__file__).resolve().parents[2] / ".env")
        self.oc = os.environ.get("LAW_OC", "")
        if not self.oc:
            raise RuntimeError("LAW_OC 가 .env 에 없다.")
        self.cache: dict[str, list | None] = json.loads(CACHE.read_text()) if CACHE.exists() else {}
        self.client = httpx.Client(timeout=30)

    def found(self, case_no: str) -> bool | None:
        """법제처에서 검색되면 True, 없으면 False, 응답을 못 받으면 None."""
        if case_no not in self.cache or self.cache[case_no] is None:
            self.cache[case_no] = self._ask(case_no)
            CACHE.parent.mkdir(exist_ok=True)
            CACHE.write_text(json.dumps(self.cache, ensure_ascii=False))
            time.sleep(0.3)                                  # 공공 API 라 천천히
        v = self.cache[case_no]
        return None if v is None else bool(v)

    def _ask(self, case_no: str) -> list | None:
        for i in range(3):
            try:
                r = self.client.get(URL, params={"OC": self.oc, "target": "prec", "type": "JSON", "nb": case_no})
                d = r.json()
                inner = next(iter(d.values())) if len(d) == 1 else d
                items = inner.get("prec") or []
                items = [items] if isinstance(items, dict) else items
                # 응답의 상세 링크에 OC 가 그대로 들어 있다. 캐시 파일에 남지 않게 지운다.
                return json.loads(json.dumps(items, ensure_ascii=False).replace(f"OC={self.oc}", "OC=OC"))
            except (httpx.TransportError, ValueError):
                time.sleep(2)
        return None
