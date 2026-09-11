"""CiteGuard API 서버 진입점."""

from fastapi import FastAPI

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
# TODO: GET  /cases/{case_no} — 판례 원문 조회 (FR-12)
# TODO: POST /feedback — 답변 피드백 (FR-14)
