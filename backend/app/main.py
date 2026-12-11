"""CiteGuard API 서버 진입점."""

from fastapi import FastAPI, HTTPException, Request
import re
import sys
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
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
import logging

log = logging.getLogger("citeguard")      # uvicorn 콘솔에 같이 찍힌다

_PUBLIC = os.environ.get("CITEGUARD_PUBLIC") == "1"     # 외부 공개 시 API 문서 비활성화
_USE_STUB = os.environ.get("CITEGUARD_AI") == "stub"    # stub 이면 고정 답변 (AI 의존성 없이 화면만 볼 때)

# ai/ 패키지를 import 하려면 레포 루트가 경로에 있어야 한다 (uvicorn --app-dir backend 로 띄우므로).
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


_MCP = None
if os.environ.get("CITEGUARD_MCP") == "1" and not _USE_STUB:   # 검증 도구를 다른 AI 가 쓸 수 있게 MCP 로 연다 (mcp_server.py)
    try:
        from .mcp_server import mcp as _MCP
    except Exception as e:                                # mcp 패키지가 없으면 앱은 그대로 뜬다
        print(f"[mcp 비활성] {type(e).__name__}: {e}")
        _MCP = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """시작 때 임베딩·리랭커를 백그라운드로 미리 올려, 첫 요청이 모델 로딩(약 15초)을 떠안지 않게 한다."""
    if not _USE_STUB:
        async def _warm() -> None:
            try:
                from ai.src.pipeline import warmup
                info = await asyncio.to_thread(warmup)
                print(f"[warmup] 완료 {info}")
            except Exception as e:                       # 실패해도 서버는 뜬다. 첫 요청에서 로딩된다.
                print(f"[warmup 실패] {type(e).__name__}: {e}")
        app.state.warmup_task = asyncio.create_task(_warm())
    if _MCP is not None:                                 # MCP 서버(/mcp)는 세션 관리자가 떠 있어야 요청을 받는다
        async with _MCP.session_manager.run():
            yield
    else:
        yield


