"""Phase 1: Project and Rainfall Dataset Inspection.

Performs read-only inspection of the raw Telangana SW rainfall CSV and checks
schema compatibility with sibling datasets in data/raw/ without modifying any
source files.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    METRICS_DIR,
    RAW_DISCHARGE_PATH,
    RAW_RAINFALL_PATH,
    RAW_WATER_LEVELS_006_PATH,
    RAW_WATER_LEVELS_007_PATH,
    TIMESTAMP_COL_RAW,
    TIMESTAMP_FORMAT,
    VALUE_COL_RAW,
)


def inspect_rainfall_dataset() -> dict:
    """Inspect the raw rainfall dataset and save structured inspection findings."""
    df = pd.read_csv(RAW_RAINFALL_PATH, low_memory=False)
    ts = pd.to_datetime(df[TIMESTAMP_COL_RAW], format=TIMESTAMP_FORMAT, errors="coerce")
    val = df[VALUE_COL_RAW]

    # Placeholder missing check (e.g., '-', empty strings, whitespace)
    placeholder_counts = {}
    for col in df.columns:
        if pd.api.types.is_string_dtype(df[col]) or df[col].dtype == object:
            stripped = df[col].astype(str).str.strip()
            dash_count = int((stripped == "-").sum())
            empty_count = int((stripped == "").sum())
            if dash_count > 0 or empty_count > 0:
                placeholder_counts[col] = {"dash": dash_count, "empty": empty_count}

    # Station-to-coordinate & district consistency
    station_meta = (
        df.groupby("Station")
        .agg(
            n_rows=("SlNo", "count"),
            n_districts=("District", "nunique"),
            districts=("District", lambda s: sorted(s.unique().tolist())),
            n_lat=("Latitude", "nunique"),
            n_lon=("Longitude", "nunique"),
            lat=("Latitude", "first"),
            lon=("Longitude", "first"),
        )
        .reset_index()
    )
    shared_lon = (
        station_meta.groupby("lon")["Station"]
        .apply(list)
        .loc[lambda s: s.str.len() > 1]
        .to_dict()
    )
    shared_lat = (
        station_meta.groupby("lat")["Station"]
        .apply(list)
        .loc[lambda s: s.str.len() > 1]
        .to_dict()
    )

    district_lgd_check = (
        df.groupby("District")["District LGD Code"]
        .nunique()
        .to_dict()
    )

    # Sibling dataset headers for context (read only first 5 rows)
    sibling_info = {}
    for name, path in [
        ("water_levels_006", RAW_WATER_LEVELS_006_PATH),
        ("water_levels_007", RAW_WATER_LEVELS_007_PATH),
        ("discharge", RAW_DISCHARGE_PATH),
    ]:
        if path.exists():
            sub = pd.read_csv(path, nrows=5)
            sibling_info[name] = {
                "file": path.name,
                "size_bytes": path.stat().st_size,
                "columns": list(sub.columns),
            }

    desc = val.describe(percentiles=[0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]).to_dict()
    summary = {
        "file_path": str(RAW_RAINFALL_PATH),
        "file_size_bytes": RAW_RAINFALL_PATH.stat().st_size,
        "shape": {"rows": int(df.shape[0]), "columns": int(df.shape[1])},
        "columns": list(df.columns),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "nan_missing_counts": {col: int(cnt) for col, cnt in df.isna().sum().items()},
        "placeholder_missing_counts": placeholder_counts,
        "unparsed_timestamps": int(ts.isna().sum()),
        "date_range": {
            "filename_implied": "2021-2025",
            "actual_min": str(ts.min()),
            "actual_max": str(ts.max()),
            "years_present": sorted(ts.dt.year.unique().tolist()),
        },
        "counts": {
            "unique_slno": int(df["SlNo"].nunique()),
            "unique_stations": int(df["Station"].nunique()),
            "unique_districts": int(df["District"].nunique()),
            "unique_timestamps": int(ts.nunique()),
            "unique_latitudes": int(df["Latitude"].nunique()),
            "unique_longitudes": int(df["Longitude"].nunique()),
        },
        "categorical_unique_values": {
            "Agency": sorted(df["Agency"].unique().tolist()),
            "State": sorted(df["State"].unique().tolist()),
            "State LGD Code": [int(x) for x in sorted(df["State LGD Code"].unique().tolist())],
            "Districts": sorted(df["District"].unique().tolist()),
            "Stations": sorted(df["Station"].unique().tolist()),
        },
        "station_metadata_checks": {
            "any_station_multiple_districts": bool((station_meta["n_districts"] > 1).any()),
            "any_station_multiple_coords": bool(
                ((station_meta["n_lat"] > 1) | (station_meta["n_lon"] > 1)).any()
            ),
            "shared_longitudes": {str(k): v for k, v in shared_lon.items()},
            "shared_latitudes": {str(k): v for k, v in shared_lat.items()},
            "district_lgd_1to1": all(v == 1 for v in district_lgd_check.values()),
        },
        "rainfall_summary_stats": {k: float(v) for k, v in desc.items()}
        | {
            "variance": float(val.var()),
            "iqr": float(val.quantile(0.75) - val.quantile(0.25)),
            "skewness": float(val.skew()),
            "kurtosis": float(val.kurtosis()),
            "zero_count": int((val == 0).sum()),
            "negative_count": int((val < 0).sum()),
        },
        "sibling_datasets": sibling_info,
    }

    json_out = METRICS_DIR / "01_inspection_summary.json"
    with open(json_out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    txt_lines = [
        "=== PHASE 1: RAINFALL DATASET INSPECTION ===",
        f"File: {RAW_RAINFALL_PATH.name} ({summary['file_size_bytes']:,} bytes)",
        f"Shape: {summary['shape']['rows']:,} rows x {summary['shape']['columns']} columns",
        f"Actual Date Range: {summary['date_range']['actual_min']} to {summary['date_range']['actual_max']}",
        f"Years Present: {summary['date_range']['years_present']} (filename implies 2021-2025)",
        f"Stations: {summary['counts']['unique_stations']} | Districts: {summary['counts']['unique_districts']}",
        f"Unique Timestamps: {summary['counts']['unique_timestamps']:,}",
        f"Placeholder '-' Columns: {list(placeholder_counts.keys())}",
        f"Shared Longitudes: {summary['station_metadata_checks']['shared_longitudes']}",
        "",
        "First 5 records:",
        df.head(5).to_string(),
        "",
        "Last 5 records:",
        df.tail(5).to_string(),
        "",
        "Rainfall Statistics (Telemetry Hourly Rainfall (mm)):",
        pd.Series(summary["rainfall_summary_stats"]).to_string(),
    ]
    txt_out = METRICS_DIR / "01_inspection_summary.txt"
    txt_out.write_text("\n".join(txt_lines), encoding="utf-8")

    print("\n".join(txt_lines))
    print(f"\nSaved inspection outputs to {json_out} and {txt_out}")
    return summary


if __name__ == "__main__":
    inspect_rainfall_dataset()
