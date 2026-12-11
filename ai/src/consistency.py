"""
Citation Gate 2단계 — 인용 정합성. 답변이 판례를 근거로 든 문장(주장)을 판례 내용이 실제로 뒷받침하는가.

  entailment     판례가 주장을 뒷받침함
  neutral        관련은 있으나 직접 뒷받침하지 않음
  contradiction  판례가 주장과 모순됨 (판시 왜곡)

흐름
  1. 주장 문장: 답변에서 인용이 나온 문장을 잘라 사건번호·선고일 같은 인용 표기를 뺀다.
  2. 비교 대상(전제): 판결요지와, 판결 이유 중 주장과 가장 가까운 청크. 하급심은 요지가 없는 경우가 많아
     (민사 교통 하급심 63건) 이유 청크를 항상 함께 본다. 판시사항은 쓰지 않는다. '…의 주의의무', '…본 사례'
     같은 제목이라 주장과 비교하면 모순으로 잘못 나온다(97다56129 에서 0.94).
     전제는 [1], [2] 쟁점 번호와 문장 단위로 잘라 따로 비교한다. 여러 쟁점이 한 덩어리면 맞는 부분이 묻힌다.
  3. 판정: 다국어 NLI 분류기로 (전제, 주장) 쌍마다 확률을 내고, 전제 중 가장 강한 근거로 판정한다.
     로컬 GPU에서 돌아가므로 API 호출이 없다.

설정 (.env, 모두 선택)
  CONSISTENCY_MODEL        NLI 모델 (기본 MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7, MIT, 한국어 포함)
  CONSISTENCY_ENTAIL_MIN   뒷받침 판정 하한 (기본 0.5)
  CONSISTENCY_CONTRA_MIN   모순 판정 하한 (기본 0.5)
  CONSISTENCY_SHOW_CONTRADICTION  1 이면 NLI 의 모순 판정을 그대로 내보낸다 (기본 0: neutral 로 낮춘다)
  CONSISTENCY_LLM          1 이면 NLI 가 확신하지 못한 인용만 LLM 이 다시 판정한다 (기본 0). LLM 이 모순이라 한 것은 그대로 낸다.
  CONSISTENCY_LLM_MIN      NLI 가 '뒷받침'이라 해도 이 값(기본 0.97)보다 확신이 낮으면 LLM 에게 다시 묻는다
entailment 기준 0.8 은 평가 문장 두 세트로 정했다(docs/evaluation/eval-data-v2.md).

모순 판정을 기본으로 낮추는 이유: 학습 없이 쓰는 NLI 모델은 한국어 판결문의 부정 표현('…까지 기대할 수는
없다' vs '…할 의무는 없다')을 모순으로 잘못 본다(89다카9200 0.80). KLUE NLI 모델은 더 심했다(97다56129
요지와 거의 같은 문장에 모순 1.00). 맞는 인용에 '판시 왜곡' 경고를 띄우는 쪽이 더 해롭다.
모델의 원래 판정은 model_verdict 로 남겨 평가에 쓴다.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time

import numpy as np
import psycopg

from .db import get_dsn

__all__ = ["claim_for", "check"]

MODEL = os.environ.get("CONSISTENCY_MODEL", "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7")
MAX_LENGTH = 512

_model = None
_lock = threading.Lock()

# --- 1. 주장 문장 --------------------------------------------------------------------------------
_SENT_END = re.compile(r"(?<=[가-힣)\]\"'”’%][.!?。])\s+|\n+")   # 날짜(1995. 11. 24.)의 마침표에서는 자르지 않는다
# '대법원 1995. 11. 24. 선고 95다29369 판결' 같은 인용 표기. 사건번호 자체는 호출하는 쪽에서 넘긴다.
_CITE_DECOR = re.compile(r"(?:[가-힣]*법원\s*)?(?:\d{4}\s*[.-]\s*\d{1,2}\s*[.-]\s*\d{1,2}\.?\s*)?(?:선고\s*)?"
                         r"{no}(?:\s*(?:판결|결정))?")
_MARKDOWN = re.compile(r"\*\*|__|`|^\s*[-*•]\s*|^\s*\d+\.\s+|^#+\s*", re.M)
_MIN_CLAIM = 12          # 이보다 짧으면 인용 표기만 남은 줄로 보고 다음 문장을 붙인다
# '…해야 한다고 보았습니다' 처럼 판례를 전하는 말투를 '…해야 한다' 로 바꾼다. NLI 는 단정문끼리 비교할 때 잘 맞는다.
_REPORTED = re.compile(r"(?:다|라)고\s*(?:보았|판단했|판단하였|판시했|판시하였|인정했|인정하였|밝혔|설명했)(?:습니다|다)\.?$")


def _sentences(text: str) -> list[tuple[int, int]]:
    spans, start = [], 0
    for m in _SENT_END.finditer(text):
        if m.start() > start:
            spans.append((start, m.start()))
        start = m.end()
    if start < len(text):
        spans.append((start, len(text)))
    return spans


def _clean(text: str, raw: str) -> str:
    if raw:
        t = text.replace(raw, "{no}")
        t = re.sub(r"\{no\}\s*,\s*\d{3,6}(?![0-9가-힣])", "{no}", t)   # 합쳐진 사건번호('98다14252, 14269')의 뒤 번호도 함께 뺀다
        t = _CITE_DECOR.sub(" ", t).replace("{no}", " ")
    else:
        t = text
    t = _MARKDOWN.sub("", t).replace("*", "")
    t = re.sub(r"\(\s*(?:참조|참고)?\s*\)", " ", t)                  # 인용 표기를 지우고 남은 빈 괄호
    t = re.sub(r"^[\s:：,·\-()]+|[\s:：,·\-(]+$", "", t)
    t = re.sub(r"[\s.]+$", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return _REPORTED.sub("다.", t)


def claim_for(answer: str, char_offset: int, raw: str) -> str:
    """인용이 나온 문장에서 인용 표기를 뺀 주장. 표기만 남으면 다음 문장을 붙인다."""
    spans = _sentences(answer)
    for i, (s, e) in enumerate(spans):
        if s <= char_offset < e:
            claim = _clean(answer[s:e], raw)
            j = i + 1
            while len(claim) < _MIN_CLAIM and j < len(spans):
                claim = (claim + " " + _clean(answer[spans[j][0]:spans[j][1]], raw)).strip()
                j += 1
            return claim
    return ""


# --- 2. 비교 대상 -----------------------------------------------------------------------------------
def _premises(conn, case_id: int, claim: str) -> list[tuple[str, str]]:
    from .embedding import embed_query, to_vector_literal

    with conn.cursor() as cur:
        cur.execute("SELECT summary, holding FROM cases WHERE id = %s", (case_id,))
        summary, holding = cur.fetchone() or (None, None)
        cur.execute("""SELECT content FROM case_chunks
                       WHERE case_id = %s AND section = 'reasoning' AND embedding IS NOT NULL
                       ORDER BY embedding <=> %s::vector LIMIT 1""",
                    (case_id, to_vector_literal(embed_query(claim))))
        row = cur.fetchone()
    out = [("판결요지", summary), ("판결 이유", row[0] if row else None)]
    return [(k, piece) for k, v in out if v and v.strip() for piece in _pieces(v)]


_ISSUE = re.compile(r"\[\d+\]")


def _pieces(text: str, size: int = 400) -> list[str]:
    """쟁점 번호([1], [2])로 나누고, 긴 쟁점은 문장 경계에서 size 자 안팎으로 자른다."""
    out = []
    for part in (p.strip() for p in _ISSUE.split(text)):
        if not part:
            continue
        buf = ""
        for s, e in _sentences(part):
            sent = part[s:e].strip()
            if buf and len(buf) + len(sent) > size:
                out.append(buf)
                buf = ""
            buf = (buf + " " + sent).strip()
        if buf:
            out.append(buf)
    return out


# --- 3. 판정 ----------------------------------------------------------------------------------------
def _get():
    global _model
    with _lock:
        if _model is None:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            from .embedding import _device

            device = _device()
            tok = AutoTokenizer.from_pretrained(MODEL)
            mdl = AutoModelForSequenceClassification.from_pretrained(MODEL).to(device).eval()
            labels = {i: l.lower() for i, l in mdl.config.id2label.items()}
            idx = {k: next(i for i, l in labels.items() if l.startswith(k[:5]))
                   for k in ("entailment", "neutral", "contradiction")}
            _model = (tok, mdl, idx, device, torch)
        return _model


def _probs(pairs: list[tuple[str, str]]) -> np.ndarray:
    """(전제, 주장) 쌍마다 [entailment, neutral, contradiction] 확률."""
    tok, mdl, idx, device, torch = _get()
    enc = tok([p for p, _ in pairs], [h for _, h in pairs], truncation="only_first",
              max_length=MAX_LENGTH, padding=True, return_tensors="pt").to(device)
    if getattr(mdl.config, "type_vocab_size", 2) < 2:
        enc.pop("token_type_ids", None)      # KLUE RoBERTa: 토크나이저는 두 번째 문장에 1을 주지만 모델엔 0번 자리뿐
    with torch.no_grad():
        p = torch.softmax(mdl(**enc).logits.float(), dim=-1).cpu().numpy()
    return p[:, [idx["entailment"], idx["neutral"], idx["contradiction"]]]


def _decide(probs: np.ndarray) -> tuple[str, float, int]:
    """전제가 여럿일 때: 하나라도 뒷받침하면 entailment. 아니면 모순이 강한지 본다."""
    # 0.8: 0.5 에서는 뜻을 뒤집은 인용 20개 중 10개가 '확인됨'으로 통과했다. 0.8 에서 평가 픽스처 10→3,
    # 다른 세트(set B) 10→5 로 줄고, 맞는 인용의 확인율은 두 세트 모두 18→17/20 (ai/eval/results/fixtures_v2_nli.json).
    ent_min = float(os.environ.get("CONSISTENCY_ENTAIL_MIN", "0.8"))
    con_min = float(os.environ.get("CONSISTENCY_CONTRA_MIN", "0.5"))
    i = int(probs[:, 0].argmax())
    if probs[i, 0] >= ent_min:
        return "entailment", float(probs[i, 0]), i
    j = int(probs[:, 2].argmax())
    if probs[j, 2] >= con_min:
        return "contradiction", float(probs[j, 2]), j
    return "neutral", float(probs[i, 1]), i


# --- 4. LLM 재판정 (선택) -----------------------------------------------------------------------------
JUDGE_SYS = "너는 판결문 내용과 주장이 맞는지 판정하는 심사자다. 판결문 내용에 적힌 것만 근거로 한다. JSON 하나만 출력한다."
JUDGE_USER = """[판결문 내용]
{premises}

