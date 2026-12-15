"""Stage 3 (Dataset 4): Exact SHP Geometry Extraction, Station Proximity & District Hook.

Reads exact polygon rings from the raw .shp binary via .shx offsets for all 6,519
Telangana bounding-box candidate polygons, computes true polygon area (km^2), exports
GeoJSON for GIS/map preview, checks exact point-in-polygon / proximity against all
telemetry stations, and defines the spatial-join hook for authoritative Telangana
district boundaries when provided.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    FIGURES_FLOOD_DIR,
    PROCESSED_FLOOD_DIR,
    RAW_NDEM_EXTRACTED_SHP,
    RAW_NDEM_SHP,
    RAW_NDEM_SHX,
    REPORTS_FLOOD_DIR,
    TELANGANA_BBOX_WGS84,
    TELANGANA_DISTRICTS_PATH,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def resolve_shp_path() -> Path:
    if RAW_NDEM_SHP.is_file():
        return RAW_NDEM_SHP
    if RAW_NDEM_EXTRACTED_SHP.is_file():
        return RAW_NDEM_EXTRACTED_SHP
    raise FileNotFoundError("Could not find NDEM_All_India_Flood_Innundation_1998_to_2022.shp")


def read_polygon_by_index(shp_f, shx_f, record_idx: int) -> list[list[list[float]]]:
    """Read polygon rings [[[lon, lat], ...], ...] using .shx 8-byte index offset."""
    shx_f.seek(100 + record_idx * 8)
    offset_words, _ = struct.unpack(">II", shx_f.read(8))
    shp_f.seek(offset_words * 2 + 8)  # skip 8-byte record header
    shape_type = struct.unpack("<I", shp_f.read(4))[0]
    if shape_type != 5:
        return []
    _bbox = struct.unpack("<4d", shp_f.read(32))
    num_parts, num_points = struct.unpack("<II", shp_f.read(8))
    parts = list(struct.unpack(f"<{num_parts}I", shp_f.read(4 * num_parts)))
    pts_raw = struct.unpack(f"<{2 * num_points}d", shp_f.read(16 * num_points))
    pts = [[pts_raw[2 * k], pts_raw[2 * k + 1]] for k in range(num_points)]

    rings = []
    for p_i in range(num_parts):
        start = parts[p_i]
        end = parts[p_i + 1] if p_i + 1 < num_parts else num_points
        rings.append(pts[start:end])
    return rings


def polygon_area_km2(rings: list[list[list[float]]], centroid_lat: float) -> float:
    """Compute signed shoelace ring area converted approximately to km^2."""
    if not rings:
        return 0.0
    km_lat = 111.32
    km_lon = 111.32 * float(np.cos(np.radians(centroid_lat)))
    total_deg2 = 0.0
    for idx, ring in enumerate(rings):
        if len(ring) < 3:
            continue
        arr = np.asarray(ring, dtype=float)
        x, y = arr[:, 0], arr[:, 1]
        area = 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))
        total_deg2 += area if idx == 0 else -area
    return max(0.0, total_deg2 * km_lat * km_lon)


def point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    """Pure-Python ray-casting point-in-polygon check."""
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


def point_in_polygon(lon: float, lat: float, rings: list[list[list[float]]]) -> bool:
    if not rings or not point_in_ring(lon, lat, rings[0]):
        return False
    for hole in rings[1:]:
        if point_in_ring(lon, lat, hole):
            return False
    return True


def haversine_km(lat1: float, lon1: float, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    r = 6371.0
    p1 = np.radians(lat1)
    p2 = np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(lon2 - lon1)
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.minimum(1.0, np.sqrt(a)))


def spatial_join_telangana_districts(candidates_df: pd.DataFrame, boundary_path: Path = TELANGANA_DISTRICTS_PATH) -> dict:
    """Apply authoritative Telangana district boundary spatial join when file exists."""
    if not boundary_path.exists():
        return {
            "status": "BLOCKED_MISSING_BOUNDARY_FILE",
            "expected_boundary_path": str(boundary_path),
            "message": (
                "Authoritative Telangana district boundary file not found. Cannot perform "
                "official administrative boundary clipping or district assignment without it."
            ),
        }

    geo = json.loads(boundary_path.read_text(encoding="utf-8"))
    features = geo.get("features", [])
    dist_map = []
    for feat in features:
        props = feat.get("properties", {})
        dist_name = props.get("district") or props.get("DISTRICT") or props.get("dtname") or props.get("name") or "UNKNOWN"
        geom = feat.get("geometry", {})
        gtype = geom.get("type")
        polys = [geom["coordinates"]] if gtype == "Polygon" else geom.get("coordinates", [])
        dist_map.append((str(dist_name), polys))

    assigned = []
    for _, row in candidates_df.iterrows():
        lon, lat = float(row["centroid_lon"]), float(row["centroid_lat"])
        found = None
        for dname, polys in dist_map:
            if any(point_in_polygon(lon, lat, poly) for poly in polys):
                found = dname
                break
        assigned.append(found)
    out = candidates_df.copy()
    out["verified_district"] = assigned
    telangana_only = out[out["verified_district"].notna()].copy()
    telangana_only.to_csv(PROCESSED_FLOOD_DIR / "ndem_telangana_verified_districts.csv", index=False)
    return {
        "status": "SUCCESS",
        "verified_telangana_polygons": int(len(telangana_only)),
        "district_counts": telangana_only["verified_district"].value_counts().to_dict(),
    }


def load_station_coordinates() -> pd.DataFrame:
    """Load unique coordinates of stations across Rainfall, Water-Level, and Discharge."""
    frames = []
    rain_p = PROJECT_ROOT / "data" / "processed" / "rainfall_modeling_base.csv"
    if rain_p.exists():
        r = pd.read_csv(rain_p, usecols=["station", "district", "latitude", "longitude"]).drop_duplicates()
        r["source_dataset"] = "Rainfall_Telemetry"
        frames.append(r)
    for tag, fname in [("WaterLevel_006", "rwl_006_processed.csv"), ("WaterLevel_007", "rwl_007_processed.csv")]:
        wp = PROJECT_ROOT / "data" / "processed" / "water_level" / fname
        if wp.exists():
            w = pd.read_csv(wp, usecols=["station", "district", "latitude", "longitude"]).drop_duplicates()
            w["source_dataset"] = tag
            frames.append(w)
    rd_p = PROJECT_ROOT / "data" / "processed" / "river_discharge" / "river_discharge_cleaned.csv"
    if rd_p.exists():
        d = pd.read_csv(rd_p, usecols=["station", "district", "latitude", "longitude"]).drop_duplicates()
        d["source_dataset"] = "River_Discharge_2003_2008"
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def main() -> None:
    shp_path = resolve_shp_path()
    cand_df = pd.read_csv(PROCESSED_FLOOD_DIR / "ndem_telangana_bbox_candidates.csv")

    features = []
    poly_rings_cache: dict[int, list[list[list[float]]]] = {}
    true_areas = []
    vertex_counts = []

    with open(shp_path, "rb") as shp_f, open(RAW_NDEM_SHX, "rb") as shx_f:
        for _, row in cand_df.iterrows():
            idx = int(row["record_index"])
            rings = read_polygon_by_index(shp_f, shx_f, idx)
            poly_rings_cache[idx] = rings
            area_km2 = polygon_area_km2(rings, float(row["centroid_lat"]))
            true_areas.append(area_km2)
            vertex_counts.append(sum(len(r) for r in rings))

            features.append({
                "type": "Feature",
                "properties": {
                    "id": int(row["id"]),
                    "gridcode": int(row["gridcode"]),
                    "record_index": idx,
                    "polygon_area_km2": round(area_km2, 6),
                    "spatial_filter_status": "UNCLIPPED_TELANGANA_BBOX_CANDIDATE",
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": rings,
                },
            })

    cand_df["polygon_area_km2"] = true_areas
    cand_df["vertex_count"] = vertex_counts
    cand_df.to_csv(PROCESSED_FLOOD_DIR / "ndem_telangana_bbox_candidates.csv", index=False)

    geojson_obj = {
        "type": "FeatureCollection",
        "name": "ndem_telangana_bbox_candidates",
        "metadata": {
            "source": "NDEM_All_India_Flood_Innundation_1998_to_2022.shp",
            "crs": "WGS84 (EPSG:4326)",
            "warning": (
                "Filtered by rectangular WGS84 bounding box [77.20..81.85E, 15.80..19.95N] ONLY. "
                "No authoritative Telangana district boundary shapefile was available in the repository; "
                "contains bordering areas outside Telangana and lacks event dates/flood depths."
            ),
        },
        "features": features,
    }
    geojson_path = PROCESSED_FLOOD_DIR / "ndem_telangana_bbox_candidates.geojson"
    geojson_path.write_text(json.dumps(geojson_obj), encoding="utf-8")

    # Cross-check telemetry station proximity to NDEM candidate footprints
    stations_df = load_station_coordinates()
    st_rows = []
    for _, st in stations_df.iterrows():
        lat, lon = float(st["latitude"]), float(st["longitude"])
        dists = haversine_km(lat, lon, cand_df["centroid_lat"].to_numpy(), cand_df["centroid_lon"].to_numpy())
        within_5km = int((dists <= 5.0).sum())
        nearest_km = float(dists.min())
        # Exact point-in-polygon check against nearby bbox candidates
        inside_poly = False
        bbox_hits = cand_df[
            (cand_df["xmin"] <= lon) & (cand_df["xmax"] >= lon)
            & (cand_df["ymin"] <= lat) & (cand_df["ymax"] >= lat)
        ]
        for _, cand in bbox_hits.iterrows():
            if point_in_polygon(lon, lat, poly_rings_cache[int(cand["record_index"])]):
                inside_poly = True
                break
        st_rows.append({
            "source_dataset": st["source_dataset"],
            "station": st["station"],
            "district": st["district"],
            "latitude": lat,
            "longitude": lon,
            "inside_ndem_polygon": inside_poly,
            "ndem_polygons_within_5km": within_5km,
            "nearest_ndem_centroid_km": round(nearest_km, 3),
        })
    st_prox_df = pd.DataFrame(st_rows)
    st_prox_df.to_csv(REPORTS_FLOOD_DIR / "station_ndem_proximity_audit.csv", index=False)

    # Check authoritative district boundary hook
    dist_hook_status = spatial_join_telangana_districts(cand_df)

    # Generate visualization
    fig, ax = plt.subplots(figsize=(9.5, 8.5))
    ax.scatter(
        cand_df["centroid_lon"],
        cand_df["centroid_lat"],
        s=np.clip(cand_df["polygon_area_km2"] * 2.5, 2, 35),
        alpha=0.45,
        color="#3182ce",
        label=f"NDEM Candidate Polygons in BBox (n={len(cand_df)})",
    )
    palette = {
        "Rainfall_Telemetry": ("#38a169", "^", "Rainfall Stations (38)"),
        "WaterLevel_006": ("#dd6b20", "s", "Water Level 006 Stations (26)"),
        "WaterLevel_007": ("#c53030", "D", "Water Level 007 Poduttur (1)"),
        "River_Discharge_2003_2008": ("#805ad5", "*", "Discharge Stations 2003-08 (6)"),
    }
    for src, (col, mrk, lbl) in palette.items():
        sub = stations_df[stations_df["source_dataset"] == src]
        if len(sub):
            ax.scatter(sub["longitude"], sub["latitude"], c=col, marker=mrk, s=55 if mrk != "*" else 110, edgecolor="white", linewidth=0.5, label=lbl, zorder=5)
    b = TELANGANA_BBOX_WGS84
    ax.set_xlim(b["lon_min"] - 0.1, b["lon_max"] + 0.1)
    ax.set_ylim(b["lat_min"] - 0.1, b["lat_max"] + 0.1)
    ax.set_title("NDEM 1998-2022 Flood Footprints (Coarse Telangana BBox) vs Telemetry Stations\n[Note: Unclipped by Official District Polygon — Missing Boundary File]")
    ax.set_xlabel("Longitude (deg E, WGS84)")
    ax.set_ylabel("Latitude (deg N, WGS84)")
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIGURES_FLOOD_DIR / "01_ndem_telangana_bbox_map.png", dpi=150)
    plt.close(fig)

    summary = {
        "candidate_polygons_in_telangana_bbox": int(len(cand_df)),
        "total_true_polygon_area_km2": float(cand_df["polygon_area_km2"].sum()),
        "median_polygon_area_km2": float(cand_df["polygon_area_km2"].median()),
        "max_polygon_area_km2": float(cand_df["polygon_area_km2"].max()),
        "stations_inside_ndem_polygon": int(st_prox_df["inside_ndem_polygon"].sum()),
        "stations_within_5km_of_ndem_centroid": int((st_prox_df["ndem_polygons_within_5km"] > 0).sum()),
        "district_spatial_join_status": dist_hook_status,
        "geojson_bytes": int(geojson_path.stat().st_size),
    }
    with open(REPORTS_FLOOD_DIR / "02_spatial_extraction_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=== NDEM SPATIAL EXTRACTION & STATION PROXIMITY COMPLETE ===")
    print(json.dumps({
        "candidates": summary["candidate_polygons_in_telangana_bbox"],
        "total_area_km2": round(summary["total_true_polygon_area_km2"], 2),
        "stations_inside_polygon": summary["stations_inside_ndem_polygon"],
        "stations_within_5km": summary["stations_within_5km_of_ndem_centroid"],
        "district_join": dist_hook_status["status"],
    }, indent=2))


if __name__ == "__main__":
    main()
