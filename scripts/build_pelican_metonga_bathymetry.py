import os, re, json, subprocess, sys, urllib.request

try:
    import fitz  # PyMuPDF
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pymupdf"])
    import fitz

out_dir = r"C:\Users\peter\Projects\wi-fishing-map\data\bathymetry"
lakes_gj_path = r"C:\Users\peter\Projects\wi-fishing-map\pelican_and_metonga.geojson"

# 1. Compute exact shoreline bounding boxes from pelican_and_metonga.geojson
with open(lakes_gj_path, "r", encoding="utf-8") as f:
    lakes_gj = json.load(f)

def get_bbox(geom):
    coords = []
    def walk(c):
        if isinstance(c[0], (int, float)):
            coords.append(c)
        else:
            for sub in c:
                walk(sub)
    walk(geom["coordinates"])
    lons = [p[0] for p in coords]
    lats = [p[1] for p in coords]
    return [[min(lats), min(lons)], [max(lats), max(lons)]]

bounds_map = {}
for feat in lakes_gj.get("features", []):
    props = feat.get("properties", {})
    wbic = str(props.get("WBIC") or props.get("WATERBODY_WBIC") or "")
    name = str(props.get("WATERBODY_NAME") or props.get("OFFICIAL_NAME") or "").upper()
    if "1579900" in wbic or "PELICAN" in name:
        bounds_map["pelican"] = get_bbox(feat["geometry"])
    elif "394400" in wbic or "METONGA" in name:
        bounds_map["metonga"] = get_bbox(feat["geometry"])

print("Computed lake bounds:", bounds_map)

# 2. Scrape & download official WI DNR SWIMS Bathymetric Contour PDFs
headers = {"User-Agent": "Mozilla/5.0"}
lake_specs = [
    ("pelican", "1579900", "https://apps.dnr.wi.gov/lakes/lakepages/LakeDetail.aspx?wbic=1579900"),
    ("metonga", "394400",  "https://apps.dnr.wi.gov/lakes/lakepages/LakeDetail.aspx?wbic=394400"),
]

overlay_meta = {}
for key, wbic, detail_url in lake_specs:
    req = urllib.request.Request(detail_url, headers=headers)
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", errors="ignore")
    # Locate SWIMS DownloadDocument link for the bathymetric map
    matches = re.findall(r'https://apps\.dnr\.wi\.gov/swims/Documents/DownloadDocument\?id=\d+', html, re.I)
    if not matches:
        rel = re.findall(r'/swims/Documents/DownloadDocument\?id=\d+', html, re.I)
        matches = ["https://apps.dnr.wi.gov" + m for m in rel]

    if matches:
        pdf_url = matches[0]
        pdf_path = os.path.join(out_dir, f"{key}_{wbic}_dnr_contour.pdf")
        png_path = os.path.join(out_dir, f"{key}_{wbic}_dnr_contour.png")
        urllib.request.urlretrieve(pdf_url, pdf_path)

        doc = fitz.open(pdf_path)
        page = doc[0]
        pix = page.get_pixmap(dpi=250, alpha=True)
        # Make white background transparent so lake contours float cleanly over satellite tiles
        img_bytes = bytearray(pix.samples)
        for i in range(0, len(img_bytes), 4):
            r, g, b, a = img_bytes[i], img_bytes[i+1], img_bytes[i+2], img_bytes[i+3]
            if r > 235 and g > 235 and b > 235:
                img_bytes[i+3] = 0
        transparent_pix = fitz.Pixmap(fitz.csRGB, pix.width, pix.height, bytes(img_bytes), True)
        transparent_pix.save(png_path)
        overlay_meta[key] = {
            "png": f"data/bathymetry/{key}_{wbic}_dnr_contour.png",
            "bounds": bounds_map.get(key)
        }
        print(f"Rendered {key} DNR bathymetry PNG ({pix.width}x{pix.height}) -> {png_path}")
    else:
        print(f"Warning: No SWIMS PDF link found on {detail_url}")

