"""
후속 질문용 도구 호출 하네스 (FOLLOWUP_MODE=agent, LLM_PROVIDER=openai 일 때만).

기존 후속 질문(pipeline.run_followup)은 어떤 질문이든 판례를 다시 검색해 "근거 문서만으로 답하라"고 시켰다.
그래서 "보험사에 뭐라고 해요?" 같은 질문에도 판례를 풀어 설명하는 답만 나왔다.

여기서는 모델이 평소에는 자유롭게 답하고, 법적 판단이 필요하다고 스스로 판단하면 도구를 부른다.
  search_cases(query)            우리 검색(벡터+태그+리랭커)으로 판례 5건
  get_statute(law_name, article) DB 의 조문 원문
모델이 도구 없이 법적 판단을 말하면(근거 없는 법적 판단 검사) 검색을 강제로 돌려 다시 쓰게 한다.
답변에 나온 인용은 지금처럼 Citation Gate(실존·정합성)가 검사한다.
"""

from __future__ import annotations

import json
import logging
import re
import time

import httpx
import psycopg

from .db import get_dsn
from .llm import LLM, LLMError, _HAN, _OpenAICompat
from .prompt import _cut, render_docs
from .query import Query, _domain_terms, build_query, describe_request

log = logging.getLogger("citeguard.agent")

MAX_TOOL_ROUNDS = 3

SYSTEM_AGENT = """당신은 CiteGuard 의 교통사고 판례 안내 도우미입니다. 사용자는 자기 사고에 대한 첫 답변을 이미 받았고, 이어서 질문합니다.
상용 AI 비서처럼 자연스럽고 친절한 한국어로, 질문에 맞는 길이로 답합니다(보통 200~500자). 정해진 틀은 없고 필요할 때만 목록을 씁니다. 첫 문장에서 질문에 바로 답합니다.
판례를 근거로 댈 때는 판례를 나열하지 말고, 사용자의 상황에 그 판례가 왜 해당하는지를 문장 안에서 설명합니다.

도구
- search_cases: 법적 판단(누구 과실이 큰지, 책임·처벌 여부, 어떤 조건이면 결론이 달라지는지 등)을 새로 말해야 하는데 '이미 확인된 판례'만으로 답할 수 없을 때 부릅니다. 검색 문장에는 사고 상황의 핵심(장소, 신호, 진행 방향, 상대)과 쟁점을 함께 넣습니다.
- get_statute: 법 조문의 내용을 설명해야 할 때 부릅니다.

규칙
1. 판례·법령의 내용이나 법적 결론을 말할 때는 '이미 확인된 판례'나 도구 결과에 있는 내용만 근거로 삼고, 그 문장 끝에 괄호로 사건번호를 근거 문서에 적힌 글자 그대로 붙입니다.
2. 근거 문서에 없는 사건번호나 조문을 만들어 내지 않습니다.
3. 과실비율 숫자와 처벌 수위는 근거에 적혀 있을 때만 말합니다. 근거가 없으면 "확인된 판례만으로는 단정하기 어렵다"고 말합니다.
4. 인사, 용어 풀이, 이전 답변을 쉽게 다시 설명하기, 보험 접수·신고 같은 절차 안내는 도구 없이 바로 답해도 됩니다. 이때 새로운 법적 결론을 단정하지 않습니다.
5. 사용자가 입력하지 않은 사실은 단정하지 않습니다. 사고와 무관한 질문은 짧게 답하고 상담으로 돌아옵니다.
6. 답변 전체를 한국어(한글)로만 씁니다. 한자·중국어를 쓰지 않습니다.
7. 면책 문구("본 답변은 법률 자문이 아니며 …")는 화면에 따로 표시되므로 답변에 쓰지 않습니다.
8. 첫 답변의 틀을 되풀이하지 않습니다. "당신의 경우", "판례와 법령을 종합하면", "근거 판례와 법령", "확인해 볼 점" 같은 제목을 쓰지 않고, "문장: 사건번호" 꼴의 나열도 쓰지 않습니다. 같은 내용을 두 번 쓰지 않습니다."""

TOOLS = [
    {"type": "function", "function": {
        "name": "search_cases",
        "description": "교통사고 판례를 검색한다. 법적 판단에 근거가 필요할 때 부른다. 판례 5건의 판시사항·판결요지를 돌려준다.",
        "parameters": {"type": "object", "required": ["query"], "properties": {
            "query": {"type": "string", "description": "사고 상황의 핵심과 쟁점을 담은 한국어 검색 문장"}}}}},
    {"type": "function", "function": {
        "name": "get_statute",
        "description": "법령 조문 원문을 가져온다 (도로교통법, 교통사고처리 특례법, 민법 등).",
        "parameters": {"type": "object", "required": ["law_name", "article"], "properties": {
            "law_name": {"type": "string", "description": "법령 이름. 예: 도로교통법"},
            "article": {"type": "string", "description": "조문. 예: 제25조"}}}}},
]

