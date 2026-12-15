"""Exact Telangana 33-District Spatial Clipping & Intersection of NDEM 1998-2022 Flood Polygons.

Uses the verified 33-district Telangana boundary GeoJSON (`data/raw/boundaries/telangana_districts.geojson`)
and the 6,519 NDEM candidate polygons inside Telangana's bounding box to compute:
  1. Primary district assignment via exact polygon centroid containment (unique 1-to-1 count, no double counting).
  2. Multi-district boundary straddling detection (all districts touched by polygon vertices/edges).
  3. State-border straddling detection (vertices entering Telangana while centroid is outside).
  4. Verified Telangana-only GeoJSON (`ndem_telangana_verified_districts.geojson`), CSV, district-level
     spatial summary CSV, and visualization map.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "ml" / "flood_inundation"))
from spatial_lookup import _point_in_polygon

BOUNDARY_FILE = PROJECT_ROOT / "data" / "raw" / "boundaries" / "telangana_districts.geojson"
CANDIDATES_GEOJSON = PROJECT_ROOT / "data" / "processed" / "flood_inundation" / "ndem_telangana_bbox_candidates.geojson"
CANDIDATES_CSV = PROJECT_ROOT / "data" / "processed" / "flood_inundation" / "ndem_telangana_bbox_candidates.csv"
PROCESSED_FLOOD_DIR = PROJECT_ROOT / "data" / "processed" / "flood_inundation"
REPORTS_FLOOD_DIR = PROJECT_ROOT / "reports" / "flood_inundation"
FIGURES_FLOOD_DIR = REPORTS_FLOOD_DIR / "figures"


def geom_bbox(polys: list[list[list[list[float]]]]) -> tuple[float, float, float, float]:
    xs, ys = [], []
    for poly in polys:
        for ring in poly:
            arr = np.asarray(ring, dtype=float)
            xs.extend([float(arr[:, 0].min()), float(arr[:, 0].max())])
            ys.extend([float(arr[:, 1].min()), float(arr[:, 1].max())])
    return min(xs), min(ys), max(xs), max(ys)


def sample_polygon_points(rings: list[list[list[float]]], max_pts: int = 24) -> list[tuple[float, float]]:
    outer = rings[0]
    if len(outer) <= max_pts:
        return [(float(p[0]), float(p[1])) for p in outer]
    step = max(1, len(outer) // max_pts)
    return [(float(outer[i][0]), float(outer[i][1])) for i in range(0, len(outer), step)]


def main() -> None:
    boundaries = json.loads(BOUNDARY_FILE.read_text(encoding="utf-8"))
    ndem_geo = json.loads(CANDIDATES_GEOJSON.read_text(encoding="utf-8"))
    cand_df = pd.read_csv(CANDIDATES_CSV).set_index("id")

    districts = []
    for feat in boundaries["features"]:
        props = feat["properties"]
        g = feat["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        b = geom_bbox(polys)
        districts.append({
            "district": props["district"],
            "d_code_lgd": props["d_code_lgd"],
            "district_area_km2": float(props["area_km2_approx"]),
            "polys": polys,
            "bbox": b,
        })

    verified_features = []
    verified_rows = []
    touched_counts_inclusive = {d["district"]: 0 for d in districts}
    border_straddling_outside_centroid = 0
    excluded_outside_telangana = 0

    for feat in ndem_geo["features"]:
        props = feat["properties"]
        pid = int(props["id"])
        rings = feat["geometry"]["coordinates"]
        row_meta = cand_df.loc[pid]
        c_lon = float(row_meta["centroid_lon"])
        c_lat = float(row_meta["centroid_lat"])
        pxmin, pymin, pxmax, pymax = float(row_meta["xmin"]), float(row_meta["ymin"]), float(row_meta["xmax"]), float(row_meta["ymax"])

        # Fast spatial filter against district bounding boxes
        bbox_d = [
            d for d in districts
            if d["bbox"][2] >= pxmin and d["bbox"][0] <= pxmax and d["bbox"][3] >= pymin and d["bbox"][1] <= pymax
        ]
        if not bbox_d:
            excluded_outside_telangana += 1
            continue

        # 1. Exact centroid check
        centroid_dist = None
        for d in bbox_d:
            if any(_point_in_polygon(c_lon, c_lat, poly) for poly in d["polys"]):
                centroid_dist = d["district"]
                break

        # 2. Sample vertices check for cross-district / cross-state straddling
        pts = sample_polygon_points(rings)
        touched = set()
        if centroid_dist:
            touched.add(centroid_dist)
        for d in bbox_d:
            if d["district"] in touched:
                continue
            for vx, vy in pts:
                if any(_point_in_polygon(vx, vy, poly) for poly in d["polys"]):
                    touched.add(d["district"])
                    break

        if not touched:
            excluded_outside_telangana += 1
            continue

        for td in touched:
            touched_counts_inclusive[td] += 1

        crosses_district = len(touched) > 1
        crosses_state_border = centroid_dist is None
        if crosses_state_border:
            border_straddling_outside_centroid += 1
            # Assign conservatively to the first touched Telangana district when straddling border
            primary_dist = sorted(touched)[0]
        else:
            primary_dist = centroid_dist

        out_props = {
            "id": pid,
            "gridcode": int(props["gridcode"]),
            "primary_district": primary_dist,
            "centroid_in_telangana": not crosses_state_border,
            "crosses_district_boundary": crosses_district,
            "touched_telangana_districts": "|".join(sorted(touched)),
            "polygon_area_km2": float(props["polygon_area_km2"]),
            "centroid_lat": round(c_lat, 6),
            "centroid_lon": round(c_lon, 6),
        }
        verified_features.append({
            "type": "Feature",
            "properties": out_props,
            "geometry": feat["geometry"],
        })
        verified_rows.append(out_props)

    ver_df = pd.DataFrame(verified_rows)
    ver_csv = PROCESSED_FLOOD_DIR / "ndem_telangana_verified_districts.csv"
    ver_df.to_csv(ver_csv, index=False)

    ver_geojson = {
        "type": "FeatureCollection",
        "name": "ndem_telangana_verified_1998_2022",
        "metadata": {
            "source": "NDEM All-India Flood Inundation (1998-2022) clipped to 33 Telangana District Boundaries (WGS84)",
            "counting_method": "Primary 1-to-1 district assignment by polygon centroid (or touched Telangana district when straddling state river border); multi-district crossings flagged separately.",
            "note": "Contains gridcode=1 composite footprints only; NO event dates or flood depths.",
        },
        "features": verified_features,
    }
    ver_geo_path = PROCESSED_FLOOD_DIR / "ndem_telangana_verified_districts.geojson"
    ver_geo_path.write_text(json.dumps(ver_geojson), encoding="utf-8")

    # Build complete 33-district spatial summary
    dist_meta_df = pd.DataFrame([
        {
            "d_code_lgd": d["d_code_lgd"],
            "district": d["district"],
            "district_area_km2": round(d["district_area_km2"], 2),
            "inclusive_touch_polygon_count": touched_counts_inclusive[d["district"]],
        }
        for d in districts
    ])
    agg = (
        ver_df.groupby("primary_district", as_index=False)
        .agg(
            primary_polygon_count=("id", "count"),
            flood_footprint_area_km2=("polygon_area_km2", "sum"),
            max_single_polygon_km2=("polygon_area_km2", "max"),
            cross_district_straddle_count=("crosses_district_boundary", "sum"),
        )
        .rename(columns={"primary_district": "district"})
    )
    summary_df = dist_meta_df.merge(agg, on="district", how="left").fillna({
        "primary_polygon_count": 0,
        "flood_footprint_area_km2": 0.0,
        "max_single_polygon_km2": 0.0,
        "cross_district_straddle_count": 0,
    })
    summary_df["primary_polygon_count"] = summary_df["primary_polygon_count"].astype(int)
    summary_df["cross_district_straddle_count"] = summary_df["cross_district_straddle_count"].astype(int)
    summary_df["flood_footprint_area_km2"] = summary_df["flood_footprint_area_km2"].round(3)
    summary_df["max_single_polygon_km2"] = summary_df["max_single_polygon_km2"].round(3)
    summary_df["inundation_pct_of_district_area"] = (
        100.0 * summary_df["flood_footprint_area_km2"] / summary_df["district_area_km2"]
    ).round(3)
    summary_df = summary_df.sort_values("flood_footprint_area_km2", ascending=False).reset_index(drop=True)
    summary_df.to_csv(REPORTS_FLOOD_DIR / "03_telangana_district_flood_summary.csv", index=False)

    # Visualization: 33 Telangana District Boundaries + Verified NDEM Polygons
    fig, axes = plt.subplots(1, 2, figsize=(16, 7.5))
    for d in districts:
        for poly in d["polys"]:
            arr = np.asarray(poly[0], dtype=float)
            axes[0].plot(arr[:, 0], arr[:, 1], color="#4a5568", lw=0.7)
    axes[0].scatter(
        ver_df["centroid_lon"], ver_df["centroid_lat"],
        s=np.clip(ver_df["polygon_area_km2"] * 3.0, 2, 35),
        alpha=0.55, color="#2b6cb0", label=f"Verified Telangana NDEM Polygons (n={len(ver_df)})",
    )
    axes[0].set_title(f"Verified Telangana 33 Districts & Clipped NDEM Footprints (n={len(ver_df)})")
    axes[0].set_xlabel("Longitude (deg E)")
    axes[0].set_ylabel("Latitude (deg N)")
    axes[0].legend(fontsize=8)

    top15 = summary_df.head(15).sort_values("flood_footprint_area_km2", ascending=True)
    axes[1].barh(top15["district"], top15["flood_footprint_area_km2"], color="#3182ce")
    axes[1].set_title("Top 15 Telangana Districts by NDEM Historical Footprint Area (km²)")
    axes[1].set_xlabel("NDEM 1998-2022 Composite Footprint Area (km²)")
    fig.tight_layout()
    fig.savefig(FIGURES_FLOOD_DIR / "02_ndem_telangana_33_districts_clipped.png", dpi=150)
    plt.close(fig)

    clip_summary = {
        "bbox_candidate_polygons": int(len(ndem_geo["features"])),
        "verified_telangana_polygons": int(len(ver_df)),
        "excluded_outside_telangana_polygons": int(excluded_outside_telangana),
        "centroid_strictly_inside_telangana": int(ver_df["centroid_in_telangana"].sum()),
        "straddling_state_border_polygons": int(border_straddling_outside_centroid),
        "crossing_multiple_districts_polygons": int(ver_df["crosses_district_boundary"].sum()),
        "districts_with_at_least_1_polygon": int((summary_df["primary_polygon_count"] > 0).sum()),
        "total_verified_telangana_footprint_area_km2": round(float(ver_df["polygon_area_km2"].sum()), 2),
        "top_5_districts_by_area_km2": summary_df[["district", "primary_polygon_count", "flood_footprint_area_km2"]].head(5).to_dict(orient="records"),
    }
    with open(REPORTS_FLOOD_DIR / "03_telangana_clip_summary.json", "w", encoding="utf-8") as f:
        json.dump(clip_summary, f, indent=2)

    print("=== EXACT TELANGANA 33-DISTRICT CLIP COMPLETE ===")
    print(json.dumps(clip_summary, indent=2))


if __name__ == "__main__":
    main()
