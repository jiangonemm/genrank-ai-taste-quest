#!/usr/bin/env python3
"""Fetch a GenRank snapshot for 우리 동네 첫 코스 and write data/snapshot.json.

Usage:
  GENRANK_API_KEY=grk_... python3 scripts/fetch_data.py

The key is read only from the environment and never written to disk.
Optional: KAKAO_REST_API_KEY for shop coordinates (Kakao Local search).
Without it, coordinates fall back to OpenStreetMap Nominatim (best effort,
rate-limited); shops without coordinates are kept and labelled as such.
GenRank data may be stored per its API rules; the snapshot keeps the
measurement week and source credit.
"""
import json, math, os, sys, time, urllib.parse, urllib.request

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
TOP_N = 30          # entities kept per leaf
GEOCODE_N = 15      # entities we try to geocode per leaf


def get(path, key):
    req = urllib.request.Request(BASE + path, headers={"Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read())


def haversine_m(a_lat, a_lon, b_lat, b_lon):
    R = 6371000
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp = math.radians(b_lat - a_lat); dl = math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * R * math.asin(math.sqrt(h)))


def geocode_kakao(name, kakao_key):
    q = urllib.parse.quote(name + " 마포구")
    req = urllib.request.Request(
        f"https://dapi.kakao.com/v2/local/search/keyword.json?query={q}&size=1",
        headers={"Authorization": "KakaoAK " + kakao_key})
    with urllib.request.urlopen(req, timeout=8) as r:
        docs = json.loads(r.read()).get("documents", [])
    if docs:
        return float(docs[0]["y"]), float(docs[0]["x"]), docs[0].get("road_address_name") or docs[0].get("address_name")
    return None


def geocode_osm(name):
    q = urllib.parse.quote(name + " 마포구 서울")
    req = urllib.request.Request(
        f"https://nominatim.openstreetmap.org/search?format=json&limit=1&q={q}",
        headers={"User-Agent": "uri-dongne-first-course/1.0 (GenRank contest entry)"})
    with urllib.request.urlopen(req, timeout=8) as r:
        docs = json.loads(r.read())
    if docs:
        return float(docs[0]["lat"]), float(docs[0]["lon"]), None
    return None


def main():
    key = os.environ.get("GENRANK_API_KEY") or os.environ.get("GEN_RANK")
    if not key:
        sys.exit("Set GENRANK_API_KEY in the environment first.")
    kakao_key = os.environ.get("KAKAO_REST_API_KEY")
    models = get("/models?language=ko", key)["models"]
    model_names = {m["model_id"]: m["name"] for m in models}
    snapshot = {
        "source": "GenRank.com",
        "region": REGION,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "panel": [m["name"] for m in models],
        "stations": {k: {"name": v["name"], "lat": v["lat"], "lon": v["lon"]}
                     for k, v in STATIONS.items()},
        "categories": [],
    }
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
        for ent in d.get("entities", [])[:TOP_N]:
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
        shops.sort(key=lambda s: (-s['mentions_4w'], -s['models_agreeing']))
        # coordinates (best effort, never invented)
        for shop in shops[:GEOCODE_N]:
            try:
                found = geocode_kakao(shop["name"], kakao_key) if kakao_key else geocode_osm(shop["name"])
            except Exception:
                found = None
            if found:
                shop["lat"], shop["lon"], shop["address"] = found
                shop["coord_source"] = "Kakao Local" if kakao_key else "OpenStreetMap"
                shop["dist_m"] = {s: haversine_m(v["lat"], v["lon"], shop["lat"], shop["lon"])
                                  for s, v in STATIONS.items()}
            if not kakao_key:
                time.sleep(1.1)  # Nominatim usage policy: max 1 req/s
        snapshot["categories"].append({
            "leaf": leaf, "label": label, "purpose": purpose,
            "question": d["question"]["text"], "week_start": d.get("week_start"),
            "entities_total": len(d.get("entities", [])),
            "genrank_url": f"https://www.genrank.com/ko-kr/q/{leaf}--{REGION}",
            "shops": shops,
        })
        print(leaf, "week", d.get("week_start"), "entities", len(d.get("entities", [])),
              "kept", len(shops), "geocoded", sum(1 for s in shops if s["lat"]))
        time.sleep(2)
    out = os.path.join(os.path.dirname(__file__), "..", "data", "snapshot.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=1)
    print("wrote", out)


if __name__ == "__main__":
    main()
