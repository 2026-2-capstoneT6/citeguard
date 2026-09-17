"""CiteGuard API 서버 진입점."""

from fastapi import FastAPI

import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel

app = FastAPI(
    title="CiteGuard API",
    description="교통사고 판례 기반 초기 정보 탐색 지원 서비스",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    """서버 및 의존 서비스 상태 확인용."""
    return {"status": "ok"}


# TODO: POST /consultations — 상담 요청 (FR-01~11)
Movement = Literal[
    "straight", "left_turn", "right_turn", "u_turn",
    "stopped", "reversing", "lane_change", "parked",
]
VehicleType = Literal["car", "truck", "motorcycle", "bicycle", "pedestrian"]

class ConsultationRequest(BaseModel):
    signal: Literal["none", "green", "yellow", "red", "unknown"]
    road_type: Literal[
        "intersection_signal", "intersection_no_signal", "straight_road",
        "crosswalk", "alley", "parking_lot", "highway", "intersection_unprotected",
    ]
    accident_type: Literal[
        "rear_end", "side_impact", "head_on", "lane_change", "right_turn",
        "left_turn", "u_turn", "reversing", "pedestrian", "door_open",
    ]
    weather: Literal["clear", "rain", "snow", "fog", "night"] = "clear"
    my_vehicle: VehicleType
    my_movement: Movement
    other_vehicle: VehicleType
    other_movement: Movement
    has_injury: bool = False
    has_dashcam: bool = False
    description: str = ""
    stream: bool = False

def generate(req: ConsultationRequest) -> dict:
    """AI 파이프라인 스텁. 실제로는 검색+리랭커+LLM 호출이 여기 들어간다."""
    return {
        "answer": "직진 차량과 좌회전 차량의 사고에서는 일반적으로 좌회전 차량의 과실이 크게 인정됩니다. (테스트용 고정 답변)",
        "retrieved_count": 1,
        "raw_citations": [
            {"raw": "대법원 2019. 5. 14. 선고 2019다12345 판결", "ref_type": "court_case", "ref_no": "2019다12345", "char_offset": 30},
        ],
    }

def verify(raw_citations: list[dict]) -> list[dict]:
    """Citation Gate 스텁. 실제로는 DB 대조(1단계) + 자연어추론(2단계)이 여기 들어간다."""
    verified = []
    for c in raw_citations:
        verified.append({
            **c,
            "in_context": True,
            "verification": "verified_exists",
            "consistency": "not_checked",
            "consistency_score": None,
            "claim_text": None,
            "source": {
                "case_no": c["ref_no"],
                "court": "대법원",
                "decided_at": "2019-05-14",
                "url": "https://example.com",
            },
        })
    return verified

# TODO: GET  /cases/{case_no} — 판례 원문 조회 (FR-12)
# TODO: POST /feedback — 답변 피드백 (FR-14)

@app.post("/api/consultations")
def create_consultation(req: ConsultationRequest) -> dict:
    """상담 요청 오케스트레이션: generate() -> verify() -> 응답 조립."""
    result = generate(req)
    citations = verify(result["raw_citations"])

    return {
        "consultation_id": str(uuid.uuid4()),
        "answer": result["answer"],
        "citations": citations,
        "trust_score": 0.86 if citations else 0.0,
        "trust_band": "high" if citations else "unverified",
        "flags": [] if citations else ["insufficient_evidence"],
        "retrieved_count": result["retrieved_count"],
        "disclaimer": "본 답변은 법률 자문이 아니며 참고용입니다.",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
