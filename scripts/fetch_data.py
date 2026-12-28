#!/usr/bin/env python3
"""Fetch a GenRank snapshot for 우리 동네 첫 코스 and write data/snapshot.json.

Usage:
  GENRANK_API_KEY=grk_... python3 scripts/fetch_data.py

The key is read only from the environment and never written to disk.
Shop locations come from data/verified-coords.json (public data, checked by
hand), so a refresh does not lose them. To apply that file again without
calling GenRank (no key needed):
  python3 scripts/fetch_data.py --coords-only
To refresh only the quotes, weekly counts and positions of the shops already in
the snapshot (same shops, same week; needs a key, 36 requests, about 5 minutes):
  GENRANK_API_KEY=grk_... python3 scripts/fetch_data.py --evidence-only
GenRank data may be stored per its API rules; the snapshot keeps the
measurement week and source credit.
"""
import json, math, os, sys, time, urllib.error, urllib.request

import build_pages, evidence

BASE = "https://www.genrank.com/api/v2"
REGION = "seoul-mapo"
STATIONS = {
    "mangwon": {"name": "망원역", "lat": 37.5556488, "lon": 126.9106293,
                "hints": ["망원", "월드컵시장", "망리단길"]},
    "gongdeok": {"name": "공덕역", "lat": 37.5444815, "lon": 126.9513602,
                 "hints": ["공덕", "마포역", "아현"]},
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
TOP_N = 30          # most-mentioned shops kept per leaf, besides those with a checked location
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
OUT = os.path.join(DATA_DIR, "snapshot.json")
COORDS = os.path.join(DATA_DIR, "verified-coords.json")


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
        path = f"/questions/{leaf}--{REGION}/results?language=ko&week={week}"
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

    The site draws only from shops with a location, so an unchecked geocoder
    guess must not get in. Shops not in the file keep no location.
    """
    with open(COORDS, encoding="utf-8") as f:
        verified = json.load(f)
    by_id = {s["id"]: s for s in verified["shops"]}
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
    """The TOP_N most-mentioned shops, plus every mentioned shop whose location was checked.

    GenRank does not list shops by mentions, so taking its first 30 would swap half of
    them every week and lose shops that can be drawn.
    """
    shops = sorted((s for s in shops if s["mentions_4w"]),
                   key=lambda s: (-s["mentions_4w"], -s["models_agreeing"], s["name"]))
    return [s for i, s in enumerate(shops) if i < TOP_N or s["id"] in located]


def write_snapshot(snapshot):
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=1)
    print("wrote", OUT)
    build_pages.main()  # the pages list shops from the snapshot


def main():
    if "--coords-only" in sys.argv[1:]:
        with open(OUT, encoding="utf-8") as f:
            snapshot = json.load(f)
        apply_verified_coords(snapshot)
        write_snapshot(snapshot)
        return
    key = os.environ.get("GENRANK_API_KEY") or os.environ.get("GEN_RANK")
    if not key:
        sys.exit("Set GENRANK_API_KEY in the environment first.")
    models = get("/models?language=ko", key)["models"]
    model_names = {m["model_id"]: m["name"] for m in models}
    if "--evidence-only" in sys.argv[1:]:
        with open(OUT, encoding="utf-8") as f:
            snapshot = json.load(f)
        add_evidence(snapshot, key, model_names)
        write_snapshot(snapshot)
        return
    snapshot = {
        "source": "GenRank.com",
        "region": REGION,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "panel": [m["name"] for m in models],
        "stations": {k: {"name": v["name"], "lat": v["lat"], "lon": v["lon"]}
                     for k, v in STATIONS.items()},
        "categories": [],
    }
    with open(COORDS, encoding="utf-8") as f:
        located = {s["id"] for s in json.load(f)["shops"]}
    for leaf, (label, purpose) in LEAVES.items():
        d = get(f"/questions/{leaf}--{REGION}/results?language=ko", key)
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
                "station_hint": next((s for s, v in STATIONS.items()
                                      if any(h in ent["name"] for h in v["hints"])), None),
            })
        shops = keep(shops, located)
        snapshot["categories"].append({
            "leaf": leaf, "label": label, "purpose": purpose,
            "question": d["question"]["text"], "week_start": d.get("week_start"),
            "entities_total": len(d.get("entities", [])),
            "genrank_url": f"https://www.genrank.com/ko-kr/q/{leaf}--{REGION}",
            "shops": shops,
        })
        print(leaf, "week", d.get("week_start"), "entities", len(d.get("entities", [])),
              "kept", len(shops))
        time.sleep(65 / per_minute)
    apply_verified_coords(snapshot)
    write_snapshot(snapshot)  # kept even if the longer step below fails; then run --evidence-only
    add_evidence(snapshot, key, model_names)
    write_snapshot(snapshot)


if __name__ == "__main__":
    main()
