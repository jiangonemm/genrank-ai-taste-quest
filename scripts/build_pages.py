#!/usr/bin/env python3
"""Write one page per station and purpose, plus sitemap.xml.

index.html is the source. Each page is a copy of it with its own title,
description, preview image and list of nearby shops in the HTML, so search
engines and link previews see real content without running JavaScript.
Run after editing index.html (fetch_data.py runs it after every refresh):
  python3 scripts/build_pages.py
"""
import html, json, os, re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SITE = "https://jiangonemm.github.io/genrank-ai-taste-quest/"
NEAR_M = 1000  # keep equal to NEAR_M in index.html
# One data file per GenRank district, in the order the stations are listed
FILES = ["snapshot.json", "seongdong.json", "seodaemun.json", "gangnam.json"]
ALT = "우리 동네 첫 코스 승차권"


def path_of(station, purpose):
    return f"{station}/" + ("care/" if purpose == "care" else "")


def near_shops(cat, station, cats):
    """Shops the page can draw: checked location within NEAR_M, mentioned by an AI.
    A shop named under two questions counts once, as in shops() in index.html."""
    def home(shop):
        both = [(c, s["mentions_4w"]) for c in cats for s in c["shops"] if s["id"] == shop["id"]]
        return max(both, key=lambda x: x[1])[0]  # the first one wins a tie
    shops = [s for s in cat["shops"] if home(s) is cat and s["models_agreeing"] > 0 and s.get("dist_m") and s["dist_m"][station] <= NEAR_M]
    return sorted(shops, key=lambda s: s["dist_m"][station])


def head(title, desc, path, image):
    e = html.escape
    return "\n".join([
        f"<title>{e(title)}</title>",
        f'<meta name="description" content="{e(desc)}">',
        f'<link rel="canonical" href="{SITE}{path}">',
        '<meta property="og:type" content="website">',
        '<meta property="og:locale" content="ko_KR">',
        '<meta property="og:site_name" content="우리 동네 첫 코스">',
        f'<meta property="og:url" content="{SITE}{path}">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        f'<meta property="og:image" content="{SITE}og/{image}.png">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{ALT}">',
        '<meta name="twitter:card" content="summary_large_image">',
    ])


def put(doc, name, content):
    pattern = re.compile(rf"(<!-- {name} -->\n).*?(\n<!-- /{name} -->)", re.S)
    doc, n = pattern.subn(lambda m: m[1] + content + m[2], doc)
    assert n == 1, f"marker {name} not found once"
    return doc


def main():
    districts = []
    for name in FILES:
        path = os.path.join(ROOT, "data", name)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                districts.append((name, json.load(f)))
    with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as f:
        source = f.read()
    e = html.escape
    pages = []
    for data, key, st in [(d, k, st) for _, d in districts for k, st in d["stations"].items()]:
        for purpose in ("today", "care"):
            cats = [c for c in data["categories"] if c["purpose"] == purpose]
            groups = [(c, near_shops(c, key, cats)) for c in cats]
            groups = [(c, shops) for c, shops in groups if shops]
            labels = "·".join(c["label"].split("·")[0] for c, _ in groups)
            today = purpose == "today"
            pages.append({
                "station": key, "purpose": purpose, "path": path_of(key, purpose), "date": data["fetched_at"][:10], "groups": groups,
                "name": st["name"], "count": sum(len(s) for _, s in groups),
                "weeks": ", ".join(sorted({c["week_start"] for c, _ in groups})),
                "link": f"{st['name']} · " + ("오늘 바로" if today else "나를 돌보기"),
                "title": f"{st['name']} " + (f"오늘의 첫 코스 — {labels}" if today else f"나를 돌보는 3곳 — {labels}"),
                "desc": (f"{st['name']}이 처음이라면. AI가 언급한 역 근처 {labels} 중에서 표를 뽑아 "
                         + ("오늘 걸어 볼 첫 코스를 만들어 보세요." if today else "이번 주에 갈 3곳을 골라 보세요.")
                         + " 출처: GenRank.com"),
            })

    def links(root, current=None):
        return ('<nav aria-label="다른 코스">' + "".join(
            f'<a href="{root}{p["path"]}">{e(p["link"])}</a>' for p in pages if p is not current) + "</nav>")

    home = put(source, "page:head", head(
        "우리 동네 첫 코스 — 처음 온 역에서 시작하는 첫 코스",
        "처음 온 동네에서 뭘 해야 할지 모를 때. AI가 언급한 동네 가게를 승차권으로 뽑아 첫 코스를 만들어 보세요. 출처: GenRank.com",
        "", "home"))
    home = put(home, "page:near", '<section class="near" id="near"><h2>어느 역이 처음이세요?</h2>\n' + links("") + "\n</section>")
    places = {k: {"name": st["name"], "code": st["code"], "en": st["en"], "file": name}
              for name, d in districts for k, st in d["stations"].items()}
    home = put(home, "page:stations", '<script type="application/json" id="places">'
               + json.dumps(places, ensure_ascii=False) + "</script>")
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
        f.write(home)

    for p in pages:
        root = "../" * p["path"].count("/")
        blocks = []
        for c, shops in p["groups"]:
            items = "".join(f"<li>{e(s['name'])} <span>{s['dist_m'][p['station']]:,}m · AI 6개 중 {s['models_agreeing']}개</span></li>"
                            for s in shops)
            blocks.append(f'<h3>{e(c["label"])}</h3>\n<ul>{items}</ul>\n'
                          f'<a href="{e(c["genrank_url"])}" target="_blank" rel="noopener">GenRank에서 ‘{e(c["question"])}’ 보기</a>')
        near = (f'<section class="near" id="near"><h2>{e(p["name"])} 근처, AI가 언급한 가게</h2>\n'
                f'<p>역에서 직선 1km 안에 있는 {p["count"]}곳이에요. 가까운 순서이고 품질 순위가 아니에요. <span class="nb">측정 주 {p["weeks"]}</span></p>\n'
                f'<details><summary>{p["count"]}곳 모두 보기</summary>\n' + "\n".join(blocks) + "\n</details>\n"
                + links(root, p) + "\n</section>")
        doc = put(home, "page:head", head(p["title"], p["desc"], p["path"], p["path"].strip("/").replace("/", "-")))
        doc = put(doc, "page:near", near)
        tag = '<html lang="ko">'
        assert doc.count(tag) == 1
        doc = doc.replace(tag, f'<!-- Generated from index.html by scripts/build_pages.py. Do not edit. -->\n'
                               f'<html lang="ko" data-root="{root}" data-station="{p["station"]}" data-purpose="{p["purpose"]}">')
        out = os.path.join(ROOT, *p["path"].strip("/").split("/"))
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
            f.write(doc)

    urls = "".join(f"  <url><loc>{SITE}{path}</loc><lastmod>{date}</lastmod></url>\n"
                   for path, date in [("", max(p["date"] for p in pages))] + [(p["path"], p["date"]) for p in pages])
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")
    print("built", ", ".join(p["path"] for p in pages), "and sitemap.xml")


if __name__ == "__main__":
    main()
