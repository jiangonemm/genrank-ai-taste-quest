#!/usr/bin/env python3
"""Fetch a GenRank snapshot for 우리 동네 첫 코스 and write one data file per district.

Usage (all four districts; add names such as seoul-seongdong to refresh only those):
  GENRANK_API_KEY=grk_... python3 scripts/fetch_data.py

The key is read only from the environment and never written to disk.
Shop locations come from data/verified-coords.json, which holds public data only.
To match all shops again, new ones included, give the public shop file (locate.py
says where to get it):
  GENRANK_API_KEY=grk_... python3 scripts/fetch_data.py --places=서울.csv
Without --places the saved locations are used. To apply them again without
calling GenRank (no key needed):
  python3 scripts/fetch_data.py --coords-only
To refresh only the quotes, weekly counts and positions of the shops already in
the snapshot (same shops, same week; needs a key, 36 requests per district):
  GENRANK_API_KEY=grk_... python3 scripts/fetch_data.py --evidence-only
GenRank data may be stored per its API rules; the snapshot keeps the
measurement week and source credit.
"""
import json, math, os, sys, time, urllib.error, urllib.request

import build_pages, evidence, locate

BASE = "https://www.genrank.com/api/v2"
# GenRank district -> the name it uses in its questions, the data file, and its stations.
# The points of 성수역, 신촌역 and 강남역 (Line 2) are from the Seoul real-time city data API.
REGIONS = {
    "seoul-mapo": {"label": "마포", "file": "snapshot.json", "stations": {
        "mangwon": {"name": "망원역", "code": "MWN", "en": "Mangwon", "lat": 37.5556488, "lon": 126.9106293,
                    "hints": ["망원", "월드컵시장", "망리단길"]},
        "gongdeok": {"name": "공덕역", "code": "GDK", "en": "Gongdeok", "lat": 37.5444815, "lon": 126.9513602,
                     "hints": ["공덕", "마포역", "아현"]}}},
    "seoul-seongdong": {"label": "성수", "file": "seongdong.json", "stations": {
        "seongsu": {"name": "성수역", "code": "SSU", "en": "Seongsu", "lat": 37.544581, "lon": 127.055961,
                    "hints": ["성수역", "연무장"]}}},
    "seoul-seodaemun": {"label": "신촌", "file": "seodaemun.json", "stations": {
        "sinchon": {"name": "신촌역", "code": "SCN", "en": "Sinchon", "lat": 37.555131, "lon": 126.936926,
                    "hints": ["신촌"]}}},
    "seoul-gangnam": {"label": "강남", "file": "gangnam.json", "stations": {
        "gangnam": {"name": "강남역", "code": "GNM", "en": "Gangnam", "lat": 37.49799, "lon": 127.027912,
                    "hints": ["강남역"]}}},
}
LEAVES = {  # leaf key -> (label, purpose)
    "places-dining": ("맛집", "today"),
    "places-cafes": ("카페", "today"),
    "services-events-florists": ("꽃집", "today"),
    "services-fitness-gyms": ("헬스장", "care"),
    "services-beauty-hair": ("미용실", "care"),
    "services-beauty-spa": ("마사지·스파", "care"),
    "services-fitness-yoga": ("필라테스·요가", "care"),
}
TOP_N = 30          # most-mentioned shops kept per leaf, besides those with a location
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
COORDS = os.path.join(DATA_DIR, "verified-coords.json")
FOOD = os.path.join(DATA_DIR, "food-types.json")


per_minute = 10     # requests a minute a site-issued key allows; the answers say what this key allows


