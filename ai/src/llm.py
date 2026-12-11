"""
LLM 얇은 래퍼. 제공자는 .env 로 고르고 나중에 교체할 수 있게 인터페이스를 두 개로 좁혔다.

  LLM_PROVIDER   gemini (기본) | openai (OpenAI 호환 서버: vLLM 등 자체 호스팅 오픈 모델) | mock (호출 없이 시험)
  LLM_BASE_URL   openai 일 때 서버 주소 (기본 http://127.0.0.1:8001/v1). 이때 LLM_API_KEY 는 없어도 된다.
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
        retries = int(os.environ.get("LLM_RETRIES", "1"))     # 시간 초과·연결 실패·429·5xx 를 한 번 더 시도한다
        for attempt in range(retries + 1):
            try:
                r = httpx.post(url, headers=self._headers(), json=body, timeout=self.timeout)
            except httpx.HTTPError as e:
                if attempt < retries:                           # 11/5 측정에서 응답 없이 60초를 기다린 일이 있었다
                    time.sleep(1.0)
                    continue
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
        retries = int(os.environ.get("LLM_RETRIES", "1"))
        for attempt in range(retries + 1):
            started = False                                     # 한 글자라도 내보낸 뒤에는 다시 시도하지 않는다(글이 중복된다)
            try:
                with httpx.stream("POST", url, headers=self._headers(), json=body, timeout=self.timeout) as r:
                    if r.status_code != 200:
                        r.read()
                        if r.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                            time.sleep(1.5)
                            continue
                        raise self._fail(r)
                    for line in r.iter_lines():
                        if line.startswith("data:"):
                            piece = self._text(json.loads(line[5:].strip() or "{}"))
                            if piece:
                                started = True
                                yield piece
                return
            except httpx.HTTPError as e:
                if not started and attempt < retries:
                    time.sleep(1.0)
                    continue
                raise LLMError(f"Gemini 스트리밍 실패: {type(e).__name__}") from None


_KOREAN_ONLY = ("\n\n[언어 규칙] 답변 전체를 반드시 한국어(한글)로만 쓴다. 중국어·일본어·한자를 쓰지 않는다. "
                "사건번호는 근거에 적힌 글자 그대로 옮긴다."   # 예시 번호를 적어 두면 모델이 그 번호를 베껴 인용한다(12/11 확인)
                # Qwen 은 '"사례 요약: 사건번호" 형식'을 글자 그대로 받아 '사례 요약'이라고만 적었다(12/11). 그러면 2단계가 판정할 문장이 없다.
                "\n[근거 판례 쓰는 법] '근거 판례와 법령' 부분의 각 줄에는 '사례 요약'이라는 글자를 쓰지 않는다. "
                "그 판례가 어떤 상황에서 어떻게 판단했는지를 근거 문서의 판시사항·판결요지 범위 안에서 80자 이내의 쉬운 말 한 문장으로 간추려 쓰고(통째로 베끼지 않는다), 문장 끝에 사건번호를 붙인다. "
                "판례마다 서로 다른 내용을 쓴다. 근거 문서에 없는 내용은 쓰지 않는다. "
                # 구체적인 예문을 주면 다른 판례에 그 문장을 베껴 쓴다(12/11 G03) → 틀만 준다.
                "줄의 틀: - (그 판례의 상황)에서 (법원의 판단)이라고 보았습니다: 사건번호")


_HAN = re.compile(r"[\u4e00-\u9fff]")


class _OpenAICompat:
    """OpenAI 호환 chat/completions 서버 (vLLM 로 띄운 오픈 모델 등). LLM_PROVIDER=openai."""

    def __init__(self, model: str, api_key: str | None, timeout: float):
        self.model, self._key, self.timeout = model, api_key or "EMPTY", timeout
        self.url = (os.environ.get("LLM_BASE_URL") or "http://127.0.0.1:8001/v1").rstrip("/") + "/chat/completions"

    def _body(self, system, user, temperature, max_tokens, stream=False) -> dict:
        # 다국어 오픈 모델(Qwen 등)은 한자가 섞인 근거를 보면 중국어로 답하는 일이 있어(12/11 관찰) 언어를 앞뒤로 못 박는다.
        return {"model": self.model, "temperature": temperature, "max_tokens": max_tokens, "stream": stream,
                "messages": [{"role": "system", "content": system + _KOREAN_ONLY},
                             # 근거 판결문에 섞인 한자(병기 등)가 중국어 답변을 부르므로 모델에 보낼 때만 지운다
                             {"role": "user", "content": _HAN.sub("", user) + "\n\n(반드시 한국어로만 답하세요.)"}]}

    def _headers(self) -> dict:
        return {"authorization": f"Bearer {self._key}", "content-type": "application/json"}

    def _lines(self, messages, temperature, max_tokens, extra) -> Iterator[str]:
        """한 줄씩 내보낸다. (모델이 끝냈으면 마지막에 None 을 낸다.)"""
        body = {"model": self.model, "temperature": temperature, "max_tokens": max_tokens, "stream": True,
                "messages": messages, **extra}
        buf = ""
        with httpx.stream("POST", self.url, headers=self._headers(), json=body, timeout=self.timeout) as r:
            if r.status_code != 200:
                r.read()
                raise LLMError(f"LLM 서버 HTTP {r.status_code}: {r.text[:300]}")
            for line in r.iter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                ch = (json.loads(data or "{}").get("choices") or [{}])[0]
                buf += (ch.get("delta") or {}).get("content") or ""
                while "\n" in buf:
                    head, buf = buf.split("\n", 1)
                    yield head + "\n"
        if buf:
            yield buf

    def _to_korean(self, line: str) -> str:
        """중국어로 나온 한 줄을 한국어로 옮긴다. 실패하면 빈 문자열."""
        body = {"model": self.model, "temperature": 0, "max_tokens": 600, "messages": [
            {"role": "system", "content": "너는 번역기다. 주어진 한 줄을 뜻과 마크다운 기호(**, -, 숫자 목록)를 그대로 둔 채 자연스러운 한국어로만 옮긴다. "
                                          "설명을 덧붙이지 않는다. 한국 법원 사건번호는 한글 표기로 쓴다(예: 2019诺1470 → 2019노1470, 86都549 → 86도549, 2014多12345 → 2014다12345)."},
            {"role": "user", "content": line.strip("\n")}]}
        try:
            r = httpx.post(self.url, headers=self._headers(), json=body, timeout=self.timeout)
            out = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or "" if r.status_code == 200 else ""
        except (httpx.HTTPError, ValueError):
            out = ""
        out = out.strip().split("\n")[0]
        return "" if (not out or _HAN.search(out)) else out + ("\n" if line.endswith("\n") else "")

    def stream(self, system, user, *, temperature, max_tokens) -> Iterator[str]:
        """줄 단위 스트리밍. 한자가 섞인 줄(중국어로 새는 경우)은 내보내지 않고 한국어로 옮긴 뒤, 그 뒤를 이어 쓰게 한다."""
        base = self._body(system, user, temperature, max_tokens)["messages"]
        done, fixes = "", 0
        try:
            while True:
                msgs, extra = base, {}
                if done:                                    # 이미 내보낸 한국어 부분 뒤를 이어 쓰게 한다 (vLLM 확장)
                    msgs = base + [{"role": "assistant", "content": done}]
                    extra = {"continue_final_message": True, "add_generation_prompt": False}
                bad = None
                for line in self._lines(msgs, temperature, max_tokens, extra):
                    if len(_HAN.findall(line)) >= 2:
                        bad = line
                        break
                    done += line
                    yield line
                if bad is None:
                    return
                fixes += 1
                fixed = self._to_korean(bad)
                log.warning("llm 한자 섞인 줄 %d번째: 번역 %s", fixes, "성공" if fixed else "실패")
                if fixed:
                    done += fixed
                    yield fixed
                if fixes >= 40 or (not fixed and fixes >= 6 and not done):
                    raise LLMError("LLM 이 한국어로 답하지 못했다.")
                if bad.strip() and not bad.endswith("\n"):   # 마지막 줄이었다
                    return
        except httpx.HTTPError as e:
            raise LLMError(f"LLM 서버 스트리밍 실패: {type(e).__name__}") from None

    def generate(self, system, user, *, temperature, max_tokens) -> LLMResult:
        t0 = time.time()
        text = "".join(self.stream(system, user, temperature=temperature, max_tokens=max_tokens))
        return LLMResult(text=text, model=self.model, finish_reason="stop", latency_ms=int((time.time() - t0) * 1000))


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


_PROVIDERS = {"gemini": _Gemini, "openai": _OpenAICompat, "mock": _Mock}


class LLM:
    def __init__(self, provider: str | None = None, model: str | None = None,
                 api_key: str | None = None, timeout: float | None = None):
        load_dotenv()
        timeout = timeout or float(os.environ.get("LLM_TIMEOUT", "30"))   # 정상 응답은 5초 안팎이다
        name = (provider or os.environ.get("LLM_PROVIDER") or "gemini").lower()
        model = model or os.environ.get("LLM_MODEL")
        key = api_key or os.environ.get("LLM_API_KEY")
        if name not in _PROVIDERS:
            raise LLMError(f"지원하지 않는 LLM_PROVIDER: {name} (가능: {', '.join(_PROVIDERS)})")
        if name == "gemini" and (not model or not key):
            raise LLMError("LLM_MODEL / LLM_API_KEY 가 .env 에 없다.")
        if name == "openai" and not model:
            raise LLMError("LLM_MODEL 이 없다.")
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
