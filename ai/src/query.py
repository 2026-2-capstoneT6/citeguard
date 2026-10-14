"""
위저드 입력 → 검색 질의.

벡터 검색용 문장(text)과 키워드 검색용 핵심어(terms)를 함께 만든다.
선택지 값은 권장 목록일 뿐이라(api.md D-7) 목록에 없는 값은 그대로 문장에 넣는다.

핵심어는 조사를 떼서 만들지 않고, 교통사고 어휘 사전에 있는 말만 뽑는다.
조사 제거는 `교차로→교차`, `횡단보도→횡단보`처럼 단어를 망가뜨렸다. 어형 변화('좌회전하던')는
검색 쪽 접두사 매칭(retrieval.py)이 처리한다.
"""

from __future__ import annotations

from dataclasses import dataclass, field

_SIGNAL = {"green": "녹색 신호", "yellow": "황색 신호", "red": "적색 신호"}   # none/unknown 은 문장에서 뺀다
_ROAD = {"intersection_signal": "신호등 있는 교차로", "intersection_no_signal": "신호등 없는 교차로",
         "straight_road": "직선 도로", "crosswalk": "횡단보도", "alley": "골목길",
         "parking_lot": "주차장", "highway": "고속도로", "intersection_unprotected": "비보호 교차로"}
_ACCIDENT = {"rear_end": "추돌", "side_impact": "측면 충돌", "head_on": "정면 충돌",
             "lane_change": "차로 변경", "right_turn": "우회전", "left_turn": "좌회전",
             "u_turn": "유턴", "reversing": "후진", "pedestrian": "보행자", "door_open": "문 열림"}
_WEATHER = {"clear": "", "rain": "비", "snow": "눈", "fog": "안개", "night": "야간"}
_VEHICLE = {"car": "승용차", "truck": "화물차", "motorcycle": "오토바이",
            "bicycle": "자전거", "pedestrian": "보행자"}
_MOVE = {"straight": "직진", "left_turn": "좌회전", "right_turn": "우회전", "u_turn": "유턴",
         "stopped": "정차", "reversing": "후진", "lane_change": "차로 변경", "parked": "주차"}

# 판결문에 실제로 쓰이는 교통사고 어휘. 키워드 채널에는 이 말만 넣는다.
# ('신호'·'과실'·'교통사고'는 거의 모든 청크에 있어 변별력이 없어 뺐다.)
_DOMAIN = [
    "횡단보도", "교차로", "비보호", "좌회전", "우회전", "직진", "유턴", "후진", "추돌", "충돌",
    "차로변경", "차선변경", "중앙선", "정지선", "주차장", "주차", "정차", "고속도로", "골목",
    "보행자", "무단횡단", "어린이", "스쿨존", "오토바이", "이륜차", "자전거", "화물차", "버스", "택시",
    "녹색", "적색", "황색", "신호위반", "음주", "졸음", "과속", "안전거리", "전방주시", "급정지",
    "문", "개문", "블랙박스", "사망", "상해", "후유장해", "위자료", "과실상계", "과실비율",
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
        return "보행자"
    return f"{m} 중인 {v}" if m else v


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

    where = f"{road}에서 " if road else ""
    when = f"{signal}에 " if signal else ""
    parts = [f"{where}{when}{mine}와 {other}가 충돌한 {accident} 교통사고의 과실 책임".strip()]
    if weather:
        parts.append(f"{weather} 상황")
    if req.get("has_injury"):
        parts.append("인적 피해 발생, 손해배상")
    if desc:
        parts.append(desc)

    # 구조화 값에서 먼저, 자유 서술에서 나머지를 뽑는다
    core = " ".join([road, accident, signal, mine, other])
    terms = _domain_terms(core) + [t for t in _domain_terms(desc) if t not in _domain_terms(core)]
    return Query(text=". ".join(parts), terms=terms[:10])


_SIGNAL_ALL = {**_SIGNAL, "none": "신호 없음", "unknown": "신호 상태 불명"}


def describe_request(req: dict) -> str:
    """프롬프트에 넣을 사고 상황 요약. 목록에 없는 값은 사용자가 입력한 그대로 보여 준다(D-7)."""
    rows = [
        ("신호", _label(_SIGNAL_ALL, req.get("signal"))),
        ("도로", _label(_ROAD, req.get("road_type"))),
        ("사고 유형", _label(_ACCIDENT, req.get("accident_type"))),
        ("날씨", _label(_WEATHER, req.get("weather")) or "맑음"),
        ("내 차량", _mover(req.get("my_vehicle"), req.get("my_movement"))),
        ("상대", _mover(req.get("other_vehicle"), req.get("other_movement"))),
        ("인적 피해", "있음" if req.get("has_injury") else "없음"),
        ("블랙박스", "있음" if req.get("has_dashcam") else "없음"),
    ]
    desc = str(req.get("description") or "").strip()
    if desc:
        rows.append(("자유 서술", desc))
    return "\n".join(f"- {k}: {v}" for k, v in rows if v)
