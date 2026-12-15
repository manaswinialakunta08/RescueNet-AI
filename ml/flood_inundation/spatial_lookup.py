"""Reusable spatial lookup service for verified Telangana NDEM 1998-2022 flood inundation polygons."""

from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from ml.common.validation import haversine_km, validate_lat_lon

VERIFIED_CSV = PROJECT_ROOT / "data" / "processed" / "flood_inundation" / "ndem_telangana_verified_districts.csv"
VERIFIED_GEOJSON = PROJECT_ROOT / "data" / "processed" / "flood_inundation" / "ndem_telangana_verified_districts.geojson"
BOUNDARY_FILE = PROJECT_ROOT / "data" / "raw" / "boundaries" / "telangana_districts.geojson"


def _point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (lon < (xj - xi) * (lat - yi) / ((yj - yi) + 1e-18) + xi):
            inside = not inside
        j = i
    return inside


def _point_in_polygon(lon: float, lat: float, rings: list[list[list[float]]]) -> bool:
    if not rings or not _point_in_ring(lon, lat, rings[0]):
        return False
    for hole in rings[1:]:
        if _point_in_ring(lon, lat, hole):
            return False
    return True


@lru_cache(maxsize=1)
def _load_ndem_index() -> tuple[pd.DataFrame, dict[int, list[list[list[float]]]], dict[int, tuple[float, float, float, float]]]:
    if not VERIFIED_CSV.exists() or not VERIFIED_GEOJSON.exists():
        raise FileNotFoundError(
            "Verified Telangana NDEM files missing. Run 01_ndem_audit.py, "
            "02_spatial_extraction_and_lookup.py, and 03_exact_district_clip_and_summary.py."
        )
    df = pd.read_csv(VERIFIED_CSV)
    geo = json.loads(VERIFIED_GEOJSON.read_text(encoding="utf-8"))
    rings_by_id = {}
    bbox_by_id = {}
    for feat in geo.get("features", []):
        pid = int(feat["properties"]["id"])
        rings = feat["geometry"]["coordinates"]
        rings_by_id[pid] = rings
        arr = np.asarray(rings[0], dtype=float)
        bbox_by_id[pid] = (float(arr[:, 0].min()), float(arr[:, 1].min()), float(arr[:, 0].max()), float(arr[:, 1].max()))
    return df, rings_by_id, bbox_by_id


@lru_cache(maxsize=1)
def _load_district_boundaries() -> list[tuple[str, str, list]]:
    if not BOUNDARY_FILE.exists():
        return []
    geo = json.loads(BOUNDARY_FILE.read_text(encoding="utf-8"))
    out = []
    for feat in geo.get("features", []):
        props = feat["properties"]
        g = feat["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        out.append((str(props["district"]), str(props["d_code_lgd"]), polys))
    return out


def lookup_district_for_point(latitude: float, longitude: float) -> dict | None:
    """Resolve official Telangana district name and LGD code for (lat, lon)."""
    for dname, dcode, polys in _load_district_boundaries():
        if any(_point_in_polygon(longitude, latitude, poly) for poly in polys):
            return {"district": dname, "d_code_lgd": dcode}
    return None


def lookup_historical_inundation(
    latitude: float,
    longitude: float,
    radius_km: float = 5.0,
) -> dict:
    """Query verified Telangana NDEM 1998-2022 inundation polygons containing or near (lat, lon)."""
    if not np.isfinite(radius_km) or radius_km <= 0.0 or radius_km > 100.0:
        raise ValueError("`radius_km` must be a finite number in (0, 100].")
    _, coord_warnings = validate_lat_lon(latitude, longitude)

    df, rings_by_id, bbox_by_id = _load_ndem_index()
    dist_info = lookup_district_for_point(latitude, longitude)
    dists = haversine_km(latitude, longitude, df["centroid_lat"].to_numpy(), df["centroid_lon"].to_numpy())
    df_work = df.copy()
    df_work["distance_km"] = dists

    containing_ids = []
    for pid in df_work["id"].to_numpy(dtype=int):
        xmin, ymin, xmax, ymax = bbox_by_id[pid]
        if xmin <= longitude <= xmax and ymin <= latitude <= ymax:
            if _point_in_polygon(longitude, latitude, rings_by_id[pid]):
                containing_ids.append(int(pid))

    nearby = df_work[df_work["distance_km"] <= radius_km].sort_values("distance_km")
    nearest_km = round(float(dists.min()), 3) if len(dists) else None

    return {
        "query": {"latitude": latitude, "longitude": longitude, "radius_km": radius_km},
        "verified_district": dist_info["district"] if dist_info else None,
        "verified_district_lgd_code": dist_info["d_code_lgd"] if dist_info else None,
        "source": "NDEM All-India Flood Inundation (1998-2022 composite, WGS84) clipped to 33 Telangana Districts",
        "boundary_clip_status": "VERIFIED_33_TELANGANA_DISTRICTS_WGS84",
        "point_inside_ndem_polygon": len(containing_ids) > 0,
        "containing_polygon_ids": containing_ids,
        "nearby_polygon_count": int(len(nearby)),
        "nearby_total_area_km2": round(float(nearby["polygon_area_km2"].sum()), 4) if len(nearby) else 0.0,
        "nearest_polygon_centroid_km": nearest_km,
        "sample_nearby_polygons": [
            {
                "id": int(r["id"]),
                "primary_district": str(r["primary_district"]),
                "gridcode": int(r["gridcode"]),
                "distance_km": round(float(r["distance_km"]), 3),
                "polygon_area_km2": round(float(r["polygon_area_km2"]), 4),
                "centroid": [round(float(r["centroid_lat"]), 6), round(float(r["centroid_lon"]), 6)],
            }
            for _, r in nearby.head(10).iterrows()
        ],
        "warnings": coord_warnings,
        "limitations": [
            "NDEM polygons contain gridcode=1 ONLY with no event dates, flood depths, or return periods.",
            "Does NOT indicate current flood risk; serves strictly as historical GIS spatial context.",
        ],
    }
