"""
인용 추출 — Citation Gate 1단계의 앞부분.

답변 텍스트에서 사건번호와 법조문을 뽑아 정규화한다.
DB 대조는 backend가 수행하고, 여기서는 "무엇을 인용했는가"만 판정한다.

설계 근거는 전부 실제 판례 1,626건의 참조판례 필드를 대조해 얻었다.
(ai/scripts/inspect_corpus.py 참조)

  - 연도는 2~4자리다. 90년대 이전은 `98도549`, 단기 표기는 `4293민상104`.
    `\\d{4}`로 쓰면 실측 기준 18.5%를 놓친다.
  - 부호는 1~3글자. `다카`(758건), `헌바` 같은 2글자가 흔하다.
  - 부호와 번호 사이에 공백이 끼기도 한다. `87다카 1926`.
  - 판례공보 표기 `공653호13679`가 사건번호처럼 생겼다. 반드시 먼저 제거한다.
"""

from __future__ import annotations

import re

__all__ = ["strip_html", "extract_case_numbers", "extract_statutes",
           "extract_citations", "normalize_case_no", "normalize_statute"]

# --- 전처리 -----------------------------------------------------------------
_BR = re.compile(r"<br\s*/?>", re.I)
_TAG = re.compile(r"</?[a-zA-Z][^>]*>")

# 판례공보·판례집 표기. 사건번호와 형태가 겹쳐 오탐을 만든다.
#   (공1998상, 1416) / 공653호13679 / (헌공143, 22) / 집28③민217
_REPORTER = re.compile(
    r"\(\s*(?:공|헌공|집|요민|요형|요특|민판집|판례집)[^)]*\)"   # 괄호로 묶인 것
    r"|(?:공|헌공)\s*\d+\s*호\s*\d+"                          # 공653호13679
    r"|집\s*\d+[①-⑳]?\s*[가-힣]?\s*\d+"                       # 집28③민217
)

# --- 사건번호 ---------------------------------------------------------------
#   연도 2~4자리 + 부호 1~3글자 + (공백 허용) + 일련번호
_CASE_NO = re.compile(r"(?<![\d가-힣])(\d{2,4})\s*([가-힣]{1,3})\s*(\d+)")

# 부호로 올 수 없는 말. 두 종류의 오탐을 막는다.
#   ① 공보·면수 표기      `공653호13679` → 부호 자리에 '호'
#   ② 마침표 없는 날짜    `1986.3.10 선고 85다카538` → '10 선고 85'가 사건번호처럼 보인다
#   ③ 범위 표기          `50 또는 60%`, `30에서 80%` → '또는'·'에서' (LLM 답변에서 실측)
# 실측 1,626건에서 '선고' 46건, '판결' 1건이 이 경로로 잘못 잡혔다.
_NOT_A_CODE = {
    "선고", "판결", "결정", "전원재판부",
    "호", "호증", "면", "집", "권", "쪽",
    "항", "조", "년", "월", "일", "및", "등", "외", "제", "부",
    "또는", "내지", "에서", "이나", "부터", "까지",
}

# --- 법조문 -----------------------------------------------------------------
# 법령명은 정규식만으로 왼쪽 경계를 못 잡는다. `자동차손해배상 보장법`처럼 공백이
# 들어가는데, 앞 단어가 법령명의 일부인지("자동차손해배상") 그냥 조사인지("따라")
# 구분할 방법이 문자열 안에 없기 때문이다.
#   → 조문 위치를 먼저 찾고, 그 앞을 알려진 법령명 사전과 긴 것부터 대조한다.
#   → 사전에 없으면 공백 없는 단일 토큰으로 폴백한다.
_ARTICLE = re.compile(
    r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?"          # 가지 조문은 '제5조의2' 순서다
    r"(?:\s*제\s*(\d+)\s*항)?"
    r"(?:\s*제\s*(\d+)\s*호)?"
)
_LAW_TAIL = re.compile(r"([가-힣]{2,20}(?:법률|법))(?:\s*(시행령|시행규칙))?\s*$")

# 교통사고 도메인에서 실제로 인용되는 법령. 공백이 들어가는 이름만 있으면 된다.
# statutes 테이블이 채워지면 그 law_name 목록으로 대체한다.
KNOWN_LAWS = (
    "자동차손해배상 보장법",
    "교통사고처리 특례법",
    "특정범죄 가중처벌 등에 관한 법률",
    "도로교통법",
    "자동차관리법",
    "보험업법",
    "민법",
    "형법",
    "상법",
    "민사소송법",
    "형사소송법",
    "국가배상법",
)
# 긴 이름부터 대조해야 `자동차손해배상 보장법`이 `보장법`으로 잘리지 않는다.
_KNOWN_SORTED = tuple(sorted(KNOWN_LAWS, key=len, reverse=True))


