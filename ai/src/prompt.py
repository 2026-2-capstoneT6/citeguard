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
7. 근거 문서 머리줄의 사건 종류(민사·형사)를 구분합니다. 민사는 손해배상과 책임의 범위, 형사는 처벌 여부를 다룬 판결입니다. 서로 바꿔 말하지 않고, 둘을 함께 쓸 때는 "민사 판례에서는 …, 형사 판례에서는 …"처럼 밝힙니다.
8. 사용자가 입력하지 않았거나 '모름'이라고 한 사실(신호 위반 여부, 먼저 진입한 쪽 등)은 단정하지 않고 "…에 따라 달라질 수 있다"고 말합니다.

답변 구성 (마크다운, 900자 안팎). 제목은 아래 문구 그대로, 굵은 글씨 한 줄로 씁니다.
**당신의 경우**
- 입력된 사고 상황을 짚고, 제공된 판례에서 이런 상황이 어떻게 다뤄지는 경향인지 2~3문장으로 씁니다.
- 사용자의 상황에 해당하는 표현과 핵심 결론은 **굵게** 씁니다. 판례 번호는 여기에 쓰지 않습니다.
**판례와 법령을 종합하면**
- 근거 문서에서 읽히는 경향을 불릿 2~4개로 씁니다. 불릿마다 어떤 조건(신호, 진행 방향 등)일 때 어떻다는 식으로 조건을 먼저 밝힙니다.
**근거 판례와 법령**
- 위 경향마다 한 줄씩, 근거가 된 사례를 "사례 요약: 사건번호" 형식으로 씁니다. 판례 번호는 이 부분에서만 풀어서 인용합니다.
**확인해 볼 점**
- 사용자가 챙기면 좋은 사실관계와 증거(블랙박스, 사고 현장 사진 등)를 불릿으로 씁니다.
면책 문구("본 답변은 법률 자문이 아니며 …")는 화면에 따로 표시되므로 답변에 쓰지 않습니다."""

INSUFFICIENT = """입력하신 상황과 충분히 유사한 판례를 찾지 못했습니다. 그래서 판례를 인용한 판단은 드리지 않겠습니다.

교통사고가 났을 때 일반적으로 다음을 권합니다.
- 다친 사람이 있으면 먼저 119에 신고하고 구호 조치를 합니다.
- 경찰에 사고를 신고하고, 보험사에 사고를 접수합니다.
- 사고 현장 사진, 차량 위치, 블랙박스 영상을 보관합니다.
- 과실 비율에 이견이 있으면 보험사 안내에 따라 과실비율 분쟁 심의 절차를 확인해 보세요."""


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
SYSTEM_FOLLOWUP = SYSTEM.split("답변 구성")[0] + """9. 이전 답변과 모순되지 않게 답합니다. 이전 답변에서 인용한 판례도 아래 근거 문서에 다시 실려 있습니다.
10. 질문이 이 사고와 무관하거나 근거 문서로 답할 수 없으면 억지로 답하지 말고, 그렇다고 솔직히 말합니다.

답변 구성 (마크다운, 500자 안팎)
- 첫 문장에서 질문에 직접 답합니다.
- 이어서 근거가 되는 판례를 인용해 설명합니다.
- 면책 문구("본 답변은 법률 자문이 아니며 …")는 화면에 따로 표시되므로 답변에 쓰지 않습니다."""

INSUFFICIENT_FOLLOWUP = """이 질문과 충분히 관련된 판례를 찾지 못했어요. 그래서 판례를 인용한 답은 드리기 어렵습니다.

질문을 사고 상황(신호, 장소, 진행 방향 등)과 연결해서 조금 더 구체적으로 적어 주시면 다시 찾아볼게요."""


def build_followup_prompt(req: dict, docs: list[Doc], prev_answer: str,
                          history: list[dict], question: str) -> str:
    convo = "\n".join(f"{'사용자' if t['role'] == 'user' else 'AI'}: {_cut(t['text'], 600)}" for t in history)
    return (f"## 사고 상황\n{describe_request(req)}\n\n"
            f"## 이전 답변\n{_cut(prev_answer, 1200)}\n\n"
            + (f"## 이어진 대화\n{convo}\n\n" if convo else "")
            + f"## 근거 문서\n{render_docs(docs)}\n\n"
            f"## 사용자 질문\n{question}\n\n위 근거 문서만 사용해 질문에 답하세요.")
