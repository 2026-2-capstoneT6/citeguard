"""
위저드 태그: 위저드 선택값과 판례 본문 양쪽에서 규칙으로 뽑을 수 있는 사고 유형 표지.

4차 멘토링(11/25) 제안 — "위저드 질문 항목을 키워드 검색에 써서 판례를 그 항목 기준으로 걸러 내면 틀리기 힘든 필터링이 된다."
형태소 분석이나 모델 없이 정규식만 쓴다. 판례 쪽은 판시사항 + 판결요지 + 전문에서 한 번이라도 나오면 그 태그가 있다고 본다.

골든셋 50건 실측(ai/eval/exp_search.py): 정답 판례가 상위 5건 안에 든 경우가 벡터 단독 25건 → 태그 적용 33건.
정답 판례 50건 중 48건이 질의 태그를 모두 갖고 있었다(2건은 빠지므로, 걸러 내지 않고 순서만 올리는 soft 방식을 쓴다).
"""

from __future__ import annotations

import os
import re

__all__ = ["TAGS", "query_tags", "text_tags", "boost_by_tags"]

TAGS = {
    "좌회전": re.compile(r"좌회전"),
    "우회전": re.compile(r"우회전"),
    "유턴": re.compile(r"유턴|유우턴|회전금지"),
    "신호없음": re.compile(r"신호등?이?\s?(설치되어 있지|없는)|신호기가?\s?없는|교통정리가 행하여지(고 있)?지\s?(아니|않)"),
    "점멸": re.compile(r"점멸"),
    "보행자": re.compile(r"보행자|횡단보도"),
    "오토바이": re.compile(r"오토바이|원동기장치자전거|이륜"),
    "자전거": re.compile(r"(?<!원동기장치)자전거|자전차"),
}


def query_tags(req: dict) -> set[str]:
    """위저드 선택값 → 태그. 선택하지 않았거나 '모름'이면 태그가 없다."""
    t: set[str] = set()
    moves = {req.get("my_movement"), req.get("other_movement")}
    vehicles = {req.get("my_vehicle"), req.get("other_vehicle")}
    if "left_turn" in moves:
        t.add("좌회전")
    if "right_turn" in moves:
        t.add("우회전")
    if "u_turn" in moves:
        t.add("유턴")
    if req.get("road_type") == "intersection_no_signal":
        t.add("신호없음")
    if req.get("signal") == "flashing":
        t.add("점멸")
    if "pedestrian" in vehicles:
        t.add("보행자")
    if "motorcycle" in vehicles:
        t.add("오토바이")
    if "bicycle" in vehicles:
        t.add("자전거")
    if os.environ.get("RETRIEVE_QUERY", "wizard") == "text" or not t:      # 자유 서술에서 뽑은 태그도 합친다 (위저드를 건너뛴 질문 대비)
        t |= text_tags(str(req.get("description") or ""))
    return t


def text_tags(text: str) -> set[str]:
    return {k for k, rx in TAGS.items() if rx.search(text or "")}


def boost_by_tags(hits: list, req: dict, conn, *, window: int = 30) -> list:
    """판례 단위 hits 의 앞쪽 window 건 안에서 질의 태그가 많이 맞는 판례를 위로 올린다. 같은 수면 원래 순서를 지킨다.
    걸러 내지는 않는다(태그가 본문에 다른 말로 적힌 판례를 잃지 않기 위해)."""
    qt = query_tags(req)
    if not qt or not hits:
        return hits
    head, tail = hits[:window], hits[window:]
    rows = conn.execute("SELECT id, holding, summary, full_text FROM cases WHERE id = ANY(%s)",
                        ([h.case_id for h in head],)).fetchall()
    tags = {r[0]: text_tags(" ".join(x for x in r[1:] if x)) for r in rows}
    head = sorted(head, key=lambda h: -len(qt & tags.get(h.case_id, set())))
    return head + tail
