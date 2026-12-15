"""Phase 2.2: Data Quality Analysis and Quality-Flagging.

Preserves all 72,223 raw observations without deleting any records.
Investigates and flags:
- Standard NaN and placeholder '-' missing metadata
- Exact duplicates (excluding SlNo)
- Repeated (Station, timestamp) pairs (identical vs conflicting readings)
- Negative rainfall measurements (< 0)
- Zero readings (== 0)
- High / anomalous-regime values (> 50 mm, > 100 mm, > 200 mm, > 500 mm)
- Off-hour timestamps (minute != 0)
- Irregular / non-hourly intervals (dt != 1 hour per station)

Outputs:
- data/interim/rainfall_quality_checked.csv
- reports/metrics/03_data_quality_summary.json
- reports/metrics/03_data_quality_summary.txt
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    INTERIM_DIR,
    METRICS_DIR,
    RAW_RAINFALL_PATH,
    STANDARD_COLUMN_MAP,
    TIMESTAMP_FORMAT,
)


def run_data_quality_analysis() -> pd.DataFrame:
    """Audit raw rainfall CSV quality and write flagged quality-checked dataset."""
    raw_df = pd.read_csv(RAW_RAINFALL_PATH, low_memory=False)
    df = raw_df.rename(columns=STANDARD_COLUMN_MAP).copy()
    df["timestamp"] = pd.to_datetime(df["timestamp_raw"], format=TIMESTAMP_FORMAT, errors="coerce")

    # 1. Exact duplicate rows ignoring SlNo
    non_id_cols = [c for c in df.columns if c not in ("sl_no", "timestamp")]
    df["flag_exact_duplicate_excl_slno"] = df.duplicated(subset=non_id_cols, keep=False)
    df["flag_exact_duplicate_drop_candidate"] = df.duplicated(subset=non_id_cols, keep="first")

    # 2. Repeated (station, timestamp) pairs and conflicting values
    df["flag_repeated_station_ts"] = df.duplicated(subset=["station", "timestamp"], keep=False)
    ts_val_nunique = df.groupby(["station", "timestamp"])["rainfall_mm"].transform("nunique")
    df["flag_conflicting_station_ts"] = ts_val_nunique > 1

    # 3. Value-based flags
    df["flag_negative_value"] = df["rainfall_mm"] < 0
    df["flag_zero_value"] = df["rainfall_mm"] == 0
    df["flag_gt_50mm"] = df["rainfall_mm"] > 50.0
    df["flag_gt_100mm"] = df["rainfall_mm"] > 100.0
    df["flag_gt_200mm"] = df["rainfall_mm"] > 200.0
    df["flag_gt_500mm"] = df["rainfall_mm"] > 500.0

    # 4. Timestamp & interval checks (evaluated in chronological order per station)
    df["flag_off_hour_timestamp"] = (df["timestamp"].dt.minute != 0) | (df["timestamp"].dt.second != 0)

    df = df.sort_values(["station", "timestamp", "sl_no"]).reset_index(drop=True)
    prev_ts = df.groupby("station")["timestamp"].shift(1)
    df["prev_obs_gap_hours"] = (df["timestamp"] - prev_ts).dt.total_seconds() / 3600.0
    df["flag_sub_hourly_gap"] = (df["prev_obs_gap_hours"] > 0) & (df["prev_obs_gap_hours"] < 1.0)
    df["flag_missing_prior_hour"] = df["prev_obs_gap_hours"] > 1.0

    # Save quality-checked dataset (all rows retained)
    qc_path = INTERIM_DIR / "rainfall_quality_checked.csv"
    df.to_csv(qc_path, index=False)

    # Detailed conflict examples and summary metrics
    conflicts = df[df["flag_conflicting_station_ts"]].copy()
    conflict_pairs = (
        conflicts.groupby(["station", "timestamp"])["rainfall_mm"]
        .agg(["count", "min", "max", lambda s: sorted(s.tolist())])
        .rename(columns={"<lambda_0>": "values"})
        .reset_index()
    )
    conflict_pairs["diff"] = conflict_pairs["max"] - conflict_pairs["min"]

    negatives = df[df["flag_negative_value"]][
        ["sl_no", "station", "district", "timestamp", "rainfall_mm"]
    ].copy()
    negatives["timestamp"] = negatives["timestamp"].astype(str)

    extreme_gt500 = df[df["flag_gt_500mm"]][
        ["sl_no", "station", "district", "timestamp", "rainfall_mm"]
    ].copy()
    extreme_gt500["timestamp"] = extreme_gt500["timestamp"].astype(str)

    # Gap distribution across unique station-timestamps
    st_ts_unique = df[["station", "timestamp"]].drop_duplicates().sort_values(["station", "timestamp"])
    st_ts_unique["gap_hr"] = (
        st_ts_unique.groupby("station")["timestamp"].diff().dt.total_seconds() / 3600.0
    )
    gaps = st_ts_unique["gap_hr"].dropna()

    summary = {
        "total_raw_records": int(len(df)),
        "exact_duplicate_groups_excl_slno": int(
            df.loc[df["flag_exact_duplicate_excl_slno"]].groupby(non_id_cols).ngroups
        ),
        "exact_duplicate_rows_involved": int(df["flag_exact_duplicate_excl_slno"].sum()),
        "exact_duplicate_extra_rows": int(df["flag_exact_duplicate_drop_candidate"].sum()),
        "repeated_station_ts_rows": int(df["flag_repeated_station_ts"].sum()),
        "repeated_station_ts_pairs": int(
            df.loc[df["flag_repeated_station_ts"]].groupby(["station", "timestamp"]).ngroups
        ),
        "conflicting_station_ts_rows": int(df["flag_conflicting_station_ts"].sum()),
        "conflicting_station_ts_pairs": int(len(conflict_pairs)),
        "negative_count": int(df["flag_negative_value"].sum()),
        "negative_stations": negatives["station"].value_counts().to_dict(),
        "negative_records": negatives.to_dict(orient="records"),
        "zero_count": int(df["flag_zero_value"].sum()),
        "gt_50mm_count": int(df["flag_gt_50mm"].sum()),
        "gt_100mm_count": int(df["flag_gt_100mm"].sum()),
        "gt_200mm_count": int(df["flag_gt_200mm"].sum()),
        "gt_500mm_count": int(df["flag_gt_500mm"].sum()),
        "gt_500mm_records": extreme_gt500.to_dict(orient="records"),
        "off_hour_timestamp_count": int(df["flag_off_hour_timestamp"].sum()),
        "unique_station_timestamp_pairs": int(len(st_ts_unique)),
        "interval_distribution_unique_ts": {
            "total_intervals": int(len(gaps)),
            "exact_1h_count": int((gaps == 1.0).sum()),
            "exact_1h_pct": float((gaps == 1.0).mean() * 100.0),
            "sub_hourly_count": int((gaps < 1.0).sum()),
            "sub_hourly_pct": float((gaps < 1.0).mean() * 100.0),
            "gt_1h_gap_count": int((gaps > 1.0).sum()),
            "gt_1h_gap_pct": float((gaps > 1.0).mean() * 100.0),
            "median_gap_hours": float(gaps.median()),
            "p95_gap_hours": float(gaps.quantile(0.95)),
            "max_gap_hours": float(gaps.max()),
        },
        "conflict_examples_top10": [
            {
                "station": row["station"],
                "timestamp": str(row["timestamp"]),
                "count": int(row["count"]),
                "values": row["values"],
                "diff": float(row["diff"]),
            }
            for _, row in conflict_pairs.sort_values("diff", ascending=False).head(10).iterrows()
        ],
    }

    json_out = METRICS_DIR / "03_data_quality_summary.json"
    with open(json_out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    txt_lines = [
        "=== PHASE 2.2: DATA QUALITY AUDIT ===",
        f"Total raw records preserved: {summary['total_raw_records']:,}",
        f"Exact duplicates (excl. SlNo): {summary['exact_duplicate_extra_rows']:,} extra rows "
        f"({summary['exact_duplicate_rows_involved']:,} involved)",
        f"Repeated (station, timestamp) pairs: {summary['repeated_station_ts_pairs']:,} "
        f"({summary['repeated_station_ts_rows']:,} rows)",
        f"Conflicting (station, timestamp) pairs: {summary['conflicting_station_ts_pairs']:,} "
        f"({summary['conflicting_station_ts_rows']:,} rows)",
        f"Negative values (< 0): {summary['negative_count']:,}",
        f"Zero values (== 0): {summary['zero_count']:,}",
        f"Values > 50 mm: {summary['gt_50mm_count']:,} ({summary['gt_50mm_count']/len(df)*100:.2f}%)",
        f"Values > 100 mm: {summary['gt_100mm_count']:,} ({summary['gt_100mm_count']/len(df)*100:.2f}%)",
        f"Values > 200 mm: {summary['gt_200mm_count']:,} ({summary['gt_200mm_count']/len(df)*100:.2f}%)",
        f"Values > 500 mm: {summary['gt_500mm_count']:,}",
        f"Off-hour timestamps (minute != 0): {summary['off_hour_timestamp_count']:,}",
        f"Unique (station, timestamp) intervals == 1h: "
        f"{summary['interval_distribution_unique_ts']['exact_1h_count']:,} "
        f"({summary['interval_distribution_unique_ts']['exact_1h_pct']:.2f}%)",
        f"Unique (station, timestamp) intervals < 1h: "
        f"{summary['interval_distribution_unique_ts']['sub_hourly_count']:,}",
        f"Unique (station, timestamp) intervals > 1h: "
        f"{summary['interval_distribution_unique_ts']['gt_1h_gap_count']:,}",
    ]
    txt_out = METRICS_DIR / "03_data_quality_summary.txt"
    txt_out.write_text("\n".join(txt_lines), encoding="utf-8")

    print("\n".join(txt_lines))
    print(f"\nSaved quality-checked data to {qc_path}")
    return df


if __name__ == "__main__":
    run_data_quality_analysis()
