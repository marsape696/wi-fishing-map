import os, glob, shutil, pyogrio, geopandas as gpd

os.environ["OGR_S57_OPTIONS"] = "SPLIT_MULTIPOINT=ON,ADD_SOUNDG_DEPTH=ON"

enc_root = r"C:\Users\peter\Downloads\WI_ENCs\ENC_ROOT"
out_dir = r"C:\Users\peter\Projects\wi-fishing-map\data\noaa"

# Sheboygan Harbor & Piers bounding box (43.71-43.79 N, -87.74 to -87.67 W)
sheb_lon, sheb_lat = -87.705, 43.750

matched_charts = []
for path in glob.glob(os.path.join(enc_root, "**", "*.000"), recursive=True):
    cell = os.path.splitext(os.path.basename(path))[0]
    if not cell.startswith(("US4", "US5")):
        continue
    try:
        info = pyogrio.read_info(path, layer="M_COVR")
        minx, miny, maxx, maxy = info["total_bounds"]
        if minx <= sheb_lon <= maxx and miny <= sheb_lat <= maxy:
            print(f"Matched Sheboygan cell: {cell} (bounds: {minx:.3f}, {miny:.3f} to {maxx:.3f}, {maxy:.3f})")
            dest = os.path.join(out_dir, os.path.basename(path))
            shutil.copy2(path, dest)
            matched_charts.append(dest)
    except Exception:
        pass

for chart in matched_charts:
    cell = os.path.splitext(os.path.basename(chart))[0].lower()
    layers = [l[0] for l in pyogrio.list_layers(chart)]
    print(f"Extracting {cell} ({len(layers)} S-57 layers)...")

    if "SOUNDG" in layers:
        gdf = gpd.read_file(chart, layer="SOUNDG").to_crs("EPSG:4326")
        depths_m = [geom.z if geom.has_z else None for geom in gdf.geometry]
        gdf["depth_m"] = [round(d, 2) if d is not None else None for d in depths_m]
        gdf["depth_ft"] = [round(d * 3.28084, 1) if d is not None else None for d in depths_m]
        keep = [c for c in ["depth_ft", "depth_m", "QUASOU", "geometry"] if c in gdf.columns]
        gdf[keep].to_file(os.path.join(out_dir, f"{cell}_soundings.geojson"), driver="GeoJSON")
        print(f"  -> Saved {cell}_soundings.geojson ({len(gdf)} points)")

    for lyr, suffix in [("DEPCNT", "contours"), ("DEPARE", "depth_areas"), ("SLCONS", "piers_structures")]:
        if lyr in layers:
            gdf = gpd.read_file(chart, layer=lyr).to_crs("EPSG:4326")
            for col in ["VALDCO", "DRVAL1", "DRVAL2"]:
                if col in gdf.columns:
                    gdf[f"{col}_ft"] = (gdf[col].astype(float) * 3.28084).round(1)
            gdf.to_file(os.path.join(out_dir, f"{cell}_{suffix}.geojson"), driver="GeoJSON")
            print(f"  -> Saved {cell}_{suffix}.geojson ({len(gdf)} features)")