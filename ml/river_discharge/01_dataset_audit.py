"""Phase 1: Dataset Inspection & Comprehensive Quality Audit (River Discharge Manual Daily).

Inspects the raw CSV without modifying it, evaluates shape, column dtypes, unit
verification, '-' metadata placeholders, zero/positive/negative discharge counts,
duplicate/conflict checks, acquisition-time inconsistencies, station-wise date gaps,
yearly/monthly coverage, and extreme values. Outputs structured audit CSVs & JSON.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    DISCHARGE_UNIT,
    INTERIM_RD_DIR,
    RAW_DISCHARGE_PATH,
    REPORTS_RD_DIR,
    TIMESTAMP_COL_RAW,
    TIMESTAMP_FORMAT,
    VALUE_COL_RAW,
)


def main() -> None:
    if not RAW_DISCHARGE_PATH.exists():
        raise FileNotFoundError(f"Raw dataset missing: {RAW_DISCHARGE_PATH}")

    raw = pd.read_csv(RAW_DISCHARGE_PATH)
    df = raw.copy()
    df["timestamp"] = pd.to_datetime(df[TIMESTAMP_COL_RAW], format=TIMESTAMP_FORMAT, errors="coerce")
    df["obs_date"] = df["timestamp"].dt.normalize()
    df["obs_time"] = df["timestamp"].dt.strftime("%H:%M")
    df["year"] = df["timestamp"].dt.year
    df["month"] = df["timestamp"].dt.month

    val = VALUE_COL_RAW

    # 1. Column-level audit CSV (dtypes, nulls, '-' placeholder counts, unique counts)
    col_rows = []
    for col in raw.columns:
        s = raw[col]
        dash_cnt = int((s.astype(str).str.strip() == "-").sum()) if s.dtype == object or str(s.dtype) == "str" else 0
        col_rows.append({
            "column_name": col,
            "dtype": str(s.dtype),
            "non_null_count": int(s.notna().sum()),
            "null_count": int(s.isna().sum()),
            "placeholder_dash_count": dash_cnt,
            "placeholder_dash_pct": round(100.0 * dash_cnt / len(raw), 2),
            "unique_count": int(s.nunique(dropna=True)),
            "sample_values": ", ".join(map(str, s.dropna().unique()[:4])),
        })
    col_audit_df = pd.DataFrame(col_rows)
    col_audit_df.to_csv(REPORTS_RD_DIR / "river_discharge_column_audit.csv", index=False)

    # 2. Station-level audit CSV
    station_rows = []
    for st, g in df.groupby("Station"):
        g = g.sort_values("timestamp").reset_index(drop=True)
        day_diffs = g["obs_date"].diff().dt.days.dropna()
        pos = g[g[val] > 0][val]
        expected_days = int((g["obs_date"].max() - g["obs_date"].min()).days) + 1
        station_rows.append({
            "station": st,
            "district": g["District"].iloc[0],
            "tehsil": g["Tehsil"].iloc[0],
            "basin": g["Basin"].iloc[0],
            "river": g["River"].iloc[0],
            "tributary": g["Tributary"].iloc[0],
            "local_river": g["Local River"].iloc[0],
            "latitude": float(g["Latitude"].iloc[0]),
            "longitude": float(g["Longitude"].iloc[0]),
            "total_records": int(len(g)),
            "start_date": str(g["obs_date"].min().date()),
            "end_date": str(g["obs_date"].max().date()),
            "calendar_span_days": expected_days,
            "calendar_coverage_pct": round(100.0 * len(g) / expected_days, 2),
            "exact_1d_intervals": int((day_diffs == 1).sum()),
            "gap_gt_1d_count": int((day_diffs > 1).sum()),
            "median_interval_days": float(day_diffs.median()) if len(day_diffs) else np.nan,
            "max_gap_days": float(day_diffs.max()) if len(day_diffs) else np.nan,
            "zero_count": int((g[val] == 0).sum()),
            "zero_pct": round(100.0 * (g[val] == 0).mean(), 2),
            "positive_count": int((g[val] > 0).sum()),
            "positive_pct": round(100.0 * (g[val] > 0).mean(), 2),
            "negative_count": int((g[val] < 0).sum()),
            "min_m3_s": float(g[val].min()),
            "median_m3_s": float(g[val].median()),
            "mean_m3_s": float(g[val].mean()),
            "std_m3_s": float(g[val].std()),
            "max_m3_s": float(g[val].max()),
            "positive_mean_m3_s": float(pos.mean()) if len(pos) else 0.0,
            "positive_median_m3_s": float(pos.median()) if len(pos) else 0.0,
            "sampling_regime": "Daily-with-gaps" if (day_diffs == 1).sum() > 100 else "Monthly/Irregular-Sparse",
        })
    station_audit_df = pd.DataFrame(station_rows).sort_values("total_records", ascending=False)
    station_audit_df.to_csv(REPORTS_RD_DIR / "river_discharge_audit.csv", index=False)
    station_audit_df.to_csv(INTERIM_RD_DIR / "01_station_audit.csv", index=False)

    # 3. Yearly coverage pivot
    yearly_pivot = df.pivot_table(index="Station", columns="year", values=val, aggfunc="count", fill_value=0)
    yearly_pivot.to_csv(REPORTS_RD_DIR / "river_discharge_yearly_coverage.csv")

    # 4. Duplicate & conflict checks
    exact_dup_all = int(raw.duplicated().sum())
    exact_dup_no_slno = int(raw.duplicated(subset=[c for c in raw.columns if c != "SlNo"]).sum())
    dup_st_ts = int(df.duplicated(subset=["Station", "timestamp"]).sum())
    dup_st_date = int(df.duplicated(subset=["Station", "obs_date"]).sum())

    # Conflict check on Station+date
    st_date_nunique = df.groupby(["Station", "obs_date"])[val].nunique()
    conflicting_st_date = int((st_date_nunique > 1).sum())

    # 5. Summary JSON
    pos_all = df[df[val] > 0][val]
    summary = {
        "raw_file": str(RAW_DISCHARGE_PATH),
        "raw_file_bytes": int(RAW_DISCHARGE_PATH.stat().st_size),
        "rows": int(len(raw)),
        "columns": int(raw.shape[1]),
        "filename_claimed_range": "2001-2025",
        "actual_timestamp_min": str(df["timestamp"].min()),
        "actual_timestamp_max": str(df["timestamp"].max()),
        "measurement_column": VALUE_COL_RAW,
        "measurement_unit": DISCHARGE_UNIT,
        "invalid_timestamps": int(df["timestamp"].isna().sum()),
        "missing_values_total": int(raw.isna().sum().sum()),
        "exact_duplicate_rows": exact_dup_all,
        "exact_duplicates_excl_slno": exact_dup_no_slno,
        "duplicate_station_timestamp": dup_st_ts,
        "duplicate_station_date": dup_st_date,
        "conflicting_station_date": conflicting_st_date,
        "negative_values": int((df[val] < 0).sum()),
        "zero_values": int((df[val] == 0).sum()),
        "zero_pct": round(float((df[val] == 0).mean() * 100.0), 4),
        "positive_values": int((df[val] > 0).sum()),
        "positive_pct": round(float((df[val] > 0).mean() * 100.0), 4),
        "overall_stats": {
            "mean": float(df[val].mean()),
            "std": float(df[val].std()),
            "variance": float(df[val].var()),
            "min": float(df[val].min()),
            "q25": float(df[val].quantile(0.25)),
            "median": float(df[val].median()),
            "q75": float(df[val].quantile(0.75)),
            "iqr": float(df[val].quantile(0.75) - df[val].quantile(0.25)),
            "max": float(df[val].max()),
            "skewness": float(df[val].skew()),
        },
        "positive_only_stats": {
            "count": int(len(pos_all)),
            "mean": float(pos_all.mean()),
            "std": float(pos_all.std()),
            "min": float(pos_all.min()),
            "q25": float(pos_all.quantile(0.25)),
            "median": float(pos_all.median()),
            "q75": float(pos_all.quantile(0.75)),
            "max": float(pos_all.max()),
            "skewness": float(pos_all.skew()),
        },
        "acquisition_times": df["obs_time"].value_counts().to_dict(),
        "unique_stations": sorted(df["Station"].unique().tolist()),
        "unique_districts": sorted(df["District"].unique().tolist()),
        "unique_basins": sorted(df["Basin"].unique().tolist()),
    }
    with open(REPORTS_RD_DIR / "01_audit_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=== PHASE 1 AUDIT COMPLETE ===")
    print(json.dumps({
        "rows": summary["rows"],
        "actual_range": [summary["actual_timestamp_min"], summary["actual_timestamp_max"]],
        "zeros": f"{summary['zero_values']} ({summary['zero_pct']}%)",
        "positive": f"{summary['positive_values']} ({summary['positive_pct']}%)",
        "dup_excl_slno": exact_dup_no_slno,
        "dup_st_date": dup_st_date,
    }, indent=2))
    print("\nStation Summary:\n", station_audit_df[["station", "district", "basin", "total_records", "start_date", "end_date", "positive_count", "max_m3_s", "sampling_regime"]].to_string(index=False))


if __name__ == "__main__":
    main()
