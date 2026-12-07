import os, json, urllib.request, urllib.parse

out_camp = r"C:\Users\peter\Projects\wi-fishing-map\data\campgrounds"

def get_json(url, params=None, timeout=90):
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

# 1. Normalize steinbring WI State Parks GeoJSON if it's a GeometryCollection
parks_path = os.path.join(out_camp, "wi_state_parks_forests.geojson")
with open(parks_path, "r", encoding="utf-8") as f:
    raw = json.load(f)
if raw.get("type") == "GeometryCollection":
    fc = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"id": i}, "geometry": g}
        for i, g in enumerate(raw.get("geometries", []))
    ]}
    with open(parks_path, "w", encoding="utf-8") as f:
        json.dump(fc, f)
    print(f"Normalized wi_state_parks_forests.geojson -> {len(fc['features'])} polygon features")

# 2. Discover live USFS Recreation Sites / Campgrounds FeatureServer
search = get_json("https://www.arcgis.com/sharing/rest/search", {
    "q": 'title:"Recreation Sites" AND owner:USDA_Forest_Service',
    "num": 10, "f": "json"
})
usfs_url = next((r["url"].rstrip("/") for r in search.get("results", []) if "Server" in (r.get("url") or "")), None)
if usfs_url:
    meta = get_json(usfs_url, {"f": "json"})
    lid = meta.get("layers", [{"id": 0}])[0]["id"]
    lmeta = get_json(f"{usfs_url}/{lid}", {"f": "json"})
    fnames = [f["name"] for f in lmeta.get("fields", [])]
    forest_col = next((c for c in fnames if "FOREST" in c.upper()), "FORESTNAME")
    type_col = next((c for c in fnames if "TYPE" in c.upper() or "MARKER" in c.upper()), None)
    where = f"{forest_col} LIKE '%Chequamegon%' OR {forest_col} LIKE '%Ottawa%' OR {forest_col} LIKE '%Hiawatha%'"
    if type_col:
        where = f"({where}) AND {type_col} LIKE '%CAMP%'"
    gj = get_json(f"{usfs_url}/{lid}/query", {
        "where": where, "outFields": "*", "outSR": "4326", "f": "geojson"
    })
    dest = os.path.join(out_camp, "wi_up_usfs_campgrounds.geojson")
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(gj, f)
    print(f"Saved WI & UP Federal Campgrounds -> wi_up_usfs_campgrounds.geojson ({len(gj.get('features', []))} features)")