app = FastAPI(
    lifespan=lifespan,
    title="CiteGuard API",
    description="교통사고 판례 기반 초기 정보 탐색 지원 서비스",
    version="0.1.0",
    docs_url=None if _PUBLIC else "/docs",
    redoc_url=None if _PUBLIC else "/redoc",
    openapi_url=None if _PUBLIC else "/openapi.json",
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
    """선택지 필드는 api.md의 열거형을 권장값으로 삼되, 자유 텍스트 입력도 허용한다(D-6)."""
    signal: str
    road_type: str
    accident_type: str
    weather: str = "clear"
    my_vehicle: str
    my_movement: str
    other_vehicle: str
    other_movement: str
    is_night: bool = False
    road_width: str | None = None
    first_entry: str | None = None
    centerline: str | None = None
    injury_party: str | None = None
    has_injury: bool = False
    my_violations: list[str] = []
    other_violations: list[str] = []
    has_dashcam: bool = False
    description: str = ""
    stream: bool = False

pending_requests: dict[str, ConsultationRequest] = {}

class FeedbackRequest(BaseModel):
    rating: Literal[1, 2, 3, 4, 5]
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
    """AI 파이프라인: 검색 → 리랭커 → LLM → 인용 추출. CITEGUARD_AI=stub 이면 고정 답변."""
    if _USE_STUB:
        return _generate_stub(req)
    from ai.src.pipeline import generate_answer
    return generate_answer(req)


def _generate_stub(req: ConsultationRequest) -> dict:
    """예전 스텁. 화면만 확인할 때 쓴다."""
    return {
        "answer": "직진 차량과 좌회전 차량의 사고에서는 일반적으로 좌회전 차량의 과실이 크게 인정됩니다. (테스트용 고정 답변)",
        "retrieved_count": 1,
        "raw_citations": [
            {"raw": "대법원 2019. 5. 14. 선고 2019다12345 판결", "ref_type": "court_case", "ref_no": "2019다12345", "char_offset": 30},
        ],
    }

def _verify_stub(raw_citations: list[dict]) -> list[dict]:
    """옛 Citation Gate 스텁(CITEGUARD_AI=stub 일 때만). 모든 인용을 실존으로 표시한다."""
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

def finalize(raw_citations: list[dict], answer: str | None = None) -> dict:
    """Citation Gate(1단계 실존 검증, 켜져 있으면 2단계 정합성) + 상담 단위 신뢰 요약.
    2단계는 CONSISTENCY_ENABLED=1 일 때만 돌고, 기본은 consistency=not_checked."""
    if _USE_STUB:
        citations = _verify_stub(raw_citations)
        return {"citations": citations, "trust_score": 0.86 if citations else 0.0,
                "trust_band": "high" if citations else "unverified",
                "flags": [] if citations else ["insufficient_evidence"]}
    from ai.src.gate import summarize, verify_citations
    citations, gate_flags = verify_citations(raw_citations, answer)
    return {"citations": citations, **summarize(citations, gate_flags)}


def verify(raw_citations: list[dict]) -> list[dict]:
    return finalize(raw_citations)["citations"]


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

def save_consultation(consultation_id: str, req: ConsultationRequest, answer: str, trust_score: float, trust_band: str,
                      flags: list[str], result: dict | None = None, citations: list[dict] | None = None) -> None:
    """상담 기록을 DB에 저장한다 (평가·재현·피드백의 기준).
    result 는 AI 파이프라인의 반환값(검색 질의문, 검색된 판례와 점수, 모델, 지연 시간), citations 는 Gate 결과다.
    둘 다 평가에 필요한 기록이라 주면 함께 저장한다."""
    result = result or {}
    retrieved = {"count": result.get("retrieved_count"), "docs": result.get("retrieved") or []} if result else None
    conn = get_connection()
    with conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO consultations (id, input, query_text, answer, trust_score, trust_band, flags, retrieved, model, latency_ms)
                VALUES (%s, %s::jsonb, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                """,
                (consultation_id, json.dumps(req.model_dump()), result.get("query_text"), answer, trust_score, trust_band,
                 flags, json.dumps(retrieved, ensure_ascii=False, default=str) if retrieved else None, result.get("model"),
                 result.get("latency_ms")),
            )
            for c in citations or []:                       # 인용별 검증 결과. 신뢰 등급은 이 값에서 파생한다(db-schema.md)
                src = c.get("source") or {}
                cur.execute(
                    """
                    INSERT INTO consultation_citations
                        (consultation_id, raw, ref_type, ref_no, in_context, verification, consistency, consistency_score,
                         claim_text, case_id, char_offset)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s,
                            (SELECT id FROM cases WHERE case_no = %s LIMIT 1), %s)
                    """,
                    (consultation_id, c.get("raw", ""), c["ref_type"], c.get("ref_no"), bool(c.get("in_context")),
                     c["verification"], c.get("consistency", "not_checked"), c.get("consistency_score"),
                     c.get("claim_text"), src.get("case_no"), c.get("char_offset")),
                )
    conn.close()


def _statute_sources(ref_nos: list[str]) -> dict[str, dict]:
    """저장된 조문 인용의 출처(법령명, 조문 번호, 링크)를 다시 만든다. 출처는 DB 에 저장하지 않는다."""
    if not ref_nos or _USE_STUB:
        return {}
    try:
        from ai.src.gate import statute_sources
        return statute_sources(ref_nos)
    except Exception:
        return {}


@app.get("/api/consultations/{consultation_id}")
def get_consultation(consultation_id: str):
    """저장된 상담을 다시 불러온다 (api.md MUST). 응답 모양은 POST /api/consultations 와 같고 input 이 더 붙는다."""
    try:
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT input, answer, trust_score, trust_band, flags, retrieved, created_at "
                        "FROM consultations WHERE id = %s", (consultation_id,))
            row = cur.fetchone()
            if row is not None:
                cur.execute(
                    """
                    SELECT cc.raw, cc.ref_type, cc.ref_no, cc.in_context, cc.verification, cc.consistency,
                           cc.consistency_score, cc.claim_text, cc.char_offset,
                           k.case_no, k.court, k.decided_at, k.source_url
                    FROM consultation_citations cc LEFT JOIN cases k ON k.id = cc.case_id
                    WHERE cc.consultation_id = %s ORDER BY cc.char_offset NULLS LAST, cc.id
                    """, (consultation_id,))
                cites = cur.fetchall()
    except Exception:                                   # 형식이 틀린 uuid 등
        row = None
    if row is None:
        return _error(404, "NOT_FOUND", "상담 기록을 찾을 수 없어요.")
    inp, answer, score, band, flags, retrieved, created = row
    statute_src = _statute_sources([r[2] for r in cites if r[1] == "statute" and r[4] == "verified_exists"])
    citations = [{"raw": r[0], "ref_type": r[1], "ref_no": r[2], "in_context": r[3], "verification": r[4],
                  "consistency": r[5], "consistency_score": r[6], "claim_text": r[7], "char_offset": r[8],
                  "source": ({"case_no": r[9], "court": r[10], "decided_at": r[11].isoformat() if r[11] else None,
                              "url": r[12]} if r[9] else statute_src.get(r[2]))} for r in cites]
    return {"consultation_id": consultation_id, "input": inp, "answer": answer, "citations": citations,
            "trust_score": score, "trust_band": band, "flags": flags or [],
            "retrieved_count": (retrieved or {}).get("count"),
            "disclaimer": "본 답변은 법률 자문이 아니며 참고용입니다.", "created_at": created.isoformat()}

@app.get("/api/statutes/{ref_key}")
def get_statute(ref_key: str):
    """법령 조문 조회 (FR-12, api.md). ref_key 는 '도로교통법제25조제1항' 형태.
    그 항이 없으면 조 전체를 돌려준다. 적재하지 않은 법령·조문이면 404."""
    keys, cur_key = [ref_key], ref_key
    while re.search(r"제\d+[항호]$", cur_key):                # 호 → 항 → 조 순으로 덜 구체적인 키를 만든다
        cur_key = re.sub(r"제\d+[항호]$", "", cur_key)
        keys.append(cur_key)
    try:
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT ref_key, law_name, article_no, paragraph_no, content, effective_date, source_url "
                        "FROM statutes WHERE ref_key = ANY(%s)", (keys,))
            rows = {r[0]: r for r in cur.fetchall()}
    except Exception:
        return _error(502, "INTERNAL_ERROR", "법령을 불러오지 못했어요. 잠시 후 다시 시도해 주세요.")
    row = next((rows[k] for k in keys if k in rows), None)
    if row is None:
        return _error(404, "NOT_FOUND", "해당 조문을 찾을 수 없어요.")
    return {"ref_key": row[0], "law_name": row[1], "article_no": row[2], "paragraph_no": row[3], "content": row[4],
            "effective_date": row[5].isoformat() if row[5] else None, "source_url": row[6]}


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

# --- 요청 횟수 제한 (IP당, 메모리 보관). LLM 호출 비용이 새지 않게 한다. ---
# 터널(Cloudflare) 뒤에서는 접속자 IP 가 cf-connecting-ip 헤더로 온다. 백엔드는 127.0.0.1 에만 열려 있어
# 이 헤더를 클라이언트가 직접 위조해 보낼 수 없다.
_RATE_WINDOW = 600
_RATE_MAX = int(os.environ.get("RATE_LIMIT_PER_10MIN", "30"))
_rate_log: dict[str, deque] = defaultdict(deque)


def _client_ip(request: Request) -> str:
    """접속자 IP. 헤더는 누구나 지어 보낼 수 있으므로, 앞단 프록시가 덮어쓰는 헤더 이름을
    TRUSTED_IP_HEADER 에 적었을 때만 그 값을 쓴다(예: Cloudflare 터널 뒤 cf-connecting-ip). 기본은 연결의 실제 주소다."""
    header = os.environ.get("TRUSTED_IP_HEADER", "").strip()
    value = request.headers.get(header, "").split(",")[0].strip() if header else ""
    return value or (request.client.host if request.client else "unknown")


def _rate_limited(request: Request) -> bool:
    return _rate_limited_ip(_client_ip(request))


def _rate_limited_ip(ip: str) -> bool:
    now, q = time.time(), _rate_log[ip]
    while q and now - q[0] > _RATE_WINDOW:
        q.popleft()
    if len(q) >= _RATE_MAX:
        return True
    q.append(now)
    return False


def _error(status: int, code: str, message: str, detail=None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "detail": detail}})


@app.post("/api/consultations")
def create_consultation(req: ConsultationRequest, request: Request) -> dict:
    """상담 요청 오케스트레이션: generate() -> verify() -> 저장 -> 응답 조립."""
    if _rate_limited(request):
        return _error(429, "RATE_LIMITED", "요청이 너무 많아요. 잠시 후 다시 시도해 주세요.")
    consultation_id = str(uuid.uuid4())
    if req.stream:
        pending_requests[consultation_id] = req
        return JSONResponse(status_code=202, content={"consultation_id": consultation_id})

    try:
        result = generate(req)
        fin = finalize(result["raw_citations"], result["answer"])
        citations, trust_score, trust_band, flags = fin["citations"], fin["trust_score"], fin["trust_band"], fin["flags"]
        answer = result["answer"]

        save_consultation(
            consultation_id=consultation_id,
            req=req,
            answer=answer,
            trust_score=trust_score,
            trust_band=trust_band,
            flags=flags,
            result=result,
            citations=citations,
        )
    except Exception:
        log.exception("상담 답변 생성 실패")          # 원인(한도 초과·시간 초과·GPU 등)을 서버 로그에 남긴다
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

async def _answer_events(req: ConsultationRequest):
    """('retrieval' | 'token' | 'final', 값) 이벤트. 실제 모드는 LLM 토큰을 그대로 흘리고,
    stub 모드는 완성된 고정 답변을 단어 단위로 쪼개 보낸다."""
    if _USE_STUB:
        result = _generate_stub(req)
        yield "retrieval", {"retrieved_count": result["retrieved_count"]}
        for chunk in re.findall(r"\S+\s*", result["answer"]):
            yield "token", chunk
            await asyncio.sleep(0.1)
        yield "final", result
        return
    from ai.src.pipeline import stream_pipeline
    it = stream_pipeline(req.model_dump())
    done = object()
    while True:                                   # 동기 제너레이터를 한 걸음씩 스레드에서 돌려 이벤트 루프를 막지 않는다
        item = await asyncio.to_thread(next, it, done)
        if item is done:
            return
        kind, value = item
        yield kind, (value.to_contract() if kind == "final" else value)


@app.get("/api/consultations/{consultation_id}/stream")
async def stream_consultation(consultation_id: str):
    """SSE 토큰 스트리밍."""
    req = pending_requests.pop(consultation_id, None)
    if req is None:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    async def event_generator():
        result = None
        try:
            async for kind, value in _answer_events(req):
                if kind == "retrieval":
                    yield f"event: retrieval\ndata: {json.dumps(value)}\n\n"
                elif kind == "token":
                    yield f"event: token\ndata: {json.dumps({'text': value}, ensure_ascii=False)}\n\n"
                else:
                    result = value
            if result is None:
                raise RuntimeError("파이프라인이 최종 결과 없이 끝났다")
            fin = await asyncio.to_thread(finalize, result["raw_citations"], result["answer"])
            await asyncio.to_thread(save_consultation, consultation_id, req, result["answer"],
                                    fin["trust_score"], fin["trust_band"], fin["flags"], result, fin["citations"])
        except Exception:
            log.exception("스트리밍 답변 생성 실패")          # 원인(한도 초과·시간 초과·GPU 등)을 서버 로그에 남긴다
            err = {"code": "LLM_UNAVAILABLE", "message": "답변 생성에 실패했습니다. 잠시 후 다시 시도해 주세요."}
            yield f"event: error\ndata: {json.dumps(err, ensure_ascii=False)}\n\n"
            return
        yield f"event: citations\ndata: {json.dumps({k: fin[k] for k in ('citations', 'trust_score', 'trust_band', 'flags')})}\n\n"
        yield f"event: done\ndata: {json.dumps({'consultation_id': consultation_id})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

class FollowUpTurn(BaseModel):
    role: Literal["user", "ai"]
    text: str


class FollowUpRequest(BaseModel):
    message: str
    history: list[FollowUpTurn] = []        # 이번 질문 이전의 후속 대화 (프론트가 보관)


@app.post("/api/consultations/{consultation_id}/messages")
def create_message(consultation_id: str, body: FollowUpRequest, request: Request):
    """후속 질문. 원래 상담의 사고 정보와 답변을 바탕으로 다시 검색·생성하고,
    첫 답변과 같은 Citation Gate 로 인용을 검증해 돌려준다."""
    message = body.message.strip()[:500]
    if not message:
        return _error(400, "VALIDATION_ERROR", "질문을 입력해 주세요.", ["message"])
    if _rate_limited(request):
        return _error(429, "RATE_LIMITED", "요청이 너무 많아요. 잠시 후 다시 시도해 주세요.")

    try:
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT input, answer FROM consultations WHERE id = %s", (consultation_id,))
            row = cur.fetchone()
    except Exception:                                   # 잘못된 uuid 등
        row = None
    if row is None:
        return _error(404, "NOT_FOUND", "상담 기록을 찾을 수 없어요.")
    req_input, prev_answer = row

    if _USE_STUB:
        result = {"answer": "(테스트용 고정 답변) 후속 질문을 받았어요.", "retrieved_count": 0, "raw_citations": []}
    else:
        history = [{"role": t.role, "text": t.text[:1500]} for t in body.history[-6:]]
        try:
            from ai.src.pipeline import run_followup
            result = run_followup(req_input, prev_answer or "", history, message).to_contract()
        except Exception:
            log.exception("후속 질문 답변 생성 실패")          # 원인(한도 초과·시간 초과·GPU 등)을 서버 로그에 남긴다
            return _error(502, "LLM_UNAVAILABLE", "답변 생성에 실패했습니다. 잠시 후 다시 시도해 주세요.")

    fin = finalize(result["raw_citations"], result["answer"])
    return {
        "answer": result["answer"],
        "citations": fin["citations"],
        "trust_score": fin["trust_score"],
        "trust_band": fin["trust_band"],
        "flags": fin["flags"],
        "retrieved_count": result["retrieved_count"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


class VerifyRequest(BaseModel):
    text: str


@app.post("/api/verify")
def verify_text_api(body: VerifyRequest, request: Request):
    """붙여 넣은 글(다른 AI 가 쓴 법률 답변 등)의 판례·조문 인용을 Citation Gate 로 검증한다. MCP 의 verify_citations 와 같다."""
    if not body.text.strip():
        return _error(400, "VALIDATION_ERROR", "검증할 글을 입력해 주세요.", ["text"])
    if _rate_limited(request):
        return _error(429, "RATE_LIMITED", "요청이 너무 많아요. 잠시 후 다시 시도해 주세요.")
    from .mcp_server import verify_text
    return verify_text(body.text)


if _MCP is not None:                                      # /mcp 는 아래 프론트 서빙(모든 경로)보다 먼저 걸려야 한다
    app.router.routes[0:0] = _MCP.streamable_http_app().routes

    @app.middleware("http")
    async def _mcp_rate_limit(request: Request, call_next):
        """/mcp 의 도구 호출도 상담과 같은 IP 당 횟수 제한을 받는다(검색·검증이 같은 GPU 를 쓴다)."""
        if request.url.path.rstrip("/") == "/mcp" and request.method == "POST" and _rate_limited(request):
            return JSONResponse(status_code=429, content={"jsonrpc": "2.0", "id": None,
                                "error": {"code": -32000, "message": "요청이 너무 많아요. 잠시 후 다시 시도해 주세요."}})
        return await call_next(request)


# --- 프론트엔드 정적 서빙 (터널 데모용). `npm run build` 로 frontend/dist 가 있을 때만 동작한다. ---
# BrowserRouter 라서 /results 같은 경로를 새로고침해도 index.html 로 돌려줘야 한다.
from pathlib import Path
from fastapi.responses import FileResponse

_DIST = (Path(__file__).resolve().parents[2] / "frontend" / "dist").resolve()

if _DIST.is_dir():
    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="NOT_FOUND")
        target = (_DIST / full_path).resolve()
        if target.is_file() and _DIST in target.parents:      # 경로 이탈 차단
            return FileResponse(target)
        return FileResponse(_DIST / "index.html")
