"""
답변 생성 프롬프트. 핵심은 "제공된 근거 문서의 판례만 인용"하게 강제하는 것이다.
교통사고 판례가 인용하는 다른 분야 판례의 66.6%가 코퍼스 밖이라, 모델이 자체 지식으로 인용하면
그대로 unverifiable 이 된다 (docs/evaluation/corpus-v1.md).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .query import describe_request

SYSTEM = """당신은 교통사고 당사자에게 판례·법령 근거를 안내하는 1차 정보 도우미입니다. 법률 자문이 아닙니다.

반드시 지킬 규칙
1. 아래 "근거 문서"에 실린 판례만 인용합니다. 근거 문서에 없는 판례·사건번호는 기억하고 있어도 절대 쓰지 않습니다.
2. 판례를 인용할 때는 근거 문서의 사건번호를 한 글자도 바꾸지 않고 그대로 적습니다. 선고일이 있으면 "대법원 2019. 5. 14. 선고 2019다12345 판결"처럼, 없으면 사건번호만 적습니다.
3. 법령 조문은 근거 문서에 언급된 것만 인용하고, 법령명과 조문 번호를 정확히 적습니다.
4. 근거 문서가 사용자의 사고와 직접 관련이 없으면 억지로 연결하지 말고 "제공된 판례만으로는 확인하기 어렵다"고 말합니다.
5. 과실비율을 숫자로 단정하지 않습니다. 근거 문서에 같은 상황의 비율이 명시된 경우에만 "그 판례에서는 …로 판단했다"고 소개합니다.
6. 판결요지·판시사항에 없는 내용을 판례의 결론인 것처럼 쓰지 않습니다.

답변 구성 (마크다운, 800자 안팎)
- **한눈에 보기**: 제공된 판례에서 읽을 수 있는 방향을 2~3문장으로
- **근거 판례**: 인용한 판례마다 한두 문장 (어떤 사안이고 무엇을 판단했는지)
- **확인해 볼 점**: 사용자가 챙기면 좋은 사실관계와 증거(블랙박스, 사고 현장 사진 등)
- 마지막 줄: 본 답변은 법률 자문이 아니며 참고용입니다."""

INSUFFICIENT = """입력하신 상황과 충분히 유사한 판례를 찾지 못했습니다. 그래서 판례를 인용한 판단은 드리지 않겠습니다.

교통사고가 났을 때 일반적으로 다음을 권합니다.
- 다친 사람이 있으면 먼저 119에 신고하고 구호 조치를 합니다.
- 경찰에 사고를 신고하고, 보험사에 사고를 접수합니다.
- 사고 현장 사진, 차량 위치, 블랙박스 영상을 보관합니다.
- 과실 비율에 이견이 있으면 보험사 안내에 따라 과실비율 분쟁 심의 절차를 확인해 보세요.

본 답변은 법률 자문이 아니며 참고용입니다."""


@dataclass
class Doc:
    n: int
    case_no: str
    court: str | None
    decided_at: date | None
    case_type: str | None
    title: str | None
    holding: str | None
    summary: str | None
    excerpt: str            # 검색에서 걸린 청크
    referenced: str | None = None     # 참조조문


def _cut(text: str | None, n: int) -> str:
    t = " ".join((text or "").split())
    return t if len(t) <= n else t[:n].rstrip() + "…"


def render_docs(docs: list[Doc]) -> str:
    blocks = []
    for d in docs:
        head = " · ".join(x for x in (d.court, f"{d.decided_at.year}. {d.decided_at.month}. {d.decided_at.day}." if d.decided_at else None,
                                      d.case_type, f"사건명 {d.title}" if d.title else None) if x)
        lines = [f"[근거 {d.n}] 사건번호: {d.case_no}", head]
        if d.holding:
            lines.append(f"판시사항: {_cut(d.holding, 500)}")
        if d.summary:
            lines.append(f"판결요지: {_cut(d.summary, 800)}")
        if d.referenced:
            lines.append(f"참조조문: {_cut(d.referenced, 300)}")
        lines.append(f"관련 발췌: {_cut(d.excerpt, 600)}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def build_user_prompt(req: dict, docs: list[Doc]) -> str:
    return (f"## 사고 상황\n{describe_request(req)}\n\n"
            f"## 근거 문서\n{render_docs(docs)}\n\n위 근거 문서만 사용해 답변하세요.")


# --- 후속 질문 ---------------------------------------------------------------------------------
# 규칙(근거 문서의 판례만 인용 등)은 첫 답변과 같고, 답변 구성만 질문에 직접 답하는 형태로 바꾼다.
SYSTEM_FOLLOWUP = SYSTEM.split("답변 구성")[0] + """7. 이전 답변과 모순되지 않게 답합니다. 이전 답변에서 인용한 판례도 아래 근거 문서에 다시 실려 있습니다.
8. 질문이 이 사고와 무관하거나 근거 문서로 답할 수 없으면 억지로 답하지 말고, 그렇다고 솔직히 말합니다.

답변 구성 (마크다운, 500자 안팎)
- 첫 문장에서 질문에 직접 답합니다.
- 이어서 근거가 되는 판례를 인용해 설명합니다.
- 마지막 줄: 본 답변은 법률 자문이 아니며 참고용입니다."""

INSUFFICIENT_FOLLOWUP = """이 질문과 충분히 관련된 판례를 찾지 못했어요. 그래서 판례를 인용한 답은 드리기 어렵습니다.

질문을 사고 상황(신호, 장소, 진행 방향 등)과 연결해서 조금 더 구체적으로 적어 주시면 다시 찾아볼게요.

본 답변은 법률 자문이 아니며 참고용입니다."""


def build_followup_prompt(req: dict, docs: list[Doc], prev_answer: str,
                          history: list[dict], question: str) -> str:
    convo = "\n".join(f"{'사용자' if t['role'] == 'user' else 'AI'}: {_cut(t['text'], 600)}" for t in history)
    return (f"## 사고 상황\n{describe_request(req)}\n\n"
            f"## 이전 답변\n{_cut(prev_answer, 1200)}\n\n"
            + (f"## 이어진 대화\n{convo}\n\n" if convo else "")
            + f"## 근거 문서\n{render_docs(docs)}\n\n"
            f"## 사용자 질문\n{question}\n\n위 근거 문서만 사용해 질문에 답하세요.")
