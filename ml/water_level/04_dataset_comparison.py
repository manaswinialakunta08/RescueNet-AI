"""Phase 4: Structural & Compatibility Comparison of _006, _007, and Rainfall Datasets.

Evaluates:
- Schema, column order, and dtype equivalence between _006 and _007
- Station overlap (exact and normalized) between _006, _007, and rainfall
- Timestamp range overlap and shared unique timestamps
- Measurement unit and datum consistency (MeanSeaLevel vs observed levels)
- Geographic proximity (haversine km) to rainfall stations without equating names
- Safe-combination verdict and prerequisites
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    METRICS_WL_DIR,
    RAW_RAINFALL_PATH,
    RAW_RWL_006_PATH,
    RAW_RWL_007_PATH,
    TIMESTAMP_COL_RAW,
    TIMESTAMP_FORMAT,
    VALUE_COL_RAW,
)


def haversine_km(lat1: float, lon1: float, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    """Great-circle distance in kilometers."""
    r = 6371.0
    p1 = np.radians(lat1)
    p2 = np.radians(lat2)
    dp = np.radians(lat2 - lat1)
    dl = np.radians(lon2 - lon1)
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.sqrt(a))


def run_comparison() -> dict:
    df6 = pd.read_csv(RAW_RWL_006_PATH, low_memory=False)
    df7 = pd.read_csv(RAW_RWL_007_PATH, low_memory=False)
    rf = pd.read_csv(RAW_RAINFALL_PATH, usecols=["Station", "District", "Latitude", "Longitude", "Data Acquisition Time"])

    ts6 = pd.to_datetime(df6[TIMESTAMP_COL_RAW], format=TIMESTAMP_FORMAT)
    ts7 = pd.to_datetime(df7[TIMESTAMP_COL_RAW], format=TIMESTAMP_FORMAT)
    ts_rf = pd.to_datetime(rf["Data Acquisition Time"], format=TIMESTAMP_FORMAT)

    # 1. Schema comparison
    cols6 = list(df6.columns)
    cols7 = list(df7.columns)
    dtypes6 = {c: str(dt) for c, dt in df6.dtypes.items()}
    dtypes7 = {c: str(dt) for c, dt in df7.dtypes.items()}

    # 2. Station overlaps (exact & whitespace/case-normalized)
    st6_raw = sorted(df6["Station"].unique().tolist())
    st7_raw = sorted(df7["Station"].unique().tolist())
    st_rf_raw = sorted(rf["Station"].unique().tolist())

    norm = lambda s: s.strip().lower()
    st6_norm = {norm(s) for s in st6_raw}
    st7_norm = {norm(s) for s in st7_raw}
    st_rf_norm = {norm(s) for s in st_rf_raw}

    # 3. Timestamp overlap
    u_ts6 = set(ts6.dropna().unique())
    u_ts7 = set(ts7.dropna().unique())
    u_ts_rf = set(ts_rf.dropna().unique())

    # 4. Basin / River / Unit / Datum comparison
    basin_info = {
        "006": {
            "rivers": sorted(df6["River"].unique().tolist()),
            "basins": sorted(df6["Basin"].unique().tolist()),
            "tributaries": sorted(df6["Tributary"].unique().tolist()),
            "unit_column": VALUE_COL_RAW,
            "rl_zero_gauge_unique": [int(x) for x in df6["RL_of_zeroGauge"].unique().tolist()],
            "msl_range": [float(df6["MeanSeaLevel"].min()), float(df6["MeanSeaLevel"].max())],
            "wl_q25_med_q75": [
                float(df6[VALUE_COL_RAW].quantile(0.25)),
                float(df6[VALUE_COL_RAW].median()),
                float(df6[VALUE_COL_RAW].quantile(0.75)),
            ],
        },
        "007": {
            "rivers": sorted(df7["River"].unique().tolist()),
            "basins": sorted(df7["Basin"].unique().tolist()),
            "tributaries": sorted(df7["Tributary"].unique().tolist()),
            "unit_column": VALUE_COL_RAW,
            "rl_zero_gauge_unique": [int(x) for x in df7["RL_of_zeroGauge"].unique().tolist()],
            "msl_range": [float(df7["MeanSeaLevel"].min()), float(df7["MeanSeaLevel"].max())],
            "wl_q25_med_q75": [
                float(df7[VALUE_COL_RAW].quantile(0.25)),
                float(df7[VALUE_COL_RAW].median()),
                float(df7[VALUE_COL_RAW].quantile(0.75)),
            ],
        },
    }

    # 5. Nearest rainfall station (spatial proximity only; distinct physical stations)
    wl_coords = pd.concat([
        df6[["Station", "District", "Latitude", "Longitude"]].drop_duplicates().assign(dataset="006"),
        df7[["Station", "District", "Latitude", "Longitude"]].drop_duplicates().assign(dataset="007"),
    ], ignore_index=True)
    rf_coords = rf[["Station", "District", "Latitude", "Longitude"]].drop_duplicates().reset_index(drop=True)

    prox_rows = []
    for _, w in wl_coords.iterrows():
        dists = haversine_km(
            w["Latitude"], w["Longitude"],
            rf_coords["Latitude"].to_numpy(), rf_coords["Longitude"].to_numpy(),
        )
        min_idx = int(np.argmin(dists))
        prox_rows.append({
            "wl_dataset": w["dataset"],
            "wl_station": w["Station"],
            "wl_district": w["District"],
            "nearest_rf_station": rf_coords.loc[min_idx, "Station"],
            "nearest_rf_district": rf_coords.loc[min_idx, "District"],
            "distance_km": round(float(dists[min_idx]), 2),
        })
    prox_df = pd.DataFrame(prox_rows).sort_values("distance_km")
    prox_df.to_csv(METRICS_WL_DIR / "04_wl_to_rainfall_spatial_proximity.csv", index=False)

    comp = {
        "schema_comparison": {
            "exact_same_columns_and_order": cols6 == cols7,
            "exact_same_dtypes": dtypes6 == dtypes7,
            "columns_006_count": len(cols6),
            "columns_007_count": len(cols7),
        },
        "station_overlap": {
            "006_count": len(st6_raw),
            "007_count": len(st7_raw),
            "rainfall_count": len(st_rf_raw),
            "overlap_006_007_exact": sorted(set(st6_raw) & set(st7_raw)),
            "overlap_006_007_normalized": sorted(st6_norm & st7_norm),
            "overlap_wl_rainfall_exact": sorted((set(st6_raw) | set(st7_raw)) & set(st_rf_raw)),
            "overlap_wl_rainfall_normalized": sorted((st6_norm | st7_norm) & st_rf_norm),
        },
        "timestamp_overlap": {
            "006_range": [str(ts6.min()), str(ts6.max())],
            "007_range": [str(ts7.min()), str(ts7.max())],
            "rainfall_range": [str(ts_rf.min()), str(ts_rf.max())],
            "006_unique_ts": len(u_ts6),
            "007_unique_ts": len(u_ts7),
            "shared_006_007_ts": len(u_ts6 & u_ts7),
            "shared_006_rainfall_ts": len(u_ts6 & u_ts_rf),
            "shared_007_rainfall_ts": len(u_ts7 & u_ts_rf),
        },
        "basin_and_datum_comparison": basin_info,
        "nearest_rf_stations_summary": {
            "within_5km_count": int((prox_df["distance_km"] <= 5.0).sum()),
            "within_15km_count": int((prox_df["distance_km"] <= 15.0).sum()),
            "min_distance_km": float(prox_df["distance_km"].min()),
            "max_distance_km": float(prox_df["distance_km"].max()),
            "closest_5_pairs": prox_df.head(5).to_dict(orient="records"),
        },
        "combination_verdict": {
            "can_combine_structurally": True,
            "safe_to_combine_raw_directly": False,
            "reasons": [
                "_006 (Godavari basin, 26 stations) and _007 (Krishna basin, 1 station) share identical 23-column schema, dtypes, and 'meter' column label, with zero overlapping stations and 29,500+ overlapping timestamps.",
                "However, raw concatenation without cleaning would mix 164,575 exact duplicates, 65,232 conflicting (station, timestamp) pairs, corrupted 7.428e9 m values, and multi-regime datum shifts (e.g. Poduttur sitting at ~539m vs <5m vs ~309m, above its 294m MeanSeaLevel).",
                "Recommended: Clean and resolve datum/regime issues per-station first, then combine with explicit `source_dataset` ('006'/'007') and `basin` identifiers if building a multi-basin dataset, or keep separate by basin (Godavari vs Krishna).",
            ],
        },
    }

    with open(METRICS_WL_DIR / "04_dataset_comparison.json", "w", encoding="utf-8") as f:
        json.dump(comp, f, indent=2)

    print("=== PHASE 4: DATASET COMPARISON (_006 vs _007 vs RAINFALL) ===")
    print(f"Identical columns & dtypes (_006 vs _007): {comp['schema_comparison']['exact_same_columns_and_order']} / {comp['schema_comparison']['exact_same_dtypes']}")
    print(f"Overlapping stations (_006 & _007): {comp['station_overlap']['overlap_006_007_normalized']}")
    print(f"Overlapping stations (WL & Rainfall): {comp['station_overlap']['overlap_wl_rainfall_normalized']}")
    print(f"Shared unique timestamps (_006 & _007): {comp['timestamp_overlap']['shared_006_007_ts']:,}")
    print(f"Shared unique timestamps (_006 & Rainfall): {comp['timestamp_overlap']['shared_006_rainfall_ts']:,}")
    print(f"Shared unique timestamps (_007 & Rainfall): {comp['timestamp_overlap']['shared_007_rainfall_ts']:,}")
    print(f"WL stations within 5km of a rainfall station: {comp['nearest_rf_stations_summary']['within_5km_count']} "
          f"(closest={comp['nearest_rf_stations_summary']['min_distance_km']} km)")
    return comp


if __name__ == "__main__":
    run_comparison()
