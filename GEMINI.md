# Wisconsin Fishing & Bathymetry Map Workspace

## Scope
Interactive fishing charts, bathymetry, and shoreline access mapping (index.html, GeoJSON layers, and Python data scripts).
- Target waters: Sheboygan Harbor & piers (Lake Michigan), Sheboygan/Onion/Black Rivers, Pelican Lake, and Lake Metonga.
- Data sources: NOAA NCEI Great Lakes bathymetry / ENC soundings and Wisconsin DNR Open Data (1:5,000 & 1:24,000 hydrography layers).

## Operating Rules
- Write all Markdown, JSON, GeoJSON, CSV, and Python files as **UTF-8 without BOM**; never commit API keys, tokens, credentials, or restricted CUI/ITAR data.
- Keep raw large DEM/raster downloads out of Git; commit only processed, lightweight GeoJSON layers and fetch scripts.
- Verify coordinate reference systems (WGS84 / EPSG:4326) before adding layers to index.html.
- Summarize diffs before committing changes to Git.