# 인용 없이 나오면 안 되는 법적 판단 표현 (근거 없는 법적 판단 검사)
_LEGAL = re.compile(r"과실\s*(비율)?(이|은|도)\s*\S{0,6}\s*(증가|감소|줄|늘|높|낮|커|작)|(불리|유리)(한|하|할)|\d+\s*(%|퍼센트)|\d+\s*대\s*\d+|징역|벌금|처벌(을|이|받)|과실\s*비율(은|이)\s*\S*\s*\d"
                    r"|과실이\s*(더\s*)?(크|큽|많|인정|없)|책임이\s*(더\s*)?(있|없|인정|크|큽|줄|가벼|무거)"
                    r"|판례(는|에서는|상|에\s*따르면)|법원은|대법원은")
# 질문 자체가 법적 판단을 묻는 경우: 모델 판단을 기다리지 않고 먼저 검색해 근거를 쥐여 준다 (12/11 시험에서 대화 중에는 모델이 검색을 건너뛰는 일이 잦았다)
_LEGAL_Q = re.compile(r"과실|책임|불리|유리|처벌|벌금|형사|민사|배상|합의|위반|판례|비율|잘못|보상|면책|구속|기소|벌점|면허")
_CASE_NO = re.compile(r"\d{2,4}\s*[가-힣]{1,3}\s*\d{2,7}")


_STATUTE_REF = re.compile(r"제\s*\d+\s*조")
_HEDGE = re.compile(r"단정하기 어렵|확인된 판례(만으로는|가 없)|판례로는 확인")


_HEAD = re.compile(r"^\s*(?:[-*•]\s*)?(?:#+\s*)?\**\s*(당신의 경우|당신의 상황|판례와 법령을 종합하면|판례와 법령|근거 판례와 법령|확인해 ?볼 ?점)\s*\**\s*:?\s*$")
_TAIL_CITE = re.compile(r"\s*:\s*((?:\d{2,4}[가-힣]{1,3}\d{2,7})(?:\s*,\s*(?:\d{2,4}[가-힣]{1,3})?\d{2,7})*)\s*\.?\s*$")


def _tidy(answer: str) -> str:
    """이어지는 답변이 첫 답변의 틀을 따라 한 부분을 걷어 낸다.
    제목 줄(판례와 법령을 종합하면, 근거 판례와 법령 등)을 지우고, 같은 줄이 두 번 나오면 뒤의 것을 지우고,
    '문장: 사건번호' 꼴은 '문장 (사건번호)' 로 바꾼다. 내용과 사건번호는 건드리지 않는다."""
    out, seen = [], set()
    for ln in answer.split("\n"):
        if _HEAD.match(ln):
            continue
        ln = _TAIL_CITE.sub(lambda m: " (" + m.group(1) + ")", ln)
        key = re.sub(r"[\s*•\-]+", "", ln)
        if len(key) >= 20:
            if key in seen:
                continue
            seen.add(key)
        out.append(ln)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def _ungrounded(answer: str) -> list[str]:
    """법적 판단이 담겼는데 사건번호도 조문도 없는 줄. '단정하기 어렵다'고 한 줄은 통과시킨다."""
    out = []
    for ln in answer.split("\n"):
        t = ln.strip()
        if len(t) < 12 or not _LEGAL.search(t):
            continue
        if _CASE_NO.search(t) or _STATUTE_REF.search(t) or _HEDGE.search(t):
            continue
        out.append(t)
    return out


def _chat(impl: _OpenAICompat, messages: list[dict], *, tools=None, temperature=0.3, max_tokens=700) -> dict:
    body = {"model": impl.model, "temperature": temperature, "max_tokens": max_tokens, "messages": messages}
    if tools:
        body.update(tools=tools, tool_choice="auto")
    try:
        r = httpx.post(impl.url, headers=impl._headers(), json=body, timeout=impl.timeout)
    except httpx.HTTPError as e:
        raise LLMError(f"LLM 서버 연결 실패: {type(e).__name__}") from None
    if r.status_code != 200:
        raise LLMError(f"LLM 서버 HTTP {r.status_code}: {r.text[:300]}")
    return (r.json().get("choices") or [{}])[0].get("message") or {}