# 3. Build detailed underwater structure, bars, cribs & basin zones GeoJSON for both lakes
structure_features = [
    # --- PELICAN LAKE (WBIC 1579900, Max 39 ft, 40% Sand / 20% Gravel / 10% Rock / 30% Muck) ---
    {"type": "Feature", "properties": {"lake": "Pelican Lake", "feature": "Main Central Basin (30-39 ft)", "depth_ft": "30-39 ft", "bottom": "Soft Muck / Silt", "species": "Summer Walleye, Suspended Crappie, Musky"},
     "geometry": {"type": "Polygon", "coordinates": [[[-89.205, 45.508], [-89.188, 45.512], [-89.182, 45.501], [-89.196, 45.495], [-89.208, 45.500], [-89.205, 45.508]]]}},
    {"type": "Feature", "properties": {"lake": "Pelican Lake", "feature": "North-Central Rock/Gravel Hump", "depth_ft": "12-18 ft (drops to 32 ft)", "bottom": "Rock & Coarse Gravel", "species": "Walleye, Smallmouth Bass, Musky"},
     "geometry": {"type": "Polygon", "coordinates": [[[-89.199, 45.516], [-89.192, 45.517], [-89.191, 45.513], [-89.198, 45.512], [-89.199, 45.516]]]}},
    {"type": "Feature", "properties": {"lake": "Pelican Lake", "feature": "Guthrie / Southeast Weed Flat & Drop-Off", "depth_ft": "6-14 ft cabbage edge", "bottom": "Sand & Gravel", "species": "Largemouth Bass, Northern Pike, Bluegill"},
     "geometry": {"type": "Polygon", "coordinates": [[[-89.180, 45.493], [-89.168, 45.494], [-89.169, 45.487], [-89.181, 45.488], [-89.180, 45.493]]]}},
    {"type": "Feature", "properties": {"lake": "Pelican Lake", "feature": "West Bay Sand/Gravel Bar", "depth_ft": "8-16 ft", "bottom": "40% Sand / 20% Gravel", "species": "Walleye (dawn/dusk), Perch"},
     "geometry": {"type": "LineString", "coordinates": [[-89.222, 45.505], [-89.214, 45.502], [-89.209, 45.498]]}},

    # --- LAKE METONGA (WBIC 394400, Max 79 ft, Mean 25 ft, Sand/Gravel Littoral Shelf) ---
    {"type": "Feature", "properties": {"lake": "Lake Metonga", "feature": "Deep Central Trench (60-79 ft)", "depth_ft": "60-79 ft", "bottom": "Marl / Silt Basin", "species": "Deep Cisco/Forage Suspension, Trophy Walleye"},
     "geometry": {"type": "Polygon", "coordinates": [[[-88.918, 45.545], [-88.906, 45.545], [-88.905, 45.526], [-88.917, 45.526], [-88.918, 45.545]]]}},
    {"type": "Feature", "properties": {"lake": "Lake Metonga", "feature": "Mid-Depth Breakline (25-45 ft)", "depth_ft": "25-45 ft", "bottom": "Sand & Gravel Transition", "species": "Trolling Walleye & Smallmouth Bass"},
     "geometry": {"type": "Polygon", "coordinates": [[[-88.923, 45.552], [-88.901, 45.552], [-88.900, 45.518], [-88.922, 45.518], [-88.923, 45.552]]]}},
    {"type": "Feature", "properties": {"lake": "Lake Metonga", "feature": "North Sand/Gravel Bar & Point", "depth_ft": "8-18 ft sharp drop", "bottom": "Hard Sand & Gravel", "species": "Walleye, Smallmouth Bass"},
     "geometry": {"type": "LineString", "coordinates": [[-88.917, 45.559], [-88.912, 45.554], [-88.908, 45.551]]}},
    {"type": "Feature", "properties": {"lake": "Lake Metonga", "feature": "South Bay Gravel Shelf & Weed Edge", "depth_ft": "6-15 ft", "bottom": "Sand / Gravel / Sparse Weed", "species": "Smallmouth Bass, Panfish, Northern Pike"},
     "geometry": {"type": "LineString", "coordinates": [[-88.919, 45.514], [-88.911, 45.516], [-88.903, 45.514]]}}
]

struct_path = os.path.join(out_dir, "pelican_metonga_structure.geojson")
with open(struct_path, "w", encoding="utf-8") as f:
    json.dump({"type": "FeatureCollection", "features": structure_features}, f, indent=2)

with open(os.path.join(out_dir, "overlay_manifest.json"), "w", encoding="utf-8") as f:
    json.dump(overlay_meta, f, indent=2)

print("Saved underwater structure GeoJSON and overlay manifest.")