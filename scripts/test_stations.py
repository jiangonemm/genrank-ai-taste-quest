#!/usr/bin/env python3
"""A station opens only when its located shops fill a hand: 2 places to eat, 2 cafes, 2 kinds of places to go.
Reads the data files in data/; no key needed. Run: python3 scripts/test_stations.py"""
import json
import os
import unittest

import build_pages
from fetch_data import DATA_DIR, REGIONS


def read(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8") as f:
        return json.load(f)


class Stations(unittest.TestCase):
    def test_pools(self):
        for region, conf in REGIONS.items():
            data = read(conf["file"])
            self.assertEqual((data["region"], data["region_label"]), (region, conf["label"]))
            self.assertEqual(list(data["stations"]), list(conf["stations"]))
            for station in data["stations"]:
                cats = data["categories"]
                near = {c["leaf"]: build_pages.near_shops(c, station, cats) for c in cats}
                self.assertGreaterEqual(len(near.pop("places-dining")), 2, station)
                self.assertGreaterEqual(len(near.pop("places-cafes")), 2, station)
                self.assertGreaterEqual(sum(bool(v) for v in near.values()), 2, station)
                ids = [s["id"] for c in cats for s in build_pages.near_shops(c, station, cats)]
                self.assertEqual(len(ids), len(set(ids)), station)

    def test_locations_are_the_saved_ones(self):
        saved = {s["id"]: (s["lat"], s["lon"]) for s in read("verified-coords.json")["shops"]}
        for conf in REGIONS.values():
            for c in read(conf["file"])["categories"]:
                for s in c["shops"]:
                    if s["lat"]:
                        self.assertEqual((s["lat"], s["lon"]), saved[s["id"]], s["name"])

    def test_food_types(self):
        """Every 맛집 that can be drawn says what it serves, and the reason is still there."""
        types = {s["id"]: s for s in read("food-types.json")["shops"]}
        for conf in REGIONS.values():
            data = read(conf["file"])
            said = " ".join(q["full"] for c in data["categories"] for s in c["shops"] for q in s.get("quotes", []))
            for s in next(c for c in data["categories"] if c["label"] == "맛집")["shops"]:
                if not (s["lat"] and s["models_agreeing"]):
                    continue
                t = types[s["id"]]
                self.assertEqual((s["food"], s["name"]), (t["type"], t["name"]))
                self.assertLessEqual(len(t["type"]), 7, t["type"])
                if t["from"] == "ai":
                    self.assertIn(t["why"], said, s["name"])
                if t["from"] == "name":
                    self.assertIn(t["why"], s["name"])

    def test_pages_and_files_match(self):
        self.assertEqual(build_pages.FILES, [c["file"] for c in REGIONS.values()])
        for conf in REGIONS.values():
            for station in conf["stations"]:
                for path in (f"{station}/index.html", f"{station}/care/index.html",
                             f"og/{station}.png"):
                    self.assertTrue(os.path.exists(os.path.join(build_pages.ROOT, path)), path)


if __name__ == "__main__":
    unittest.main()
