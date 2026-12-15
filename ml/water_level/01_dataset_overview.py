"""Phase 1: Dataset Understanding for Telangana River Water-Level Datasets (_006 & _007).

Performs read-only inspection of both raw CSV files separately and writes
structured overview summaries to reports/metrics/water_level/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    DATASETS,
    METRICS_WL_DIR,
    TIMESTAMP_COL_RAW,
    TIMESTAMP_FORMAT,
    VALUE_COL_RAW,
)


def inspect_single_dataset(tag: str, path: Path) -> dict:
    """Inspect one raw river water-level CSV file without modifying it."""
    df = pd.read_csv(path, low_memory=False)
    ts = pd.to_datetime(df[TIMESTAMP_COL_RAW], format=TIMESTAMP_FORMAT, errors="coerce")

    # Placeholder missing check ('-', empty string, 'NA', etc.)
    placeholder_counts = {}
    for col in df.columns:
        if pd.api.types.is_string_dtype(df[col]) or df[col].dtype == object:
            s = df[col].astype(str).str.strip()
            n_dash = int((s == "-").sum())
            n_empty = int((s == "").sum())
            if n_dash > 0 or n_empty > 0:
                placeholder_counts[col] = {"dash": n_dash, "empty": n_empty}

    # Exact duplicate rows excluding SlNo
    non_slno_cols = [c for c in df.columns if c != "SlNo"]
    n_exact_dup_extra = int(df.duplicated(subset=non_slno_cols, keep="first").sum())
    n_repeated_st_ts_extra = int(
        df.duplicated(subset=["Station", TIMESTAMP_COL_RAW], keep="first").sum()
    )

    # Sampling frequency across unique (Station, timestamp)
    st_ts = (
        pd.DataFrame({"Station": df["Station"], "ts": ts})
        .dropna(subset=["ts"])
        .drop_duplicates()
        .sort_values(["Station", "ts"])
    )
    dt_hr = st_ts.groupby("Station")["ts"].diff().dt.total_seconds() / 3600.0
    dt_hr = dt_hr.dropna()
    top_intervals = {str(k): int(v) for k, v in dt_hr.value_counts().head(8).items()}

    # Numeric summaries
    num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    numeric_summary = {}
    for col in num_cols:
        s = df[col].dropna()
        if len(s) == 0:
            numeric_summary[col] = {"count": 0}
            continue
        desc = s.describe(percentiles=[0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]).to_dict()
        numeric_summary[col] = {k: float(v) for k, v in desc.items()} | {
            "nunique": int(s.nunique()),
            "zero_count": int((s == 0).sum()),
            "negative_count": int((s < 0).sum()),
        }

    # Categorical unique summaries
    cat_cols = [c for c in df.columns if c not in num_cols and c != TIMESTAMP_COL_RAW]
    categorical_summary = {}
    for col in cat_cols:
        vc = df[col].value_counts(dropna=False)
        categorical_summary[col] = {
            "nunique": int(df[col].nunique(dropna=False)),
            "top_values": {str(k): int(v) for k, v in vc.head(15).items()},
        }

    # Station metadata table (includes gauge datum & relation to water level)
    station_df = (
        df.assign(_ts=ts)
        .groupby("Station", as_index=False)
        .agg(
            n_rows=("SlNo", "count"),
            unique_timestamps=("_ts", "nunique"),
            district=("District", lambda s: sorted(s.dropna().unique().tolist())),
            river=("River", lambda s: sorted(s.dropna().unique().tolist())),
            basin=("Basin", lambda s: sorted(s.dropna().unique().tolist())),
            latitude=("Latitude", "first"),
            longitude=("Longitude", "first"),
            n_lat=("Latitude", "nunique"),
            n_lon=("Longitude", "nunique"),
            is_discharge_avail=("Is_DischargeDataAvailable", lambda s: sorted(s.dropna().unique().tolist())),
            rl_zero_gauge=("RL_of_zeroGauge", lambda s: sorted(s.dropna().unique().tolist())),
            mean_sea_level=("MeanSeaLevel", lambda s: sorted(s.dropna().unique().tolist())),
            wl_min=(VALUE_COL_RAW, "min"),
            wl_median=(VALUE_COL_RAW, "median"),
            wl_mean=(VALUE_COL_RAW, "mean"),
            wl_max=(VALUE_COL_RAW, "max"),
            first_ts=("_ts", "min"),
            last_ts=("_ts", "max"),
        )
        .sort_values("n_rows", ascending=False)
    )
    station_df.to_csv(METRICS_WL_DIR / f"01_stations_{tag}.csv", index=False)

    summary = {
        "dataset_tag": tag,
        "file_path": str(path),
        "file_size_bytes": path.stat().st_size,
        "shape": {"rows": int(df.shape[0]), "columns": int(df.shape[1])},
        "columns": list(df.columns),
        "dtypes": {c: str(dt) for c, dt in df.dtypes.items()},
        "nan_missing_counts": {c: int(v) for c, v in df.isna().sum().items()},
        "placeholder_missing_counts": placeholder_counts,
        "unparsed_timestamps": int(ts.isna().sum()),
        "date_range": {
            "filename_implied": "2021-2025",
            "actual_min": str(ts.min()),
            "actual_max": str(ts.max()),
            "years_present": [int(y) for y in sorted(ts.dropna().dt.year.unique().tolist())],
        },
        "counts": {
            "unique_slno": int(df["SlNo"].nunique()),
            "unique_stations": int(df["Station"].nunique()),
            "unique_districts": int(df["District"].nunique()),
            "unique_timestamps": int(ts.nunique()),
            "exact_duplicate_extra_rows_excl_slno": n_exact_dup_extra,
            "repeated_station_ts_extra_rows": n_repeated_st_ts_extra,
        },
        "sampling_frequency_hours": {
            "total_intervals": int(len(dt_hr)),
            "median_interval_hr": float(dt_hr.median()) if len(dt_hr) else None,
            "min_interval_hr": float(dt_hr.min()) if len(dt_hr) else None,
            "max_interval_hr": float(dt_hr.max()) if len(dt_hr) else None,
            "pct_exact_1h": float((dt_hr == 1.0).mean() * 100.0) if len(dt_hr) else None,
            "top_intervals_hours": top_intervals,
        },
        "numeric_summary": numeric_summary,
        "categorical_summary": categorical_summary,
        "head_3": df.head(3).to_dict(orient="records"),
        "tail_3": df.tail(3).to_dict(orient="records"),
    }

    with open(METRICS_WL_DIR / f"01_overview_{tag}.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)

    print(f"\n================ DATASET {tag} OVERVIEW ================")
    print(f"File: {path.name} ({summary['file_size_bytes']:,} bytes)")
    print(f"Shape: {summary['shape']['rows']:,} rows x {summary['shape']['columns']} columns")
    print(f"Date range: {summary['date_range']['actual_min']} -> {summary['date_range']['actual_max']} "
          f"(years: {summary['date_range']['years_present']})")
    print(f"Stations: {summary['counts']['unique_stations']} | Districts: {summary['counts']['unique_districts']} | "
          f"Unique timestamps: {summary['counts']['unique_timestamps']:,}")
    print(f"Exact duplicates (excl SlNo): {n_exact_dup_extra:,} | Repeated (Station, ts): {n_repeated_st_ts_extra:,}")
    print(f"Sampling: median={summary['sampling_frequency_hours']['median_interval_hr']}h, "
          f"exact_1h={summary['sampling_frequency_hours']['pct_exact_1h']:.2f}%, "
          f"top={list(top_intervals.items())[:4]}")
    print(f"NaN missing cols: { {k: v for k, v in summary['nan_missing_counts'].items() if v > 0} }")
    print(f"Placeholder '-' cols: {list(placeholder_counts.keys())}")
    wl_stats = numeric_summary[VALUE_COL_RAW]
    print(f"Water Level (m): min={wl_stats['min']:.3f}, q25={wl_stats['25%']:.3f}, "
          f"median={wl_stats['50%']:.3f}, mean={wl_stats['mean']:.3f}, "
          f"q75={wl_stats['75%']:.3f}, max={wl_stats['max']:.3f}, "
          f"zeros={wl_stats['zero_count']}, negatives={wl_stats['negative_count']}")
    return summary


def main() -> None:
    for tag, path in DATASETS.items():
        inspect_single_dataset(tag, path)


if __name__ == "__main__":
    main()
