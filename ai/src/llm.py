"""
LLM 얇은 래퍼. 제공자는 .env 로 고르고 나중에 교체할 수 있게 인터페이스를 두 개로 좁혔다.

  LLM_PROVIDER   gemini (기본) | mock (호출 없이 시험)
  LLM_MODEL      모델 이름. 코드에 박지 않는다.
  LLM_API_KEY    키. 로그·예외 메시지에 절대 싣지 않는다 (헤더로만 보낸다).
  LLM_RETRIES          429/5xx 자동 재시도 횟수 (기본 0)
  LLM_THINKING_LEVEL   (선택) Gemini 사고 수준 minimal|low|medium|high. 첫 토큰 지연을 줄이려면 낮게.
  LLM_THINKING_BUDGET  (선택) 구형 Gemini 의 사고 토큰 상한. LEVEL 이 있으면 무시. 비우면 기본값.

제공자를 추가하려면 `_Provider` 를 구현해 `_PROVIDERS` 에 등록하면 된다.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from typing import Iterator, Protocol

import httpx
from dotenv import load_dotenv

__all__ = ["LLM", "LLMError", "LLMResult"]

log = logging.getLogger("citeguard.llm")


class LLMError(RuntimeError):
    """LLM 호출 실패. 백엔드는 이를 LLM_UNAVAILABLE(502)로 매핑한다."""


@dataclass
class LLMResult:
    text: str
    model: str
    finish_reason: str | None = None
    usage: dict = field(default_factory=dict)
    latency_ms: int = 0


class _Provider(Protocol):
    def generate(self, system: str, user: str, *, temperature: float, max_tokens: int) -> LLMResult: ...
    def stream(self, system: str, user: str, *, temperature: float, max_tokens: int) -> Iterator[str]: ...


class _Gemini:
    BASE = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self, model: str, api_key: str, timeout: float):
        self.model, self._key, self.timeout = model, api_key, timeout

    def _body(self, system: str, user: str, temperature: float, max_tokens: int) -> dict:
        cfg: dict = {"temperature": temperature, "maxOutputTokens": max_tokens}
        budget = os.environ.get("LLM_THINKING_BUDGET")
        level = os.environ.get("LLM_THINKING_LEVEL")
        if level:                                       # 최신 계열: minimal | low | medium | high
            cfg["thinkingConfig"] = {"thinkingLevel": level}
        elif budget not in (None, ""):                  # 2.5 계열: 토큰 수
            cfg["thinkingConfig"] = {"thinkingBudget": int(budget)}
        return {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": cfg,
        }

    def _headers(self) -> dict:
        return {"x-goog-api-key": self._key, "content-type": "application/json"}

    @staticmethod
    def _fail(r: httpx.Response) -> LLMError:
        try:
            msg = r.json().get("error", {}).get("message", "")
        except Exception:
            msg = ""
        return LLMError(f"Gemini HTTP {r.status_code}: {msg[:300]}")

    @staticmethod
    def _text(obj: dict) -> str:
        cands = obj.get("candidates") or []
        parts = (cands[0].get("content") or {}).get("parts") or [] if cands else []
        return "".join(p.get("text", "") for p in parts if not p.get("thought"))

    def generate(self, system, user, *, temperature, max_tokens) -> LLMResult:
        url = f"{self.BASE}/{self.model}:generateContent"
        body = self._body(system, user, temperature, max_tokens)
        t0 = time.time()
        retries = int(os.environ.get("LLM_RETRIES", "0"))     # 기본 0: 한도를 아끼려고 자동 재시도 안 함
        for attempt in range(retries + 1):
            try:
                r = httpx.post(url, headers=self._headers(), json=body, timeout=self.timeout)
            except httpx.HTTPError as e:
                raise LLMError(f"Gemini 연결 실패: {type(e).__name__}") from None
            if r.status_code == 200:
                break
            if r.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(1.5)
                continue
            raise self._fail(r)
        obj = r.json()
        cands = obj.get("candidates") or []
        return LLMResult(
            text=self._text(obj), model=self.model,
            finish_reason=cands[0].get("finishReason") if cands else None,
            usage=obj.get("usageMetadata", {}), latency_ms=int((time.time() - t0) * 1000))

    def stream(self, system, user, *, temperature, max_tokens) -> Iterator[str]:
        url = f"{self.BASE}/{self.model}:streamGenerateContent?alt=sse"
        body = self._body(system, user, temperature, max_tokens)
        try:
            with httpx.stream("POST", url, headers=self._headers(), json=body, timeout=self.timeout) as r:
                if r.status_code != 200:
                    r.read()
                    raise self._fail(r)
                for line in r.iter_lines():
                    if line.startswith("data:"):
                        piece = self._text(json.loads(line[5:].strip() or "{}"))
                        if piece:
                            yield piece
        except httpx.HTTPError as e:
            raise LLMError(f"Gemini 스트리밍 실패: {type(e).__name__}") from None


class _Mock:
    """호출 없이 파이프라인을 시험하는 가짜 제공자 (LLM_PROVIDER=mock).
    프롬프트의 `[근거 n] 사건번호: X` 를 그대로 인용한 짧은 답을 만든다."""
    model = "mock"

    def __init__(self, model: str | None, api_key: str | None, timeout: float):
        pass

    @staticmethod
    def _answer(user: str) -> str:
        nos = [n.strip(",") for n in re.findall(r"\[근거 \d+\]\s*사건번호:\s*(\S+)", user)]
        if not nos:
            return "제공된 근거 문서가 없어 판례를 인용할 수 없습니다."
        lines = ["**한눈에 보기**", "[모의 응답] 제공된 판례를 바탕으로 한 1차 안내입니다.", "", "**근거 판례**"]
        lines += [f"- {n} 판결은 비슷한 사고 유형에서 과실 판단의 근거로 참고할 수 있습니다." for n in nos[:3]]
        lines += ["", "본 답변은 법률 자문이 아니며 참고용입니다."]
        return "\n".join(lines)

    def generate(self, system, user, *, temperature, max_tokens) -> LLMResult:
        return LLMResult(text=self._answer(user), model=self.model, finish_reason="STOP")

    def stream(self, system, user, *, temperature, max_tokens) -> Iterator[str]:
        yield from re.findall(r"\S+\s*", self._answer(user))


_PROVIDERS = {"gemini": _Gemini, "mock": _Mock}


class LLM:
    def __init__(self, provider: str | None = None, model: str | None = None,
                 api_key: str | None = None, timeout: float = 60.0):
        load_dotenv()
        name = (provider or os.environ.get("LLM_PROVIDER") or "gemini").lower()
        model = model or os.environ.get("LLM_MODEL")
        key = api_key or os.environ.get("LLM_API_KEY")
        if name not in _PROVIDERS:
            raise LLMError(f"지원하지 않는 LLM_PROVIDER: {name} (가능: {', '.join(_PROVIDERS)})")
        if name != "mock" and (not model or not key):
            raise LLMError("LLM_MODEL / LLM_API_KEY 가 .env 에 없다.")
        self.provider = name
        self._impl: _Provider = _PROVIDERS[name](model, key, timeout)

    @property
    def model(self) -> str:
        return self._impl.model

    def generate(self, system: str, user: str, *, temperature: float = 0.2,
                 max_tokens: int = 4096) -> LLMResult:
        res = self._impl.generate(system, user, temperature=temperature, max_tokens=max_tokens)
        u = res.usage or {}
        log.info("llm model=%s in=%s out=%s thoughts=%s finish=%s ms=%s", res.model,
                 u.get("promptTokenCount"), u.get("candidatesTokenCount"),
                 u.get("thoughtsTokenCount"), res.finish_reason, res.latency_ms)
        return res

    def stream(self, system: str, user: str, *, temperature: float = 0.2,
               max_tokens: int = 4096) -> Iterator[str]:
        return self._impl.stream(system, user, temperature=temperature, max_tokens=max_tokens)
