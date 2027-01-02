#!/usr/bin/env python3
"""Write one page per station, plus sitemap.xml.

index.html is the source. Each page is a copy of it with its own title,
description, preview image and list of nearby shops in the HTML, so search
engines and link previews see real content without running JavaScript.
The old {station}/care/ addresses only forward to the station page.
Run after editing index.html (fetch_data.py runs it after every refresh):
  python3 scripts/build_pages.py
"""
import html, json, os, re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SITE = "https://jiangonemm.github.io/genrank-ai-taste-quest/"
NEAR_M = 1000  # keep equal to NEAR_M in index.html
# One data file per GenRank district, in the order the stations are listed
FILES = ["snapshot.json", "seongdong.json", "seodaemun.json", "gangnam.json"]
ALT = "우리 동네 첫 코스 티켓"


# Booking and map apps that GenRank lists as if they were shops
NOT_SHOPS = {"네이버 예약", "네이버 지도", "카카오맵", "캐치테이블", "테이블링"}


def near_shops(cat, station, cats):
    """Shops the page can draw: a location within NEAR_M, mentioned by an AI.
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


def finding(districts):
    """The line on the first screen: how many places to eat all the AIs agree on.

    Snapshots keep only the most-mentioned shops, so check that none left out could count:
    a shop every AI named has at least as many mentions as there are AIs.
    The total counts names, not shops: AIs write some shops in two ways."""
    n = total = 0
    rows, kept, weeks = [], [], set()
    for d in districts:
        cat = next(c for c in d["categories"] if c["leaf"] == "places-dining")
        ais, by = len(d["panel"]), sorted((s["mentions_4w"] for s in cat["shops"]), reverse=True)
        assert cat["entities_total"] <= len(by) or by[29] < ais, "a shop left out could be named by every AI"
        n += sum(s["models_agreeing"] == ais for s in cat["shops"])
        total += cat["entities_total"]
        top = max(s["models_agreeing"] for s in cat["shops"])
        rows.append(f'<li><a href="{html.escape(cat["genrank_url"])}" target="_blank" rel="noopener">{html.escape(cat["question"])}</a>'
                    f'<span>이름 {cat["entities_total"]}개 · 최고 AI {top}/{ais}</span></li>')
        kept.append(str(len(cat["shops"])))
        weeks.update(cat["weeks"])
    said = ("AI 6개가 다 같이 꼽은 맛집은 한 곳도 없어요." if not n else f"AI 6개가 다 같이 꼽은 맛집은 {n}곳뿐이에요.")
    where = "·".join(d["region_label"] for d in districts)
    return (f'<p class="slotnote fine"><b>{said} <i class="nb">그럼, 뽑아.</i></b>'
            f'{where} 맛집 답변에 나온 이름 {total}개<br>최근 4주 기준. <span class="nb">품질 순위는 아니에요.</span> <span class="nb">출처: GenRank.com</span></p>\n'
            f'<details class="proof"><summary>근거 보기</summary><ul>{"".join(rows)}</ul>'
            f'<p>‘최고’는 한 가게를 언급한 AI가 최대 몇 개였는지를 보여 줘요. 많이 언급된 가게부터 {"·".join(kept)}곳을 확인했어요. '
            f'나머지 가게는 4주 동안 {ais - 1}번 이하로 언급됐어요. 그래서 AI {ais}개가 모두 언급한 가게는 없어요. '
            f'<span class="nb">측정 주 {min(weeks)} ~ {max(weeks)}</span></p></details>')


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
        cats = data["categories"]
        groups = [(c, near_shops(c, key, cats)) for c in cats]
        groups = [(c, shops) for c, shops in groups if shops]
        labels = "·".join(c["label"].split("·")[0] for c, _ in groups)
        pages.append({
            "station": key, "path": f"{key}/", "date": data["fetched_at"][:10], "groups": groups,
            "name": st["name"], "count": sum(len(s) for _, s in groups),
            "weeks": ", ".join(sorted({c["week_start"] for c, _ in groups})),
            "link": st["name"],
            "title": f"{st['name']} 오늘의 첫 코스 — 맛집·카페·갈 곳",
            "desc": f"{st['name']}이 처음인데 시간이 빈다면. AI가 언급한 역 근처 {labels} 중에서 티켓을 뽑아 3시간이나 반나절 코스를 만들어 보세요. 출처: GenRank.com",
        })

    def links(root, current=None):
        return ('<nav aria-label="다른 코스">' + "".join(
            f'<a href="{root}{p["path"]}">{e(p["link"])}</a>' for p in pages if p is not current) + "</nav>")

    home = put(source, "page:head", head(
        "우리 동네 첫 코스 — 처음 온 역에서 시작하는 첫 코스",
        "처음 온 동네에서 뭘 해야 할지 모를 때. AI가 언급한 동네 가게를 티켓으로 뽑아 첫 코스를 만들어 보세요. 출처: GenRank.com",
        "", "home"))
    home = put(home, "page:near", '<section class="near" id="near"><h2>어느 역이 처음이세요?</h2>\n' + links("") + "\n</section>")
    home = put(home, "page:fact", finding([d for _, d in districts]))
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
            lost = sorted((s for s in c["shops"] if not s["lat"] and s["mentions_4w"] > 2 and s["name"] not in NOT_SHOPS), key=lambda s: -s["mentions_4w"])[:3]
            lost = f'<p>많이 언급됐지만 위치를 확인하지 못해 뽑기에서 빠진 가게: {e(", ".join(s["name"] for s in lost))}</p>\n' if lost else ""
            blocks.append(f'<h3>{e(c["label"])}</h3>\n<ul>{items}</ul>\n' + lost +
                          f'<a href="{e(c["genrank_url"])}" target="_blank" rel="noopener">GenRank에서 ‘{e(c["question"])}’ 보기</a>')
        # One fact of this station's own, countable in the list below it.
        three = sum(s["models_agreeing"] >= 3 for _, shops in p["groups"] for s in shops)
        fact = (f'이 {p["count"]}곳 가운데 AI 셋 이상이 같이 언급한 가게는 '
                + (f'{three}곳이에요.' if three else '한 곳도 없어요.'))
        near = (f'<section class="near" id="near"><h2>{e(p["name"])} 근처, AI가 언급한 가게</h2>\n'
                f'<p>역에서 직선 1km 안에 있고 위치를 확인한 가게 {p["count"]}곳이에요. <span class="nb">측정 주 {p["weeks"]}</span></p>\n'
                f'<p class="lead">{fact}</p>\n'
                f'<details><summary>{p["count"]}곳 모두 보기</summary>\n' + "\n".join(blocks) + "\n</details>\n"
                + links(root, p) + "\n</section>")
        doc = put(home, "page:head", head(p["title"], p["desc"], p["path"], p["path"].strip("/").replace("/", "-")))
        doc = put(doc, "page:near", near)
        tag = '<html lang="ko">'
        assert doc.count(tag) == 1
        doc = doc.replace(tag, f'<!-- Generated from index.html by scripts/build_pages.py. Do not edit. -->\n'
                               f'<html lang="ko" data-root="{root}" data-station="{p["station"]}">')
        out = os.path.join(ROOT, *p["path"].strip("/").split("/"))
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
            f.write(doc)
        # Links to the old second course of this station keep working.
        os.makedirs(os.path.join(out, "care"), exist_ok=True)
        with open(os.path.join(out, "care", "index.html"), "w", encoding="utf-8") as f:
            f.write(f'<!-- Generated by scripts/build_pages.py. Do not edit. -->\n<!DOCTYPE html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n'
                    f'<meta name="viewport" content="width=device-width,initial-scale=1">\n<meta http-equiv="refresh" content="0; url=../">\n'
                    + head(p["title"], p["desc"], p["path"], p["station"])
                    + f'\n</head>\n<body><p><a href="../">{e(p["name"])} 오늘의 첫 코스 보기</a></p></body>\n</html>\n')

    urls = "".join(f"  <url><loc>{SITE}{path}</loc><lastmod>{date}</lastmod></url>\n"
                   for path, date in [("", max(p["date"] for p in pages))] + [(p["path"], p["date"]) for p in pages])
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")
    print("built", ", ".join(p["path"] for p in pages), "and sitemap.xml")


if __name__ == "__main__":
    main()
