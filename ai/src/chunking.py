"""
구조 단위 청킹.

판례를 글자 수로 자르지 않고 판시사항 / 판결요지 / 참조조문 / 이유 단위로 나눈다.
(docs/db-schema.md 청킹 규칙, docs/evaluation/corpus-v1.md 실측 근거)

  - 판시사항·판결요지·참조조문은 필드 자체가 구조 단위라 1조각이다. 길면 문단 경계에서 자른다.
  - 이유(reasoning)는 `판례내용`에서 `【이 유】` 이후 본문이다. 중앙값 2,306자, 최대 62,044자라
    문단(<br/> 단위)을 모아 목표 길이에 맞춘다.
  - `【원심판결】` `【주 문】` 같은 앞부분은 검색 신호가 약하고 노이즈라 제외한다.
  - `【이 유】`는 86.4%에만 있다. 없으면 `【주 문】` 이후, 그것도 없으면 전문 전체를 쓴다.

청크 크기는 BGE-M3 입력(8192토큰)에는 한참 못 미치지만, 검색 정밀도를 위해 작게 잡았다.
값은 ablation(구조 단위 vs 고정 길이)에서 바꿔 볼 수 있도록 상수로 노출한다.
"""

from __future__ import annotations

import re

from .citation import strip_html

__all__ = ["Chunk", "chunk_case", "TARGET_CHARS", "MAX_CHARS"]

TARGET_CHARS = 700      # 문단을 이 길이 근처까지 모은다
MAX_CHARS = 1200        # 이보다 길면 문장 경계에서 자른다
MIN_CHARS = 80          # 이보다 짧은 꼬리는 앞 조각에 붙인다

# 안쪽 공백이 불규칙하다(`【이    유】`). 실측 근거는 corpus-v1.md.
_REASON = re.compile(r"【\s*이\s*유\s*】")
_ORDER = re.compile(r"【\s*주\s*문\s*】")
_SENT_END = re.compile(r"(?<=[다요음함됨])\.\s+|(?<=[.?!])\s+(?=[가-힣\d(])")

Chunk = tuple[str, int, str]          # (section, seq, content)


def _norm(text: str) -> str:
    """HTML 제거 후 줄 안 공백을 정리한다. 문단 경계(개행)는 유지한다."""
    lines = (re.sub(r"[ \t　]+", " ", ln).strip()
             for ln in strip_html(text).splitlines())
    return "\n".join(ln for ln in lines if ln)


def _split_long(paragraph: str) -> list[str]:
    """MAX_CHARS를 넘는 문단을 문장 경계에서 자른다. 문장이 없으면 그대로 둔다."""
    if len(paragraph) <= MAX_CHARS:
        return [paragraph]
    out, cur = [], ""
    for sent in _SENT_END.split(paragraph):
        if cur and len(cur) + len(sent) > TARGET_CHARS:
            out.append(cur.strip())
            cur = ""
        cur += sent + " "
    if cur.strip():
        out.append(cur.strip())
    return out


def _pack(text: str) -> list[str]:
    """문단을 모아 TARGET_CHARS 근처의 조각으로 만든다."""
    pieces = [p for para in text.split("\n") for p in _split_long(para)]
    out, cur = [], ""
    for p in pieces:
        if cur and len(cur) + len(p) + 1 > TARGET_CHARS:
            out.append(cur)
            cur = p
        else:
            cur = f"{cur}\n{p}" if cur else p
    if cur:
        out.append(cur)
    if len(out) > 1 and len(out[-1]) < MIN_CHARS:       # 너무 짧은 꼬리
        out[-2] = f"{out[-2]}\n{out[-1]}"
        out.pop()
    return out


def _reasoning_body(full_text: str) -> str:
    m = _REASON.search(full_text)
    if m:
        return full_text[m.end():]
    m = _ORDER.search(full_text)
    if m:
        return full_text[m.end():]
    return full_text


def chunk_case(*, holding: str | None, summary: str | None,
               referenced: str | None, full_text: str | None) -> list[Chunk]:
    """판례 한 건을 (section, seq, content) 목록으로 나눈다."""
    out: list[Chunk] = []
    for section, raw in (("holding", holding), ("summary", summary),
                         ("referenced", referenced)):
        text = _norm(raw or "")
        if len(text) <= MIN_CHARS // 2:
            continue
        for i, piece in enumerate(_pack(text)):
            out.append((section, i, piece))

    body = _norm(_reasoning_body(full_text or ""))
    if len(body) > MIN_CHARS // 2:
        for i, piece in enumerate(_pack(body)):
            out.append(("reasoning", i, piece))
    return out
