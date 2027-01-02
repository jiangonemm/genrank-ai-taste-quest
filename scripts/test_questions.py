#!/usr/bin/env python3
"""The question pages in q/ say what the data files say, and every link in the site lands on a file.
No key needed. Run: python3 scripts/test_questions.py"""
import glob, html, json, os, re, unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SITE = "https://jiangonemm.github.io/genrank-ai-taste-quest/"
FILES = ["snapshot.json", "seongdong.json", "seodaemun.json", "gangnam.json"]
APPS = {"네이버 예약", "네이버 지도", "카카오맵", "캐치테이블", "테이블링"}  # booking and map apps, not shops


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def one(pattern, text):
    found = re.findall(pattern, text, re.S)
    assert len(found) == 1, (pattern, len(found))
    return html.unescape(found[0])


DATA = [json.loads(read("data", name)) for name in FILES]
ASKED = [(d, c, c["genrank_url"].split("/q/")[1]) for d in DATA for c in d["categories"]]
PAGES = ["index.html"] + [f"{k}/index.html" for d in DATA for k in d["stations"]] + ["q/index.html"] + [f"q/{s}/index.html" for _, _, s in ASKED]


class Questions(unittest.TestCase):
    def test_rows_and_fact(self):
        total = 0
        for d, c, slug in ASKED:
            page = read("q", slug, "index.html")
            shops = [s for s in c["shops"] if s["name"] not in APPS]
            rows = re.findall(r"<li><b>(.*?)</b><span>AI (\d)/6 · (\d+)번 언급 · (.*?)</span></li>", page)
            self.assertEqual(len(rows), page.count("<li>"), slug)
            want = []
            for s in shops:
                near = sorted((m, d["stations"][k]["name"]) for k, m in (s.get("dist_m") or {}).items())
                want.append((s["name"], str(s["models_agreeing"]), str(s["mentions_4w"]), f"{near[0][1]} {near[0][0]:,}m" if near else "위치 미확인"))
            self.assertEqual(sorted(tuple(map(html.unescape, r)) for r in rows), sorted(want), slug)
            times = [int(r[2]) for r in rows]
            self.assertEqual(times, sorted(times, reverse=True), slug)
            total += len(rows)
            self.assertEqual(one(r"<h1>(.*?)</h1>", page), c["question"])
            top = max(s["models_agreeing"] for s in shops)
            fact = one(r'class="fact">(.*?)</p>', page)
            self.assertIn("최근 4주 동안 AI 6개가 저마다 한 번 이상 언급한" if top == 6 else f"최근 4주 동안 이 목록의 한 이름을 언급한 AI는 6개 중 많아야 {top}개예요", fact)
            self.assertEqual(sorted(one(r'class="most">(.*?)</p>', page).split(", ")), sorted(s["name"] for s in shops if s["models_agreeing"] == top), slug)
            n = c["entities_total"]
            self.assertIn(f"이름 {n}개 중 {len(shops)}개<br>" if n > len(shops) else f"이름 {len(shops)}개<br>", page)
            self.assertIn(f'측정 주 {c["weeks"][0]} ~ {c["weeks"][-1]}', page)
            for text in ("품질 순위는 아니에요", "출처: GenRank.com", f'href="{c["genrank_url"]}"'):
                self.assertIn(text, page)
            self.assertNotIn("<script", page)
            links = re.findall(r'href="\.\./([^"./][^"]*)/"', page)
            others = [s for d2, c2, s in ASKED if s != slug and (d2 is d or c2["leaf"] == c["leaf"])]
            self.assertEqual(sorted(links), sorted(others), slug)
            for k in d["stations"]:
                self.assertIn(f'href="../../{k}/"', page)
        self.assertEqual(total, 792)

    def test_index_heads_and_sitemap(self):
        self.assertEqual(sorted(re.findall(r'<a href="([^".]+)/">', read("q", "index.html"))), sorted(s for *_, s in ASKED))
        for pattern in (r"<title>(.*?)</title>", r'<meta name="description" content="(.*?)">', r'<link rel="canonical" href="(.*?)">'):
            values = [one(pattern, read(p)) for p in PAGES]
            self.assertEqual(len(set(values)), 27, pattern)
            self.assertTrue(all(values))
        urls = re.findall(r"<loc>(.*?)</loc>", read("sitemap.xml"))
        self.assertEqual(sorted(urls), sorted(SITE + p[:-len("index.html")] for p in PAGES))

    def test_links_land(self):
        for p in PAGES:
            page = re.sub(r"<script.*?</script>", "", read(p), flags=re.S)
            ids = set(re.findall(r'\bid="([^"]+)"', page))
            for link in re.findall(r'<a [^>]*href="([^"]+)"', page):
                if link.startswith("https://"):
                    continue
                path, _, anchor = link.partition("#")
                where = os.path.normpath(os.path.join(ROOT, os.path.dirname(p), path))
                if path:
                    self.assertTrue(os.path.isfile(os.path.join(where, "index.html")), (p, link))
                else:
                    self.assertIn(anchor, ids, (p, link))
        for d in DATA:
            for k in d["stations"]:
                page = read(k, "index.html")
                self.assertIn('href="../q/"', page)
                for c in d["categories"]:
                    self.assertIn(f'href="../q/{c["genrank_url"].split("/q/")[1]}/"', page)
        self.assertIn('href="q/"', read("index.html"))


if __name__ == "__main__":
    unittest.main()
