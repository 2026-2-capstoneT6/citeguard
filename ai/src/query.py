"""
위저드 입력 → 검색 질의.

벡터 검색용 문장(text)과 키워드 검색용 핵심어(terms)를 함께 만든다.
선택지 값은 권장 목록일 뿐이라(api.md D-7) 목록에 없는 값은 그대로 문장에 넣는다.

핵심어는 조사를 떼서 만들지 않고, 교통사고 어휘 사전에 있는 말만 뽑는다.
조사 제거는 `교차로→교차`, `횡단보도→횡단보`처럼 단어를 망가뜨렸다. 어형 변화('좌회전하던')는
검색 쪽 접두사 매칭(retrieval.py)이 처리한다.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

_SIGNAL = {"green": "녹색 신호", "green_arrow": "좌회전 신호", "yellow": "황색 신호", "red": "적색 신호",
           "flashing": "점멸 신호"}   # none/unknown 은 문장에서 뺀다
_ROAD = {"intersection_signal": "신호등 있는 교차로", "intersection_no_signal": "신호등 없는 교차로",
         "straight_road": "직선 도로", "crosswalk": "횡단보도", "alley": "골목길",
         "parking_lot": "주차장", "highway": "고속도로", "intersection_unprotected": "비보호 교차로",
         "roundabout": "회전교차로"}
_ACCIDENT = {"rear_end": "추돌", "side_impact": "측면 충돌", "head_on": "정면 충돌",
             "lane_change": "차로 변경", "right_turn": "우회전", "left_turn": "좌회전",
             "u_turn": "유턴", "reversing": "후진", "pedestrian": "보행자", "door_open": "문 열림",
             "sideswipe": "접촉(스침)"}
_WEATHER = {"clear": "", "rain": "비", "snow": "눈", "fog": "안개", "night": "야간", "icy": "노면 결빙"}
_VEHICLE = {"car": "승용차", "van_bus": "승합차·버스", "truck": "화물차", "motorcycle": "오토바이",
            "bicycle": "자전거", "pm": "개인형 이동장치(킥보드 등)", "pedestrian": "보행자"}
_MOVE = {"straight": "직진", "left_turn": "좌회전", "right_turn": "우회전", "u_turn": "유턴",
         "stopped": "정차", "reversing": "후진", "lane_change": "차로 변경", "parked": "주차",
         "starting": "정차 후 출발", "crossing_crosswalk": "횡단보도 횡단", "jaywalking": "무단횡단",
         "on_sidewalk": "보도 보행", "on_roadway": "차도 보행"}
_PEDESTRIAN_MOVE = {"crossing_crosswalk", "jaywalking", "on_sidewalk", "on_roadway"}   # 보행자에게만 쓰는 진행 방향

# 위저드의 새 선택지 (프론트 wizardOptions.ts / api.md D-8)
_ROAD_WIDTH = {"mine_wider": "내 쪽 도로가 더 넓음", "other_wider": "상대 쪽 도로가 더 넓음", "similar": "도로 폭이 비슷함"}
_FIRST_ENTRY = {"me": "내가 먼저 진입", "other": "상대가 먼저 진입", "simultaneous": "거의 동시에 진입"}
_CENTERLINE = {"yes": "중앙선 있음", "no": "중앙선 없음"}
_INJURY = {"none": "없음", "me": "나만 다침", "other": "상대방만 다침", "both": "둘 다 다침"}
_VIOLATION = {"drunk": "음주", "speeding": "과속", "centerline_violation": "중앙선 침범",
              "signal_violation": "신호 위반", "phone_use": "휴대폰 사용", "unlicensed": "무면허"}   # none 은 뺀다

# 판결문에 실제로 쓰이는 교통사고 어휘. 키워드 채널에는 이 말만 넣는다.
# ('신호'·'과실'·'교통사고'는 거의 모든 청크에 있어 변별력이 없어 뺐다.)
_DOMAIN = [
    "횡단보도", "교차로", "비보호", "좌회전", "우회전", "직진", "유턴", "후진", "추돌", "충돌",
    "차로변경", "차선변경", "중앙선", "정지선", "주차장", "주차", "정차", "고속도로", "골목",
    "보행자", "무단횡단", "어린이", "스쿨존", "오토바이", "이륜차", "자전거", "화물차", "버스", "택시",
    "녹색", "적색", "황색", "신호위반", "음주", "졸음", "과속", "안전거리", "전방주시", "급정지",
    "문", "개문", "블랙박스", "사망", "상해", "후유장해", "위자료", "과실상계", "과실비율",
    # 코퍼스 v2 에서 실제로 나오는 말만 넣었다 (민사·형사 판결문 전체 기준 건수)
    "점멸", "무면허", "야간", "서행", "양보", "선진입", "좌회전신호", "우선통행", "통행우선",
    "결빙", "빙판", "회전교차로", "킥보드", "개인형이동장치", "휴대폰", "핸드폰", "승합차",
]


@dataclass
class Query:
    text: str                       # 벡터 검색용 자연어 문장
    terms: list[str] = field(default_factory=list)      # 키워드 검색용 핵심어


def _label(table: dict[str, str], value: object) -> str:
    v = str(value or "").strip()
    return table.get(v, v)


def _mover(vehicle: object, movement: object) -> str:
    v, m = _label(_VEHICLE, vehicle), _label(_MOVE, movement)
    if str(vehicle) == "pedestrian":            # '직진 중인 보행자' 같은 어색한 표현을 피한다
        return f"{m} 중인 보행자" if str(movement) in _PEDESTRIAN_MOVE else "보행자"
    return f"{m} 중인 {v}" if m else v


def _violations(req: dict, who: str) -> list[str]:
    """'my_violations' / 'other_violations' 목록 → 한글 낱말. none·모르는 값은 뺀다."""
    raw = req.get(f"{who}_violations") or []
    return [_VIOLATION[v] for v in raw if v in _VIOLATION]


def _injury(req: dict) -> str:
    """부상 당사자. 옛 입력(has_injury 만 있음)도 받는다."""
    party = req.get("injury_party")
    if party in _INJURY:
        return _INJURY[party]
    return "있음" if req.get("has_injury") else "없음"


_CHOICE_FIELDS = ("signal", "road_type", "accident_type", "my_vehicle", "my_movement", "other_vehicle", "other_movement")


def no_choices(req: dict) -> bool:
    """위저드를 건너뛰고 문장만 적은 요청인가 (프론트 '채팅으로 바로 시작': 선택 항목이 모두 빈 문자열로 온다)."""
    return not any(str(req.get(k) or "").strip() for k in _CHOICE_FIELDS)


def _domain_terms(text: str, limit: int = 10) -> list[str]:
    squeezed = text.replace(" ", "")
    found = [w for w in _DOMAIN if w in squeezed]
    # '주차장'이 있으면 '주차'는 중복이므로 더 긴 말에 포함된 말은 뺀다
    found = [w for w in found if not any(w != o and w in o for o in found)]
    return found[:limit]


def build_query(req: dict) -> Query:
    """ConsultationRequest(dict) → Query."""
    signal = _label(_SIGNAL, req.get("signal")) if req.get("signal") in _SIGNAL else ""
    road = _label(_ROAD, req.get("road_type"))
    accident = _label(_ACCIDENT, req.get("accident_type"))
    weather = _label(_WEATHER, req.get("weather"))
    mine = _mover(req.get("my_vehicle"), req.get("my_movement"))
    other = _mover(req.get("other_vehicle"), req.get("other_movement"))
    desc = str(req.get("description") or "").strip()
    if no_choices(req) and desc:        # 선택값이 없으면 "와 가 충돌한 …" 같은 빈 틀을 만들지 않고 문장만 쓴다
        return Query(text=desc, terms=_domain_terms(desc)[:10])

    where = f"{road}에서 " if road else ""
    when = f"{signal}에 " if signal else ""
    parts = [f"{where}{when}{mine}와 {other}가 충돌한 {accident} 교통사고의 과실 책임".strip()]
    if weather:
        parts.append(f"{weather} 상황")
    if req.get("is_night"):
        parts.append("야간")
    if _injury(req) != "없음":
        parts.append("인적 피해 발생, 손해배상")
    mine_v, other_v = _violations(req, "my"), _violations(req, "other")
    if other_v:
        parts.append(f"상대방의 {', '.join(other_v)}")
    if mine_v:
        parts.append(f"나의 {', '.join(mine_v)}")
    extra = " ".join(x for x in (_label(_ROAD_WIDTH, req.get("road_width")), _label(_FIRST_ENTRY, req.get("first_entry")),
                                 _label(_CENTERLINE, req.get("centerline"))) if x and x in {*_ROAD_WIDTH.values(), *_FIRST_ENTRY.values(), *_CENTERLINE.values()})
    if extra:
        parts.append(extra)
    if desc:
        parts.append(desc)

    # 구조화 값에서 먼저, 자유 서술에서 나머지를 뽑는다
    core = " ".join([road, accident, signal, mine, other, weather, "야간" if req.get("is_night") else "",
                     " ".join(mine_v + other_v), extra])
    terms = _domain_terms(core) + [t for t in _domain_terms(desc) if t not in _domain_terms(core)]
    text = ". ".join(parts)
    # RETRIEVE_QUERY=text: 임베딩·리랭커 질의를 자유 서술만으로 한다. 선택값으로 만든 문장을 앞에 붙이면
    # 질의가 일반적인 말로 흐려져 검색이 떨어졌다(12/10 실험: 상위 10 이 50건 중 33 → 47). 선택값은 태그(tags.py)와 핵심어로만 쓴다.
    # 서술이 너무 짧으면 지금 방식 그대로 둔다.
    if os.environ.get("RETRIEVE_QUERY", "wizard") == "text" and len(desc) >= 15:
        text = desc
    return Query(text=text, terms=terms[:10])


_SIGNAL_ALL = {**_SIGNAL, "none": "신호 없음", "unknown": "신호 상태 불명"}
_UNKNOWN = {"unknown", "", None}


def describe_request(req: dict) -> str:
    """프롬프트에 넣을 사고 상황 요약. 목록에 없는 값은 사용자가 입력한 그대로 보여 준다(D-7)."""
    rows = [
        ("신호", _label(_SIGNAL_ALL, req.get("signal"))),
        ("도로", _label(_ROAD, req.get("road_type"))),
        ("사고 유형", _label(_ACCIDENT, req.get("accident_type"))),
        ("날씨", _label(_WEATHER, req.get("weather")) or "맑음"),
        ("시간대", "야간" if req.get("is_night") else ""),
        ("내 차량", _mover(req.get("my_vehicle"), req.get("my_movement"))),
        ("상대", _mover(req.get("other_vehicle"), req.get("other_movement"))),
        ("도로 폭", _ROAD_WIDTH.get(req.get("road_width"), "")),
        ("먼저 진입", {"me": "나", "other": "상대", "simultaneous": "거의 동시"}.get(req.get("first_entry"), "")),
        ("중앙선", {"yes": "있음", "no": "없음"}.get(req.get("centerline"), "")),
        ("나의 위반·특이 사항", ", ".join(_violations(req, "my"))),
        ("상대의 위반·특이 사항", ", ".join(_violations(req, "other"))),
        ("인적 피해", _injury(req)),
    ]   # 블랙박스 질문은 위저드에서 없어졌다. 값이 없으면 '없음'으로 잘못 전달되므로 줄 자체를 뺀다
    desc = str(req.get("description") or "").strip()
    if no_choices(req):                 # 고르지 않은 값이 '날씨: 맑음', '인적 피해: 없음'처럼 사실로 전달되지 않게 한다
        rows = [("입력 방식", "선택 항목 없이 문장으로만 설명함 (적지 않은 사실은 단정하지 않는다)")]
    if desc:
        rows.append(("자유 서술", desc))
    return "\n".join(f"- {k}: {v}" for k, v in rows if v)
