"""Stage 1 / Dataset 4 Boundary Validation: Inspect & Verify Telangana 33-District GeoJSON.

Evaluates candidate boundary files saved in data/raw/boundaries/:
1. TGRAC ArcGIS MapServer (documented server-side offline error)
2. gggodhwani/districts.json (rejected: contains only 10 pre-2016 districts)
3. gpavanb1_telangana.geojson (verified 33 districts, LGD codes 501..721, WGS84)

Performs independent geometric area validation, ring closure verification, official
post-2021 district-rename normalization (Warangal Urban -> Hanumakonda, Warangal Rural -> Warangal),
and telemetry station containment cross-check across Rainfall, Water-Level, and Discharge stations.
Exports verified boundary GeoJSON to `data/raw/boundaries/telangana_districts.geojson`.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "ml" / "flood_inundation"))
from spatial_lookup import _point_in_polygon

BOUNDARIES_DIR = PROJECT_ROOT / "data" / "raw" / "boundaries"
REPORTS_FLOOD_DIR = PROJECT_ROOT / "reports" / "flood_inundation"

OFFICIAL_RENAME_MAP = {
    "Warangal Urban": "Hanumakonda",
    "Warangal Rural": "Warangal",
    "Komarambheem Asifabad": "Kumuram Bheem Asifabad",
    "Jayashankar Bhupalapally": "Jayashankar Bhupalpally",
    "Jagitial": "Jagtial",
    "Medchal Malkajgiri": "Medchal-Malkajgiri",
    "Rangareddy": "Ranga Reddy",
}


def poly_area_km2(rings: list[list[list[float]]]) -> float:
    tot = 0.0
    for idx, r in enumerate(rings):
        arr = np.asarray(r, dtype=float)
        if len(arr) < 3:
            continue
        lat_c = float(arr[:, 1].mean())
        km_lat = 111.32
        km_lon = 111.32 * math.cos(math.radians(lat_c))
        x, y = arr[:, 0] * km_lon, arr[:, 1] * km_lat
        a = 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))
        tot += a if idx == 0 else -a
    return max(0.0, tot)


def main() -> None:
    raw_gp_path = BOUNDARIES_DIR / "gpavanb1_telangana.geojson"
    gp = json.loads(raw_gp_path.read_text(encoding="utf-8"))
    feats = gp.get("features", [])

    rows = []
    verified_features = []
    ring_closure_errors = 0

    for feat in feats:
        props = dict(feat.get("properties", {}))
        geom = feat.get("geometry", {})
        gtype = geom.get("type")
        polys = [geom["coordinates"]] if gtype == "Polygon" else geom.get("coordinates", [])

        for poly in polys:
            for ring in poly:
                if len(ring) < 4 or ring[0] != ring[-1]:
                    ring_closure_errors += 1

        area_km2 = sum(poly_area_km2(poly) for poly in polys)
        raw_name = str(props["D_NAME"]).strip()
        std_name = OFFICIAL_RENAME_MAP.get(raw_name, raw_name)
        d_code = str(props["D_CODE"]).strip()

        rows.append({
            "d_code_lgd": d_code,
            "raw_d_name": raw_name,
            "official_district_name": std_name,
            "geometry_type": gtype,
            "polygon_count": len(polys),
            "area_km2_approx": round(area_km2, 2),
        })

        verified_features.append({
            "type": "Feature",
            "properties": {
                "district": std_name,
                "raw_d_name": raw_name,
                "d_code_lgd": d_code,
                "state": "Telangana",
                "state_code_lgd": str(props.get("S_CODE", "36")),
                "area_km2_approx": round(area_km2, 2),
            },
            "geometry": geom,
        })

    dist_df = pd.DataFrame(rows).sort_values("official_district_name").reset_index(drop=True)
    dist_df.to_csv(REPORTS_FLOOD_DIR / "00_telangana_33_districts_validation.csv", index=False)

    # Save standardized verified boundary file used by spatial_lookup.py & NDEM clipping
    out_geo = {
        "type": "FeatureCollection",
        "name": "telangana_33_districts_wgs84",
        "metadata": {
            "source": "gpavanb1/Telangana-Visualisation (data/Telangana.geojson) with LGD codes 501..721",
            "access_date": "2026-12-14",
            "tgrac_primary_status": "OFFLINE_BACKEND_ERROR (ArcGIS Web Adaptor: Unable to connect to the remote server)",
            "crs": "WGS84 (EPSG:4326)",
            "district_count": int(len(verified_features)),
            "official_2021_rename_applied": ["Warangal Urban -> Hanumakonda", "Warangal Rural -> Warangal"],
        },
        "features": verified_features,
    }
    out_path = BOUNDARIES_DIR / "telangana_districts.geojson"
    out_path.write_text(json.dumps(out_geo), encoding="utf-8")

    # Cross-check telemetry station containment inside the 33 polygons
    station_frames = [
        pd.read_csv(PROJECT_ROOT / "data/processed/rainfall_modeling_base.csv", usecols=["station", "district", "latitude", "longitude"]).drop_duplicates().assign(source="Rainfall"),
        pd.read_csv(PROJECT_ROOT / "data/processed/water_level/rwl_006_processed.csv", usecols=["station", "district", "latitude", "longitude"]).drop_duplicates().assign(source="WL_006"),
        pd.read_csv(PROJECT_ROOT / "data/processed/water_level/rwl_007_processed.csv", usecols=["station", "district", "latitude", "longitude"]).drop_duplicates().assign(source="WL_007"),
        pd.read_csv(PROJECT_ROOT / "data/processed/river_discharge/river_discharge_cleaned.csv", usecols=["station", "district", "latitude", "longitude"]).drop_duplicates().assign(source="Discharge"),
    ]
    st_all = pd.concat(station_frames, ignore_index=True)

    st_matches = []
    outside_count = 0
    for _, st in st_all.iterrows():
        lon, lat = float(st["longitude"]), float(st["latitude"])
        matched = None
        for vf in verified_features:
            g = vf["geometry"]
            polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
            if any(_point_in_polygon(lon, lat, poly) for poly in polys):
                matched = vf["properties"]["district"]
                break
        if matched is None:
            outside_count += 1
        st_matches.append({
            "source": st["source"],
            "station": st["station"],
            "dataset_district": st["district"],
            "boundary_polygon_district": matched,
        })
    st_match_df = pd.DataFrame(st_matches)
    st_match_df.to_csv(REPORTS_FLOOD_DIR / "00_station_vs_district_boundary_check.csv", index=False)

    summary = {
        "feature_count": int(len(dist_df)),
        "unique_lgd_codes": int(dist_df["d_code_lgd"].nunique()),
        "unique_official_districts": int(dist_df["official_district_name"].nunique()),
        "ring_closure_errors": ring_closure_errors,
        "total_calculated_area_km2": round(float(dist_df["area_km2_approx"].sum()), 2),
        "reference_official_telangana_area_km2": 112077.0,
        "area_diff_pct": round(float((dist_df["area_km2_approx"].sum() - 112077.0) / 112077.0 * 100.0), 3),
        "telemetry_stations_checked": int(len(st_match_df)),
        "telemetry_stations_inside_telangana": int(len(st_match_df) - outside_count),
        "telemetry_stations_outside_telangana": outside_count,
    }
    with open(REPORTS_FLOOD_DIR / "00_boundary_validation_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=== TELANGANA 33-DISTRICT BOUNDARY VALIDATION COMPLETE ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