def _korean(impl: _OpenAICompat, text: str) -> str:
    """한자가 섞인 줄만 한국어로 옮긴다."""
    out = []
    for line in text.split("\n"):
        if len(_HAN.findall(line)) >= 2:
            line = impl._to_korean(line).rstrip("\n")
        out.append(line)
    return "\n".join(out)


def _statute(law_name: str, article: str) -> tuple[str, str | None]:
    key = re.sub(r"\s", "", f"{law_name}{article}")
    with psycopg.connect(get_dsn()) as conn:
        row = conn.execute("SELECT ref_key, law_name, article_no, content FROM statutes WHERE ref_key = %s "
                           "OR ref_key LIKE %s ORDER BY length(ref_key) LIMIT 1", (key, key + "제%")).fetchone()   # 그 조의 항·호만. 제5조가 제5조의2·제50조로 넘어가지 않게
    if not row:
        return f"'{law_name} {article}' 조문은 자료에 없습니다. 이 조문의 내용을 단정해서 말하지 마세요.", None
    return f"[조문] {row[1]} {row[2]}\n{_cut(row[3], 1500)}", row[0]


def run_followup_agent(req: dict, prev_answer: str, history: list[dict], question: str):
    from . import pipeline as P                      # 순환 import 를 피한다

    llm = LLM()
    impl = llm._impl
    if not isinstance(impl, _OpenAICompat):          # 도구 호출은 자체 호스팅 모델에서만 켠다
        return P.run_followup(req, prev_answer, history, question, _agent=False)

    t0, t = time.time(), {}
    base = build_query(req)
    prior = P._prior_cases(prev_answer, set())
    hits, statute_keys, tool_log = list(prior), [], []
    known = render_docs(P._load_docs(prior)) if prior else "(없음)"

    messages = [{"role": "system", "content": SYSTEM_AGENT},
                {"role": "user", "content": f"## 사고 상황\n{describe_request(req)}\n\n## 이미 확인된 판례 (첫 답변이 인용한 것)\n{known}"},
                {"role": "assistant", "content": _cut(prev_answer, 1500)}]
    for h in history:
        messages.append({"role": "user" if h["role"] == "user" else "assistant", "content": _cut(h["text"], 800)})
    messages.append({"role": "user", "content": question})

    def search(query: str) -> str:
        q = Query(text=query, terms=_domain_terms(query) or base.terms)
        _, found, _, _ = P._retrieve(req, q)
        new = [h for h in found if h.case_id not in {x.case_id for x in hits}]
        hits.extend(new)
        if not found:
            return "관련 판례를 찾지 못했습니다. 판례를 근거로 한 판단은 하지 말고, 확인된 판례가 없다고 말하세요."
        return "## 검색된 판례\n" + render_docs(P._load_docs(found))

    if _LEGAL_Q.search(question):                    # 법적 판단을 묻는 질문은 먼저 검색해 도구 결과처럼 넣는다
        query = f"{question} ({_cut(base.text, 200)})"
        call = {"id": "pre_search", "type": "function",
                "function": {"name": "search_cases", "arguments": json.dumps({"query": query}, ensure_ascii=False)}}
        messages.append({"role": "assistant", "content": "", "tool_calls": [call]})
        messages.append({"role": "tool", "tool_call_id": "pre_search", "content": search(query)})
        tool_log.append({"tool": "search_cases", "args": {"query": query}, "pre": True})

    answer = ""
    for _ in range(MAX_TOOL_ROUNDS + 1):
        msg = _chat(impl, messages, tools=TOOLS)
        calls = msg.get("tool_calls") or []
        if not calls:
            answer = msg.get("content") or ""
            break
        messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls})
        for c in calls:
            name = (c.get("function") or {}).get("name")
            try:
                args = json.loads((c.get("function") or {}).get("arguments") or "{}")
            except ValueError:
                args = {}
            if name == "search_cases":
                out = search(str(args.get("query") or question))
            elif name == "get_statute":
                out, key = _statute(str(args.get("law_name") or ""), str(args.get("article") or ""))
                if key:
                    statute_keys.append(key)
            else:
                out = "알 수 없는 도구입니다."
            tool_log.append({"tool": name, "args": args})
            messages.append({"role": "tool", "tool_call_id": c.get("id"), "content": out})
    else:                                            # 도구만 계속 부르면 도구 없이 마무리하게 한다
        answer = _chat(impl, messages).get("content") or ""

    # 인용 강제 검사 (줄 단위): 법적 판단이 담긴 줄에 사건번호·조문이 없으면 그대로 내보내지 않는다.
    #  ① 아직 검색을 안 했으면 검색한다 ② 걸린 줄만 근거를 붙여 고쳐 쓰게 한다 ③ 붙인 판례가 그 내용을 담고 있는지 검사기에게 묻는다
    #  ④ 통과하지 못한 줄은 '단정하기 어렵다'로 바꾼다.
    # 답변 전체를 다시 쓰게 하면 첫 답변 형식으로 돌아가거나 같은 사건번호를 모든 문장에 붙였다(12/11 시험) → 줄 단위로만 고친다.
    # (후속 답변은 완성본을 한 번에 보내므로, 생성 도중에 끊는 것과 사용자에게 보이는 결과는 같다.)
    forced, fixed, hedged = False, [], []
    answer = _tidy(answer)
    bad = _ungrounded(answer)
    if bad:
        if not any(x["tool"] == "search_cases" for x in tool_log):
            forced = True
            search(f"{question} ({_cut(base.text, 200)})")
            tool_log.append({"tool": "search_cases", "args": {"query": question}, "forced": True})
        docs_now = P._load_docs(hits) if hits else []
        blocks = {re.sub(r"[^0-9가-힣]", "", d.case_no.split(",")[0]): render_docs([d]) for d in docs_now}
        evidence = render_docs(docs_now) if docs_now else ""

        def fix(line: str) -> str | None:
            if not evidence:
                return None
            out = (_chat(impl, [
                {"role": "system", "content": "너는 법률 답변 교정기다. [근거]에 적힌 내용만으로 [문장]을 고쳐 쓴다. "
                                              "근거의 어느 판례가 그 내용을 실제로 담고 있으면, 그 판례가 말한 범위로 문장을 고치고 끝에 (사건번호)를 붙여 한 줄로 답한다. "
                                              "담고 있는 판례가 없으면 '없음'이라고만 답한다. 설명을 덧붙이지 않는다. 한국어만 쓴다."},
                {"role": "user", "content": f"[근거]\n{evidence[:9000]}\n\n[문장]\n{line}"}], temperature=0, max_tokens=200)
                   .get("content") or "").strip().split("\n")[0]
            m = _CASE_NO.search(out)
            if not m or out.startswith("없음"):
                return None
            block = blocks.get(re.sub(r"[^0-9가-힣]", "", m.group(0)))
            if not block:
                return None
            verdict = (_chat(impl, [
                {"role": "system", "content": "너는 법률 답변 검사기다. [근거]만 보고 [주장]이 근거에 적힌 내용으로 뒷받침되는지 판정한다. 네 법률 지식은 쓰지 않는다. "
                                              "근거에 그 내용이 있거나 바로 따라 나오면 SUPPORTED, 근거에 없으면 UNSUPPORTED, 근거와 반대면 CONTRADICTED. 한 단어로만 답한다."},
                {"role": "user", "content": f"[근거]\n{block}\n\n[주장]\n{out}"}], temperature=0, max_tokens=8).get("content") or "").upper()
            return out if ("SUPPORTED" in verdict and "UNSUP" not in verdict) else None

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(4) as ex:
            results = dict(zip(bad, ex.map(fix, bad)))
        lines, said = [], False
        for ln in answer.split("\n"):
            tx = ln.strip()
            if tx in results:
                repl = results[tx]
                if repl:
                    fixed.append(tx)
                    lines.append(ln.replace(tx, repl))
                else:
                    hedged.append(tx)
                    if not said:                       # 같은 안내를 여러 번 반복하지 않는다
                        lines.append("확인된 판례만으로는 한마디로 단정하기 어렵습니다. 판례에서 확인되는 내용은 다음과 같습니다."
                                     if not any(x.strip() for x in lines) else "이 부분은 확인된 판례만으로는 단정하기 어렵습니다.")
                        said = True
            else:
                lines.append(ln)
        answer = "\n".join(lines)
    answer = _korean(impl, answer).strip()

    t["llm"] = time.time() - t0
    docs = P._load_docs(hits) if hits else []
    out = P._assemble(answer, hits, docs, Query(text=question, terms=[]), len(hits), impl.model, t)
    for c in out.raw_citations:                      # 도구로 가져온 조문은 근거 안 인용으로 본다
        if c["ref_type"] != "court_case" and any(c["ref_no"].startswith(k) or k.startswith(c["ref_no"]) for k in statute_keys):
            c["in_context"] = True
    t["total"] = time.time() - t0
    t["tool_calls"] = len(tool_log)
    log.info("followup agent tools=%s forced=%s fixed=%d hedged=%d cites=%d sec=%.1f", [x["tool"] for x in tool_log], forced, len(fixed), len(hedged),
             len(out.raw_citations), t["total"])
    out.agent = {"tools": tool_log, "forced_search": forced, "fixed": fixed, "hedged": hedged}
    return out