[주장]
{claim}

판결문 내용에 비추어 주장을 판정하라.
- entailment: 주장의 조건과 결론이 판결문 내용과 같다
- contradiction: 주장이 판결문 내용과 반대이거나, 조건이나 결론이 다르게 바뀌어 있다
- neutral: 판결문 내용에 없는 내용이라 맞다 틀리다 말할 수 없다
{{"label": "entailment", "reason": "한 문장"}}"""
_LABELS = {"entailment", "neutral", "contradiction"}
_llm = None


def _judge(claim: str, premises: list[str]) -> str | None:
    """LLM 판정. 실패하면 None (NLI 판정을 그대로 쓴다)."""
    global _llm
    for attempt in range(2):                                # 일시적인 호출 실패(429·시간 초과)는 한 번 더 시도한다
        try:
            if _llm is None:
                from .llm import LLM
                _llm = LLM()
            text = _llm.generate(JUDGE_SYS, JUDGE_USER.format(premises="\n---\n".join(p[:600] for p in premises[:4]), claim=claim),
                                 temperature=0.0, max_tokens=300).text
            label = json.loads(text[text.find("{"):text.rfind("}") + 1]).get("label", "")
            return label if label in _LABELS else None
        except Exception:
            if attempt == 0:
                time.sleep(1.5)
    return None


def judge_claim(claim: str, premises: list[tuple[str, str]]) -> dict:
    """주장 하나와 비교 대상(전제) 목록 → 판정. NLI 로 먼저 보고, 켜져 있으면 불확실한 것만 LLM 이 다시 본다."""
    probs = _probs([(text, claim) for _, text in premises])
    verdict, score, k = _decide(probs)
    nli, judged_by = verdict, "nli"
    llm_min = float(os.environ.get("CONSISTENCY_LLM_MIN", "0.97"))
    if os.environ.get("CONSISTENCY_LLM", "0") == "1" and (verdict != "entailment" or score < llm_min):
        label = _judge(claim, [t for _, t in premises])
        if label:                                           # LLM 은 확률을 주지 않아 0.9 로 고정한다 (judged_by 로 구분)
            verdict, judged_by, score = label, "llm", 0.9
        else:
            judged_by = "nli_llm_failed"                    # LLM 호출이 실패해 NLI 판정이 그대로 남았다 (평가에서 센다)
    shown = verdict
    if (verdict == "contradiction" and judged_by.startswith("nli")
            and os.environ.get("CONSISTENCY_SHOW_CONTRADICTION", "0") != "1"):
        shown, score = "neutral", float(probs[k, 1])         # NLI 의 모순은 믿기 어려워 내리고, LLM 의 모순만 낸다 (LLM 호출이 실패해 NLI 판정이 남은 경우도 같다)
    return {"consistency": shown, "consistency_score": round(score, 3), "model_verdict": verdict, "nli_verdict": nli,
            "judged_by": judged_by, "claim_text": claim, "premise_source": premises[k][0]}


def check(answer: str, items: list[dict]) -> list[dict]:
    """items: [{"case_id", "char_offset", "raw"}]. 같은 순서로
    [{"consistency", "consistency_score", "model_verdict", "claim_text", "premise_source"}] 를 돌려준다."""
    out: list[dict] = []
    with psycopg.connect(get_dsn()) as conn:
        for it in items:
            claim = claim_for(answer, it["char_offset"], it["raw"])
            premises = _premises(conn, it["case_id"], claim) if claim else []
            if not claim or not premises:
                out.append({"consistency": "not_checked", "consistency_score": None, "model_verdict": None,
                            "claim_text": claim or None, "premise_source": None})
                continue
            out.append(judge_claim(claim, premises))
    return out
