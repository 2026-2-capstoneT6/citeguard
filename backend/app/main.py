"""CiteGuard API 서버 진입점."""

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
import asyncio

import json
import os

import psycopg
from dotenv import load_dotenv

load_dotenv()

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

pending_requests: dict[str, ConsultationRequest] = {}

class FeedbackRequest(BaseModel):
    rating: Literal[1, -1]
    reason: str = ""
    is_hallucination: bool = False

@app.post("/api/consultations/{consultation_id}/feedback", status_code=204)
def create_feedback(consultation_id: str, feedback: FeedbackRequest) -> None:
    """피드백 저장."""
    conn = get_connection()
    with conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO feedback (consultation_id, rating, reason, is_hallucination) VALUES (%s, %s, %s, %s)",
                (consultation_id, feedback.rating, feedback.reason, feedback.is_hallucination),
            )
    conn.close()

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

def get_connection() -> psycopg.Connection:
    """DB 접속. .env의 POSTGRES_* 값을 사용."""
    return psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5,
    )

def save_consultation(consultation_id: str, req: ConsultationRequest, answer: str, trust_score: float, trust_band: str, flags: list[str]) -> None:
    """상담 기록을 DB에 저장한다 (평가·재현·피드백의 기준)."""
    conn = get_connection()
    with conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO consultations (id, input, answer, trust_score, trust_band, flags)
                VALUES (%s, %s::jsonb, %s, %s, %s, %s)
                """,
                (consultation_id, json.dumps(req.model_dump()), answer, trust_score, trust_band, flags),
            )
    conn.close()

# TODO: GET  /cases/{case_no} — 판례 원문 조회 (FR-12)
@app.get("/api/cases/{case_no}")
def get_case(case_no: str) -> dict:
    """판례 원문 조회. 병렬 뷰에서 인용 클릭 시 호출."""
    conn = get_connection()
    with conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT case_no, court, decided_at, case_type, instance, title, holding, summary, referenced, full_text, source_url
                FROM cases
                WHERE case_no_norm = regexp_replace(%s, '[^0-9가-힣]', '', 'g')
                """,
                (case_no,),
            )
            row = cur.fetchone()
    conn.close()

    if row is None:
        raise HTTPException(status_code=404, detail="NOT_FOUND")

    columns = ["case_no", "court", "decided_at", "case_type", "instance", "title", "holding", "summary", "referenced", "full_text", "source_url"]
    return dict(zip(columns, row))

# TODO: POST /feedback — 답변 피드백 (FR-14)

@app.post("/api/consultations")
def create_consultation(req: ConsultationRequest) -> dict:
    """상담 요청 오케스트레이션: generate() -> verify() -> 저장 -> 응답 조립."""
    consultation_id = str(uuid.uuid4())
    if req.stream:
        pending_requests[consultation_id] = req
        return JSONResponse(status_code=202, content={"consultation_id": consultation_id})

    try:
        result = generate(req)
        citations = verify(result["raw_citations"])

        answer = result["answer"]
        trust_score = 0.86 if citations else 0.0
        trust_band = "high" if citations else "unverified"
        flags = [] if citations else ["insufficient_evidence"]

        save_consultation(
            consultation_id=consultation_id,
            req=req,
            answer=answer,
            trust_score=trust_score,
            trust_band=trust_band,
            flags=flags,
        )
    except Exception:
        return JSONResponse(
            status_code=502,
            content={"error": {"code": "LLM_UNAVAILABLE", "message": "답변 생성에 실패했습니다. 잠시 후 다시 시도해 주세요.", "detail": None}},
        )

    return {
        "consultation_id": consultation_id,
        "answer": answer,
        "citations": citations,
        "trust_score": trust_score,
        "trust_band": trust_band,
        "flags": flags,
        "retrieved_count": result["retrieved_count"],
        "disclaimer": "본 답변은 법률 자문이 아니며 참고용입니다.",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

@app.get("/api/consultations/{consultation_id}/stream")
async def stream_consultation(consultation_id: str):
    """SSE 토큰 스트리밍."""
    req = pending_requests.pop(consultation_id, None)
    if req is None:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    async def event_generator():
        result = generate(req)
        for word in result["answer"].split():
            yield f"event: token\ndata: {json.dumps({'text': word + ' '})}\n\n"
            await asyncio.sleep(0.1)

        citations = verify(result["raw_citations"])
        trust_score = 0.86 if citations else 0.0
        trust_band = "high" if citations else "unverified"
        flags = [] if citations else ["insufficient_evidence"]
        yield f"event: citations\ndata: {json.dumps({'citations': citations, 'trust_score': trust_score, 'trust_band': trust_band, 'flags': flags})}\n\n"

        save_consultation(consultation_id, req, result["answer"], trust_score, trust_band, flags)

        yield f"event: done\ndata: {json.dumps({'consultation_id': consultation_id})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")