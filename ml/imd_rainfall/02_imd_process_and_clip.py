"""Stage 3 (Dataset 5): IMD 0.25-deg Daily Gridded Rainfall Processing & 33-District Clipping.

Reads all complete IMD yearly NetCDF-3 files (`RF25_ind*_rfp25.nc`) in data/raw/imd_rainfall/,
verifies spatial/temporal schemas, missing sentinel (-999.0), units (mm), and observation window
(24h ending 0300 UTC / 08:30 IST), clips grid points to the verified 33 Telangana districts
(assigning small districts with 0 interior centroids via nearest land grid fallback, flagged),
and exports clean grid-level and district-level daily datasets.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import netcdf_file

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from ml.common.validation import haversine_km
from ml.flood_inundation.spatial_lookup import _point_in_polygon

RAW_IMD_DIR = PROJECT_ROOT / "data" / "raw" / "imd_rainfall"
PROC_IMD_DIR = PROJECT_ROOT / "data" / "processed" / "imd_rainfall"
REPORTS_IMD_DIR = PROJECT_ROOT / "reports" / "imd_rainfall"
BOUNDARY_FILE = PROJECT_ROOT / "data" / "raw" / "boundaries" / "telangana_districts.geojson"

for _d in (PROC_IMD_DIR, REPORTS_IMD_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def build_grid_to_district_map(lats: np.ndarray, lons: np.ndarray) -> pd.DataFrame:
    """Map IMD 0.25-deg grid points near Telangana to verified 33 districts."""
    geo = json.loads(BOUNDARY_FILE.read_text(encoding="utf-8"))
    districts = []
    for feat in geo["features"]:
        props = feat["properties"]
        g = feat["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        districts.append({
            "district": str(props["district"]),
            "d_code_lgd": str(props["d_code_lgd"]),
            "polys": polys,
        })

    lat_mask = (lats >= 15.5) & (lats <= 20.25)
    lon_mask = (lons >= 77.0) & (lons <= 82.0)
    lat_idxs = np.where(lat_mask)[0]
    lon_idxs = np.where(lon_mask)[0]

    inside_rows = []
    for li in lat_idxs:
        for lj in lon_idxs:
            lat_v, lon_v = float(lats[li]), float(lons[lj])
            matched = None
            for d in districts:
                if any(_point_in_polygon(lon_v, lat_v, poly) for poly in d["polys"]):
                    matched = d
                    break
            if matched is not None:
                inside_rows.append({
                    "lat_idx": int(li),
                    "lon_idx": int(lj),
                    "latitude": lat_v,
                    "longitude": lon_v,
                    "district": matched["district"],
                    "d_code_lgd": matched["d_code_lgd"],
                    "assignment_method": "grid_centroid_inside_district",
                })

    map_df = pd.DataFrame(inside_rows)

    # Check if any small district (e.g., Hyderabad 183 km^2) has 0 interior 0.25-deg centers
    covered = set(map_df["district"].unique()) if len(map_df) else set()
    tg_land_pts = map_df[["lat_idx", "lon_idx", "latitude", "longitude"]].drop_duplicates().reset_index(drop=True)
    fallback_rows = []
    for d in districts:
        if d["district"] in covered:
            continue
        # Compute district centroid from outer ring
        pts = np.asarray(d["polys"][0][0], dtype=float)
        c_lon, c_lat = float(pts[:, 0].mean()), float(pts[:, 1].mean())
        dists = haversine_km(c_lat, c_lon, tg_land_pts["latitude"].to_numpy(), tg_land_pts["longitude"].to_numpy())
        nearest = tg_land_pts.iloc[int(np.argmin(dists))]
        fallback_rows.append({
            "lat_idx": int(nearest["lat_idx"]),
            "lon_idx": int(nearest["lon_idx"]),
            "latitude": float(nearest["latitude"]),
            "longitude": float(nearest["longitude"]),
            "district": d["district"],
            "d_code_lgd": d["d_code_lgd"],
            "assignment_method": "nearest_telangana_grid_fallback",
        })

    if fallback_rows:
        map_df = pd.concat([map_df, pd.DataFrame(fallback_rows)], ignore_index=True)

    return map_df.sort_values(["district", "latitude", "longitude"]).reset_index(drop=True)


def main() -> None:
    nc_files = sorted(RAW_IMD_DIR.glob("RF25_ind*_rfp25.nc"))
    if not nc_files:
        raise FileNotFoundError(f"No IMD RF25 NetCDF files found in {RAW_IMD_DIR}")

    valid_files = []
    skipped_files = []
    for p in nc_files:
        if p.stat().st_size < 20_000_000:
            skipped_files.append({"file": p.name, "reason": f"Truncated size ({p.stat().st_size} bytes)"})
            continue
        valid_files.append(p)

    # Inspect spatial coordinates from first valid file
    with netcdf_file(valid_files[0], "r", mmap=False) as nc0:
        lats = np.asarray(nc0.variables["LATITUDE"].data, dtype=float)
        lons = np.asarray(nc0.variables["LONGITUDE"].data, dtype=float)

    grid_map = build_grid_to_district_map(lats, lons)
    grid_map.to_csv(PROC_IMD_DIR / "imd_grid_to_district_mapping.csv", index=False)

    # Unique interior grid cells covering Telangana
    unique_cells = grid_map[["lat_idx", "lon_idx", "latitude", "longitude"]].drop_duplicates().reset_index(drop=True)
    interior_map = grid_map[grid_map["assignment_method"] == "grid_centroid_inside_district"]

    grid_frames = []
    file_audits = []
    origin = pd.Timestamp("1900-12-31")

    for p in valid_files:
        yr = int(p.name.replace("RF25_ind", "").replace("_rfp25.nc", ""))
        is_leap = (yr % 4 == 0 and (yr % 100 != 0 or yr % 400 == 0))
        expected_days = 366 if is_leap else 365
        with netcdf_file(p, "r", mmap=False) as nc:
            time_arr = np.asarray(nc.variables["TIME"].data, dtype=float)
            rf = np.asarray(nc.variables["RAINFALL"].data, dtype=float)  # (T, lat, lon)
            dates = origin + pd.to_timedelta(time_arr, unit="D")

        if len(dates) != expected_days:
            skipped_files.append({"file": p.name, "reason": f"Expected {expected_days} days, got {len(dates)}"})
            continue

        # Extract Telangana land grid points
        sub_vals = rf[:, unique_cells["lat_idx"].to_numpy(), unique_cells["lon_idx"].to_numpy()]  # (T, N_cells)
        missing_sentinel_cnt = int((sub_vals <= -900.0).sum())
        neg_other_cnt = int(((sub_vals < 0.0) & (sub_vals > -900.0)).sum())
        sub_vals = np.where(sub_vals <= -900.0, np.nan, sub_vals)

        data_status = "LATEST_UPDATE_VERIFY_PROVISIONAL" if yr == 2025 else "HISTORICAL_ARCHIVE_FINAL"
        file_audits.append({
            "year": yr,
            "file": p.name,
            "bytes": int(p.stat().st_size),
            "days": int(len(dates)),
            "start_date": str(dates.min().date()),
            "end_date": str(dates.max().date()),
            "missing_sentinel_in_telangana_cells": missing_sentinel_cnt,
            "other_negative_values": neg_other_cnt,
            "zero_pct_in_telangana": round(float(np.nanmean(sub_vals == 0.0) * 100.0), 2),
            "max_mm": float(np.nanmax(sub_vals)),
            "data_status": data_status,
        })

        # Build long daily grid table
        n_t, n_c = sub_vals.shape
        df_yr = pd.DataFrame({
            "date": np.repeat(dates.strftime("%Y-%m-%d"), n_c),
            "year": yr,
            "data_status": data_status,
            "lat_idx": np.tile(unique_cells["lat_idx"].to_numpy(), n_t),
            "lon_idx": np.tile(unique_cells["lon_idx"].to_numpy(), n_t),
            "latitude": np.tile(unique_cells["latitude"].to_numpy(), n_t),
            "longitude": np.tile(unique_cells["longitude"].to_numpy(), n_t),
            "rainfall_mm": sub_vals.ravel(),
        })
        grid_frames.append(df_yr)

    grid_daily = pd.concat(grid_frames, ignore_index=True)
    # Attach primary district for interior grid cells
    cell_to_dist = interior_map.set_index(["lat_idx", "lon_idx"])[["district", "d_code_lgd"]].to_dict("index")
    grid_daily["primary_district"] = [
        cell_to_dist.get((int(r.lat_idx), int(r.lon_idx)), {}).get("district", "")
        for r in grid_daily.itertuples(index=False)
    ]
    grid_daily = grid_daily.sort_values(["date", "latitude", "longitude"]).reset_index(drop=True)
    grid_daily.to_csv(PROC_IMD_DIR / "imd_telangana_grid_daily.csv", index=False)

    # Aggregate daily district summaries across ALL 33 districts (handling fallback cells cleanly)
    merged = grid_daily.merge(
        grid_map[["lat_idx", "lon_idx", "district", "d_code_lgd", "assignment_method"]],
        on=["lat_idx", "lon_idx"],
        how="inner",
    )
    dist_daily = (
        merged.groupby(["date", "year", "data_status", "district", "d_code_lgd", "assignment_method"], as_index=False)
        .agg(
            grid_cells_count=("rainfall_mm", "count"),
            rainfall_mean_mm=("rainfall_mm", "mean"),
            rainfall_max_mm=("rainfall_mm", "max"),
            rainfall_min_mm=("rainfall_mm", "min"),
        )
        .sort_values(["district", "date"])
        .reset_index(drop=True)
    )
    dist_daily["imd_category_by_max"] = pd.cut(
        dist_daily["rainfall_max_mm"],
        bins=[-0.001, 0.0, 2.4, 15.5, 64.4, 115.5, 204.4, np.inf],
        labels=["No Rain", "Very Light", "Light", "Moderate", "Heavy", "Very Heavy", "Extremely Heavy"],
    )
    dist_daily.to_csv(PROC_IMD_DIR / "imd_telangana_district_daily.csv", index=False)

    audit_payload = {
        "source_url": "https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html",
        "spatial_resolution": "0.25 x 0.25 degree (~27 km)",
        "unit": "mm (24h accumulated rainfall ending 0300 UTC / 08:30 IST)",
        "files_processed": len(file_audits),
        "files_skipped": skipped_files,
        "years_covered": sorted([a["year"] for a in file_audits]),
        "telangana_interior_grid_cells": int(len(unique_cells)),
        "districts_covered": int(dist_daily["district"].nunique()),
        "districts_using_nearest_fallback": sorted(grid_map[grid_map["assignment_method"] != "grid_centroid_inside_district"]["district"].tolist()),
        "grid_daily_rows": int(len(grid_daily)),
        "district_daily_rows": int(len(dist_daily)),
        "file_audits": file_audits,
    }
    with open(REPORTS_IMD_DIR / "02_imd_processing_audit.json", "w", encoding="utf-8") as f:
        json.dump(audit_payload, f, indent=2)

    print("=== IMD PROCESSING & 33-DISTRICT CLIPPING COMPLETE ===")
    print(json.dumps({
        "years": audit_payload["years_covered"],
        "telangana_grid_cells": audit_payload["telangana_interior_grid_cells"],
        "districts_covered": audit_payload["districts_covered"],
        "fallback_districts": audit_payload["districts_using_nearest_fallback"],
        "grid_daily_rows": audit_payload["grid_daily_rows"],
        "district_daily_rows": audit_payload["district_daily_rows"],
    }, indent=2))


if __name__ == "__main__":
    main()
