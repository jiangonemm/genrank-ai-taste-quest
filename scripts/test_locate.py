#!/usr/bin/env python3
"""Checks for locate.py. All shops and addresses here are made up. Run: python3 scripts/test_locate.py"""
import unittest

import locate
from fetch_data import REGIONS, LEAVES, haversine_m

ST = {"x": {"lat": 37.55, "lon": 126.95}}


def row(name, address, branch="", big="음식", mid="한식", small="백반", lat=37.551, lon=126.951):
    return {"상호명": name, "지점명": branch, "도로명주소": address, "상권업종대분류명": big, "상권업종중분류명": mid,
            "상권업종소분류명": small, "위도": str(lat), "경도": str(lon)}


def run(rows, name, label="맛집", ais=1):
    cats = [{"label": label, "shops": [{"id": "a", "name": name, "models_agreeing": ais}]}]
    return locate.locate({"마포구": rows}, "seoul-mapo", cats, ST, haversine_m)


class Locate(unittest.TestCase):
    def test_same_full_name(self):
        rows = [row("가나식당", "마포구 가나로 1", "마포점")]
        self.assertEqual([s["address"] for s in run(rows, "가나 식당 마포점")], ["마포구 가나로 1"])
        self.assertEqual(run(rows, "가나식당 공덕점"), [])

    def test_two_addresses_are_not_guessed(self):
        self.assertEqual(run([row("가나식당", "마포구 가나로 1"), row("가나식당", "마포구 다라로 2")], "가나식당"), [])
        self.assertEqual(len(run([row("가나식당", "마포구 가나로 1")] * 2, "가나식당")), 1)

    def test_other_trade_far_short_or_unmentioned(self):
        self.assertEqual(run([row("가나식당", "마포구 가나로 1", big="소매")], "가나식당"), [])
        self.assertEqual(run([row("가나식당", "마포구 가나로 1", lat=37.57)], "가나식당"), [])
        self.assertEqual(run([row("가나", "마포구 가나로 1")], "가나"), [])
        self.assertEqual(run([row("가나식당", "마포구 가나로 1")], "가나식당", ais=0), [])

    def test_one_shop_under_two_spellings(self):
        cats = [{"label": "맛집", "shops": [{"id": "a", "name": "가나식당", "models_agreeing": 1},
                                          {"id": "b", "name": "가나식당 (본점)", "models_agreeing": 2}]}]
        found = locate.locate({"마포구": [row("가나식당", "마포구 가나로 1")]}, "seoul-mapo", cats, ST, haversine_m)
        self.assertEqual([s["id"] for s in found], ["b"])

    def test_every_district_and_trade_has_a_rule(self):
        self.assertEqual(set(locate.DISTRICTS), set(REGIONS))
        self.assertEqual(set(locate.TRADES), {label for label, _ in LEAVES.values()})


if __name__ == "__main__":
    unittest.main()