def _law_before(text: str, end: int) -> tuple[str, int] | None:
    """`제N조` 바로 앞에서 법령명을 찾는다. (법령명, 시작위치) 또는 None."""
    head = text[:end].rstrip()
    if head.endswith(("」", "』")):      # 「자동차손해배상 보장법」 제3조 — 낫표 안의 법령명
        head = head[:-1].rstrip()
    for name in _KNOWN_SORTED:
        stripped = head
        if stripped.endswith(name):
            return name, len(stripped) - len(name)
    m = _LAW_TAIL.search(head)        # 사전에 없는 법령: 공백 없는 단일 토큰
    if m:
        return m.group(0).strip(), m.start()
    return None


def _blank(text: str) -> str:
    """태그와 판례집 표기를 같은 길이의 공백으로 바꾼다. 글자 위치가 원문과 같아야 char_offset 으로
    원문의 문장을 다시 찾을 수 있다."""
    if not text:
        return ""
    return _TAG.sub(lambda m: " " * len(m.group()), text)


def strip_html(text: str) -> str:
    """법제처 응답의 <br/>를 개행으로 바꾸고 잔여 태그를 제거한다."""
    if not text:
        return ""
    return _TAG.sub("", _BR.sub("\n", text)).strip()


def normalize_case_no(year: str, code: str, serial: str) -> str:
    """대조용 정규화. 공백·구두점을 없앤 `2019다12345` 형태.
    1999년까지의 사건번호는 연도를 두 자리로 쓴다. LLM 이 `1989다카9200`처럼 네 자리로 적어도
    `89다카9200`과 같은 번호로 본다."""
    if len(year) == 4 and 1948 <= int(year) <= 1999:
        year = year[2:]
    return f"{year}{code}{serial}"


def normalize_statute(law: str, article: str, para: str | None,
                      item: str | None) -> str:
    """`도로교통법제5조제1항` 형태. statutes.ref_key와 같은 규칙."""
    law = re.sub(r"\s+", "", law)
    num, _, branch = str(article).partition("의")          # '5의2' → 제5조의2
    key = f"{law}제{num}조" + (f"의{branch}" if branch else "")
    if para:
        key += f"제{para}항"
    if item:
        key += f"제{item}호"
    return key


def extract_case_numbers(text: str) -> list[dict]:
    """사건번호를 추출한다. 반환 순서는 본문 등장 순서."""
    clean = _REPORTER.sub(lambda m: " " * len(m.group()), _blank(text))
    out, seen = [], set()
    pos = 0
    while (m := _CASE_NO.search(clean, pos)):
        year, code, serial = m.groups()
        if code in _NOT_A_CODE:
            # `1987-09-29 선고 86다카2617` 에서 '29 선고 86' 이 먼저 잡혀 버려지면, finditer 는 그 안의
            # '86'을 소비해 진짜 번호 '86다카2617'을 놓친다. 일련번호 자리에서 다시 찾는다.
            pos = m.start(3)
            continue
        pos = m.end()
        ref_no = normalize_case_no(year, code, serial)
        if ref_no in seen:
            continue
        seen.add(ref_no)
        out.append({
            "raw": m.group().strip(),
            "ref_no": ref_no,
            "ref_type": "court_case",
            "char_offset": m.start(),
        })
    return out


def extract_statutes(text: str) -> list[dict]:
    """법조문을 추출한다."""
    clean = _blank(text)
    out, seen = [], set()
    for m in _ARTICLE.finditer(clean):
        found = _law_before(clean, m.start())
        if not found:
            continue                   # 법령명 없는 '제3조'는 앞 문장의 생략 인용
        law, law_start = found
        num, branch, para, item = m.groups()
        ref_no = normalize_statute(law, num + (f"의{branch}" if branch else ""), para, item)
        if ref_no in seen:
            continue
        seen.add(ref_no)
        out.append({
            "raw": clean[law_start:m.end()].strip(),
            "ref_no": ref_no,
            "ref_type": "statute",
            "char_offset": law_start,
        })
    return out


def extract_citations(text: str) -> list[dict]:
    """사건번호와 법조문을 모두 추출해 등장 순서로 정렬한다."""
    items = extract_case_numbers(text) + extract_statutes(text)
    return sorted(items, key=lambda x: x["char_offset"])
