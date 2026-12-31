"""Find shop locations in the public shop file, by name only.

Source: 소상공인시장진흥공단 상가(상권)정보, the 서울 CSV inside the zip at
https://www.data.go.kr/data/15083033/fileData.do
No map service is used. A shop gets a location only when the file has exactly one
address in the district for the same full name (branch included) and a fitting trade.
Names of one or two characters are skipped: they fit unrelated shops too easily.
The file can be out of date, so a shop may have moved or closed since.
"""
import collections, csv, re

SOURCE_URL = "https://www.data.go.kr/data/15083033/fileData.do"
KEEP_M = 1200  # farther shops are never drawn as near ones
MIN_NAME = 3
# The AI answers give another address for these than the public file does
SKIP = {"0387576a-b8a5-4790-bcaf-646c4aad80d3": "에덴화원",
        "3c0aa8d1-f908-44a9-ab85-c2087f7b0cef": "필라테스이즘 (강남구청점)"}
# GenRank asks about 마포, 성수, 신촌 and 강남; these are the 구 their shops are in
DISTRICTS = {
    "seoul-mapo": ("마포구",),
    "seoul-seongdong": ("성동구", "광진구"),
    "seoul-seodaemun": ("서대문구", "마포구"),
    "seoul-gangnam": ("강남구", "서초구"),
}
BIG, MID, SMALL = "상권업종대분류명", "상권업종중분류명", "상권업종소분류명"
TRADES = {
    "맛집": lambda r: r[BIG] == "음식",
    "카페": lambda r: r[BIG] == "음식" or "제과" in r[SMALL],
    "꽃집": lambda r: "식물" in r[MID] or "꽃" in r[SMALL],
    "헬스장": lambda r: r[BIG] in ("예술·스포츠", "교육"),
    "미용실": lambda r: "미용" in r[MID],
    "마사지·스파": lambda r: r[BIG] in ("수리·개인", "보건의료"),
    "필라테스·요가": lambda r: r[BIG] in ("예술·스포츠", "교육"),
}


def norm(name):
    return re.sub(r"[^0-9a-z가-힣]", "", re.sub(r"\(.*?\)", "", name.lower()))


def read_rows(path):
    """Rows of the public file for the districts used, grouped by district."""
    wanted = {gu for gus in DISTRICTS.values() for gu in gus}
    rows = collections.defaultdict(list)
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["시군구명"] in wanted:
                rows[r["시군구명"]].append(r)
    missing = wanted - set(rows)
    if missing:
        raise SystemExit("No rows for " + ", ".join(sorted(missing)) + ". Is this the 서울 file?")
    return rows


def index(rows, region):
    by_name = collections.defaultdict(list)
    for gu in DISTRICTS[region]:
        for r in rows[gu]:
            for k in {norm(r["상호명"]), norm(r["상호명"] + r["지점명"])} - {""}:
                by_name[k].append(r)
    return by_name


def find(by_name, name, label):
    """(address, lat, lon), or None when there is no match or more than one address."""
    if len(norm(name)) < MIN_NAME:
        return None
    hits = {r["도로명주소"]: r for r in by_name.get(norm(name), []) if r["도로명주소"] and TRADES[label](r)}
    if len(hits) != 1:
        return None
    (address, r), = hits.items()
    return address, round(float(r["위도"]), 7), round(float(r["경도"]), 7)


def locate(rows, region, categories, stations, distance):
    """Entries for data/verified-coords.json: matched shops within KEEP_M of a station."""
    by_name = index(rows, region)
    found, clash = {}, set()
    for cat in categories:
        for shop in cat["shops"]:
            if not shop["models_agreeing"] or shop["id"] in SKIP:
                continue
            hit = find(by_name, shop["name"], cat["label"])
            if not hit:
                continue
            address, lat, lon = hit
            dist = {k: distance(st["lat"], st["lon"], lat, lon) for k, st in stations.items()}
            if min(dist.values()) > KEEP_M:
                continue
            old = found.get(shop["id"])
            if old and old["address"] != address:
                clash.add(shop["id"])  # one shop, two answers: not a clear match
            found.setdefault(shop["id"], {
                "id": shop["id"], "name": shop["name"], "region": region, "category": cat["label"],
                "address": address, "lat": lat, "lon": lon})
    # GenRank can list one shop under two spellings, such as 을밀대 and 을밀대 (마포본점).
    # Only the one more AIs named gets the location, so the same shop is never drawn twice.
    said = {s["id"]: (s["models_agreeing"], s.get("mentions_4w", 0)) for c in categories for s in c["shops"]}
    best = {}
    for k, v in found.items():
        if k in clash:
            continue
        same = (v["category"], v["address"], norm(v["name"]))
        if same not in best or said[k] > said[best[same]["id"]]:
            best[same] = v
    return list(best.values())