def get(path, key):
    global per_minute
    req = urllib.request.Request(BASE + path, headers={"Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=90) as r:
        per_minute = int(r.headers.get("X-RateLimit-Limit") or per_minute)
        return json.loads(r.read())


def add_evidence(snapshot, key, panel):
    current = {c["week_start"] for c in snapshot["categories"]}  # these exist: a 404 here is an error
    def fetch(leaf, week):
        path = f"/questions/{leaf}--{snapshot['region']}/results?language=ko&week={week}"
        for attempt in range(3):
            time.sleep(65 / per_minute)
            try:
                return get(path, key)
            except urllib.error.HTTPError as e:
                if e.code == 404 and week not in current:
                    return None  # this earlier week was not measured
                if e.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise
                wait = int(e.headers.get("Retry-After") or 30)
                if wait > 120:
                    raise  # the day's or month's quota is used up
                time.sleep(wait)
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if attempt == 2:
                    raise
                time.sleep(20)
    evidence.add_evidence(snapshot, fetch, panel)


def haversine_m(a_lat, a_lon, b_lat, b_lon):
    R = 6371000
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp = math.radians(b_lat - a_lat); dl = math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * R * math.asin(math.sqrt(h)))


def apply_verified_coords(snapshot):
    """Set locations from data/verified-coords.json and clear all others.

    The site draws only from shops with a location, so a geocoder guess must
    not get in. Shops not in the file keep no location.
    """
    with open(COORDS, encoding="utf-8") as f:
        verified = json.load(f)
    by_id = {s["id"]: s for s in verified["shops"] if s["region"] == snapshot["region"]}
    used = set()
    for cat in snapshot["categories"]:
        for shop in cat["shops"]:
            shop.pop("dist_m", None)
            v = by_id.get(shop["id"])
            if not v:
                shop.update(lat=None, lon=None, address=None, coord_source=None)
                continue
            used.add(shop["id"])
            shop.update(lat=v["lat"], lon=v["lon"], address=v["address"],
                        coord_source=verified["source"])
            shop["dist_m"] = {k: haversine_m(st["lat"], st["lon"], v["lat"], v["lon"])
                              for k, st in snapshot["stations"].items()}
    print("locations applied:", len(used), "| in file but not in snapshot:", len(by_id) - len(used))


def keep(shops, located):
    """The TOP_N most-mentioned shops, plus every mentioned shop with a location.

    GenRank does not list shops by mentions, so taking its first 30 would swap half of
    them every week and lose shops that can be drawn.
    """
    shops = sorted((s for s in shops if s["mentions_4w"]),
                   key=lambda s: (-s["mentions_4w"], -s["models_agreeing"], s["name"]))
    return [s for i, s in enumerate(shops) if i < TOP_N or s["id"] in located]


def save_locations(region, found):
    """Replace this district's entries in data/verified-coords.json."""
    with open(COORDS, encoding="utf-8") as f:
        saved = json.load(f)
    saved["note"] = ("Matched by exact shop name to the public file only; no map service used. "
                     "Addresses can be out of date and opening status is not checked.")
    saved["checked"] = time.strftime("%Y-%m-%d")
    saved["shops"] = [s for s in saved["shops"] if s.get("region", "seoul-mapo") != region] + found
    with open(COORDS, "w", encoding="utf-8") as f:
        json.dump(saved, f, ensure_ascii=False, indent=1)
    print(region, "locations matched:", len(found))


def apply_food_types(snapshot):
    """Put what each 맛집 serves on it, from data/food-types.json, and name the ones to add there."""
    with open(FOOD, encoding="utf-8") as f:
        types = {s["id"]: s["type"] for s in json.load(f)["shops"]}
    for cat in snapshot["categories"]:
        for shop in cat["shops"]:
            shop.pop("food", None)
            if cat["leaf"] != "places-dining":
                continue
            if shop["id"] in types:
                shop["food"] = types[shop["id"]]
            elif shop["lat"] and shop["models_agreeing"]:
                print("no food type yet, the ticket says 맛집:", shop["name"], shop["id"])


def write_snapshot(snapshot):
    apply_food_types(snapshot)
    for cat in snapshot["categories"]:
        for shop in cat["shops"]:
            evidence.polish(shop)
    out = os.path.join(DATA_DIR, REGIONS[snapshot["region"]]["file"])
    with open(out, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=1)
    print("wrote", out)
    build_pages.main()  # the pages list shops from the snapshot


def read_snapshot(region):
    with open(os.path.join(DATA_DIR, REGIONS[region]["file"]), encoding="utf-8") as f:
        return json.load(f)


def main():
    chosen = [a for a in sys.argv[1:] if not a.startswith("--")] or list(REGIONS)
    for r in chosen:
        if r not in REGIONS:
            sys.exit(f"Unknown district {r}. Known: {', '.join(REGIONS)}")
    if "--coords-only" in sys.argv[1:]:
        for region in chosen:
            snapshot = read_snapshot(region)
            apply_verified_coords(snapshot)
            write_snapshot(snapshot)
        return
    key = os.environ.get("GENRANK_API_KEY") or os.environ.get("GEN_RANK")
    if not key:
        sys.exit("Set GENRANK_API_KEY in the environment first.")
    models = get("/models?language=ko", key)["models"]
    model_names = {m["model_id"]: m["name"] for m in models}
    if "--evidence-only" in sys.argv[1:]:
        for region in chosen:
            snapshot = read_snapshot(region)
            add_evidence(snapshot, key, model_names)
            write_snapshot(snapshot)
        return
    places = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--places=")), None)
    rows = locate.read_rows(places) if places else None
    for region in chosen:
        refresh(region, key, models, model_names, rows)


def refresh(region, key, models, model_names, rows=None):
    stations = REGIONS[region]["stations"]
    snapshot = {
        "source": "GenRank.com",
        "region": region,
        "region_label": REGIONS[region]["label"],
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "panel": [m["name"] for m in models],
        "stations": {k: {f: v[f] for f in ("name", "code", "en", "lat", "lon")}
                     for k, v in stations.items()},
        "categories": [],
    }
    for leaf, (label, purpose) in LEAVES.items():
        d = get(f"/questions/{leaf}--{region}/results?language=ko", key)
        cells = d.get("cells_4w", {}).get("cells", [])
        per_entity = {}
        for c in cells:
            if c.get("mentions", 0) > 0:
                e = per_entity.setdefault(c["entity_id"], {"models": set(), "mentions": 0})
                e["models"].add(c["model_id"]); e["mentions"] += c["mentions"]
        latest = {}
        for resp in d.get("responses", []):
            for ent in resp.get("entities", []):
                latest.setdefault(ent["id"], set()).add(resp["model_id"])
        shops = []
        for ent in d.get("entities", []):
            stats = per_entity.get(ent["id"], {"models": set(), "mentions": 0})
            n_models = len([m for m in stats["models"] if m in model_names])
            if n_models >= 5: rarity = "consensus"
            elif n_models == 1: rarity = "hidden"
            elif n_models in (2, 3): rarity = "contested"
            else: rarity = "steady"
            shops.append({
                "id": ent["id"], "name": ent["name"], "slug": ent.get("slug"),
                "models_agreeing": n_models,
                "model_names": sorted(model_names[m] for m in stats["models"] if m in model_names),
                "mentions_4w": stats["mentions"],
                "in_latest_week": ent["id"] in latest,
                "rarity": rarity,
                "lat": None, "lon": None, "address": None, "coord_source": None,
                "station_hint": next((s for s, v in stations.items()
                                      if any(h in ent["name"] for h in v["hints"])), None),
            })
        snapshot["categories"].append({
            "leaf": leaf, "label": label, "purpose": purpose,
            "question": d["question"]["text"], "week_start": d.get("week_start"),
            "entities_total": len(d.get("entities", [])),
            "genrank_url": f"https://www.genrank.com/ko-kr/q/{leaf}--{region}",
            "shops": shops,
        })
        print(leaf, "week", d.get("week_start"), "entities", len(d.get("entities", [])))
        time.sleep(65 / per_minute)
    if rows:
        save_locations(region, locate.locate(rows, region, snapshot["categories"], stations, haversine_m))
    with open(COORDS, encoding="utf-8") as f:
        located = {s["id"] for s in json.load(f)["shops"]}
    for cat in snapshot["categories"]:
        cat["shops"] = keep(cat["shops"], located)
    apply_verified_coords(snapshot)
    write_snapshot(snapshot)  # kept even if the longer step below fails; then run --evidence-only
    add_evidence(snapshot, key, model_names)
    write_snapshot(snapshot)


if __name__ == "__main__":
    main()
