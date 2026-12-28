#!/usr/bin/env python3
"""A station opens only with 5 or more location-checked shops for each purpose.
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
                for purpose in ("today", "care"):
                    cats = [c for c in data["categories"] if c["purpose"] == purpose]
                    ids = [s["id"] for c in cats for s in build_pages.near_shops(c, station, cats)]
                    self.assertGreaterEqual(len(ids), 5, (station, purpose))
                    self.assertEqual(len(ids), len(set(ids)), (station, purpose))

    def test_locations_are_the_checked_ones(self):
        checked = {s["id"]: (s["lat"], s["lon"]) for s in read("verified-coords.json")["shops"]}
        for conf in REGIONS.values():
            for c in read(conf["file"])["categories"]:
                for s in c["shops"]:
                    if s["lat"]:
                        self.assertEqual((s["lat"], s["lon"]), checked[s["id"]], s["name"])

    def test_pages_and_files_match(self):
        self.assertEqual(build_pages.FILES, [c["file"] for c in REGIONS.values()])
        for conf in REGIONS.values():
            for station in conf["stations"]:
                for path in (f"{station}/index.html", f"{station}/care/index.html",
                             f"og/{station}.png", f"og/{station}-care.png"):
                    self.assertTrue(os.path.exists(os.path.join(build_pages.ROOT, path)), path)


if __name__ == "__main__":
    unittest.main()
