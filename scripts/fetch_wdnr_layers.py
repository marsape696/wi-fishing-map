import os, json, urllib.request, urllib.parse

out_wdnr = r"C:\Users\peter\Projects\wi-fishing-map\data\wdnr"
out_camp = r"C:\Users\peter\Projects\wi-fishing-map\data\campgrounds"

def get_json(url, params=None, timeout=90):
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def save_geojson(data, dest_path, label):
    count = len(data.get("features", []))
    with open(dest_path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    print(f"Saved {label} -> {os.path.basename(dest_path)} ({count} features)")

# 1. WDNR 5k Hydro Pilot (tight Sheboygan Harbor, Lower Sheboygan, Onion & Black River bbox)
hydro_url = "https://services5.arcgis.com/Ul9AyFFeFTjf08DW/arcgis/rest/services/WDNR_HYDRO_5K_PILOT/FeatureServer"
sheb_bbox = "-87.76,43.71,-87.69,43.78"

meta = get_json(hydro_url, {"f": "json"})
for lyr in meta.get("layers", []):
    lid, lname = lyr["id"], lyr["name"]
    if any(k in lname.upper() for k in ["FLOWLINE", "WATERBODY"]):
        slug = "flowlines" if "FLOWLINE" in lname.upper() else "waterbodies"
        fields = [f["name"] for f in lyr.get("fields", []) if "NAME" in f["name"].upper() or f["name"].upper() in ("OBJECTID", "WBIC", "HYDROTYPE")]
        out_fields = ",".join(fields) if fields else "OBJECTID"
        gj = get_json(f"{hydro_url}/{lid}/query", {
            "where": "1=1",
            "geometry": sheb_bbox,
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4326",
            "spatialRel": "esriSpatialRelIntersects",
            "outFields": out_fields,
            "maxAllowableOffset": "0.00005",
            "outSR": "4326",
            "f": "geojson"
        })
        save_geojson(gj, os.path.join(out_wdnr, f"sheboygan_5k_{slug}.geojson"), f"WDNR 5k {lname}")

# 2. WI DNR Managed Lands (State Parks & Forests for Minnie Winnie 31H trip planning)
parks_search = get_json("https://www.arcgis.com/sharing/rest/search", {
    "q": 'title:"DNR Managed Lands" Wisconsin',
    "num": 10, "f": "json"
})
parks_url = next((r["url"].rstrip("/") for r in parks_search.get("results", []) if "Server" in (r.get("url") or "")), None)

if parks_url:
    pmeta = get_json(parks_url, {"f": "json"})
    pid = pmeta.get("layers", [{"id": 0}])[0]["id"]
    pgj = get_json(f"{parks_url}/{pid}/query", {
        "where": "PROP_TYPE LIKE '%STATE PARK%' OR PROP_TYPE LIKE '%STATE FOREST%'",
        "outFields": "OBJECTID,PROP_NAME,PROP_TYPE,COUNTY,ACRES",
        "maxAllowableOffset": "0.001",
        "outSR": "4326",
        "f": "geojson"
    })
    save_geojson(pgj, os.path.join(out_camp, "wi_state_parks_forests.geojson"), "WI State Parks & Forests")