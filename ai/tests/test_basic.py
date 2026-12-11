"""DB·GPU·LLM 없이 도는 기본 회귀 시험.   python -m unittest ai.tests.test_basic -v"""

import unittest

from ai.scripts.load_statutes import circled
from ai.src.citation import extract_case_numbers, extract_statutes
from ai.src.consistency import _pieces, claim_for
from ai.src.gate import _candidates, _impossible
from ai.src.query import build_query, describe_request


class Citation(unittest.TestCase):
    def test_four_digit_year_for_old_case(self):            # 1999년 이전 판례를 1989다카9200 처럼 써도 같은 번호
        self.assertEqual([c["ref_no"] for c in extract_case_numbers("대법원 1989. 6. 27. 선고 1989다카9200 판결")], ["89다카9200"])

    def test_range_is_not_a_case_number(self):              # '50 또는 60%', '30에서 80%' 를 사건번호로 뽑지 않는다
        self.assertEqual(extract_case_numbers("과실은 50 또는 60%, 30에서 80% 정도"), [])

    def test_hyphen_date_before_case_number(self):
        self.assertEqual([c["ref_no"] for c in extract_case_numbers("대법원 1987-09-29 선고 86다카2617 판결")], ["86다카2617"])

    def test_statute_branch_article_and_paragraph(self):    # 제5조의2 제2항 제1호
        self.assertEqual([s["ref_no"] for s in extract_statutes("도로교통법 제5조의2 제2항 제1호")], ["도로교통법제5조의2제2항제1호"])

    def test_statute_with_quotation_marks(self):
        self.assertEqual([s["ref_no"] for s in extract_statutes("「자동차손해배상 보장법」 제3조")], ["자동차손해배상보장법제3조"])


class Gate(unittest.TestCase):
    def test_impossible_numbers(self):
        for no in ("2031다12345", "2019다0", "1932다1234", "2020다123456789"):
            self.assertTrue(_impossible(no), no)
        for no in ("2019다12345", "89다카9200", "4290민상123"):
            self.assertFalse(_impossible(no), no)

    def test_statute_fallback_keys(self):                   # 항·호가 없으면 조 전체로 대조한다
        self.assertEqual(_candidates("도로교통법제25조제1항제2호"),
                         ["도로교통법제25조제1항제2호", "도로교통법제25조제1항", "도로교통법제25조"])


class Query(unittest.TestCase):
    NEW = {"signal": "green_arrow", "road_type": "roundabout", "accident_type": "sideswipe", "weather": "icy", "is_night": True,
           "my_vehicle": "van_bus", "my_movement": "starting", "other_vehicle": "pedestrian", "other_movement": "crossing_crosswalk",
           "injury_party": "other", "has_injury": True, "my_violations": ["speeding"], "other_violations": ["drunk", "none"],
           "description": ""}

    def test_new_values_become_korean(self):
        text = describe_request(self.NEW)
        for english in ("green_arrow", "roundabout", "sideswipe", "icy", "van_bus", "starting", "crossing_crosswalk"):
            self.assertNotIn(english, text)
        self.assertIn("횡단보도 횡단 중인 보행자", text)
        self.assertIn("상대방만 다침", text)

    def test_no_dashcam_line(self):                          # 블랙박스 질문이 없어졌으니 '없음'으로 잘못 전달하면 안 된다
        self.assertNotIn("블랙박스", describe_request(self.NEW))

    def test_violations_reach_the_query(self):
        q = build_query(self.NEW)
        self.assertIn("음주", q.terms)
        self.assertIn("과속", q.terms)
        self.assertIn("야간", q.terms)

    def test_old_input_still_works(self):
        old = {"signal": "green", "road_type": "intersection_signal", "accident_type": "side_impact", "weather": "night",
               "my_vehicle": "car", "my_movement": "straight", "other_vehicle": "motorcycle", "other_movement": "left_turn",
               "has_injury": True, "has_dashcam": False}
        self.assertIn("인적 피해: 있음", describe_request(old))
        self.assertIn("좌회전", build_query(old).terms)


class Consistency(unittest.TestCase):
    def test_claim_drops_citation_and_reporting_verb(self):
        ans = "**당신의 경우**\n신호를 지킨 운전자도 좌우를 살펴야 한다고 보았습니다 (대법원 1995. 11. 24. 선고 95다29369 판결)."
        claim = claim_for(ans, ans.index("대법원"), "95다29369")
        self.assertIn("좌우를 살펴야 한다", claim)
        self.assertNotIn("95다29369", claim)
        self.assertNotIn("보았습니다", claim)

    def test_pieces_split_on_issue_numbers(self):
        self.assertEqual(len(_pieces("[1] 첫째 쟁점이다. 길게 이어진다. [2] 둘째 쟁점이다.")), 2)


class Statutes(unittest.TestCase):
    def test_circled_numbers(self):
        self.assertEqual((circled("①"), circled("⑳"), circled("㉑")), ("1", "20", "21"))


class Tags(unittest.TestCase):
    def test_query_tags_from_wizard(self):
        from ai.src.tags import query_tags
        req = {"road_type": "intersection_no_signal", "signal": "unknown", "my_vehicle": "car", "my_movement": "left_turn",
               "other_vehicle": "motorcycle", "other_movement": "straight"}
        self.assertEqual(query_tags(req), {"좌회전", "신호없음", "오토바이"})
        self.assertEqual(query_tags({"my_movement": "unknown"}), set())      # 모름이면 태그 없음

    def test_text_tags(self):
        from ai.src.tags import text_tags
        t = text_tags("교통정리가 행하여지고 있지 아니하는 교차로에서 원동기장치자전거와 충돌")
        self.assertEqual(t, {"신호없음", "오토바이"})                         # 원동기장치자전거는 자전거가 아니다
        self.assertIn("자전거", text_tags("자전거를 타고 우회전"))

    def test_boost_keeps_order_among_equals(self):
        from types import SimpleNamespace as H
        from ai.src.tags import boost_by_tags

        class Conn:                                                       # 판례 2는 유턴, 1·3은 태그 없음
            def execute(self, *_):
                return SimpleNamespace(fetchall=lambda: [(1, "", "", "직진"), (2, "", "", "유턴하다가"), (3, "", "", "직진")])
        from types import SimpleNamespace
        hits = [H(case_id=1), H(case_id=2), H(case_id=3)]
        out = boost_by_tags(hits, {"my_movement": "u_turn"}, Conn())
        self.assertEqual([h.case_id for h in out], [2, 1, 3])
        self.assertEqual(boost_by_tags(hits, {}, Conn()), hits)           # 태그가 없으면 그대로


if __name__ == "__main__":
    unittest.main()
