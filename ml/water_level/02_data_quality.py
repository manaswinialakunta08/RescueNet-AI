"""Phase 2: Comprehensive Data Quality Assessment for Water-Level Datasets (_006 & _007).

Preserves 100% of raw records in flagged interim files while auditing:
- Exact duplicates (excluding SlNo) and repeated (Station, timestamp) pairs
- Conflicting water-level readings at the same (Station, timestamp)
- Missing NaN water levels and placeholder '-' metadata
- Irregular timestamp intervals (off-hour, sub-hourly, gaps > 1h)
- Negative, zero, sub-1m (potential datum mismatch), >1,000 m, and extreme spikes
- Rapid 1h jumps (|ΔWL| > 10 m/hr) and flatline runs (>= 24 identical consecutive values)
- Trailing whitespace and naming inconsistencies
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
    INTERIM_WL_DIR,
    METRICS_WL_DIR,
    STANDARD_WL_COLUMN_MAP,
    TIMESTAMP_FORMAT,
)


def audit_dataset(tag: str, path: Path) -> dict:
    """Run vectorized quality audit on a single raw water-level CSV."""
    raw_df = pd.read_csv(path, low_memory=False)
    df = raw_df.rename(columns=STANDARD_WL_COLUMN_MAP).copy()
    df["timestamp"] = pd.to_datetime(df["timestamp_raw"], format=TIMESTAMP_FORMAT, errors="coerce")

    # Check string whitespace / naming issues without altering original raw column
    whitespace_issues = {}
    for col in ["station", "district", "tehsil", "river", "basin", "tributary", "local_river"]:
        vals = df[col].dropna().astype(str).unique().tolist()
        bad = [v for v in vals if v != v.strip()]
        if bad:
            whitespace_issues[col] = bad

    # 1. Exact duplicate rows ignoring sl_no
    non_id_cols = [c for c in df.columns if c not in ("sl_no", "timestamp")]
    df["flag_exact_duplicate_excl_slno"] = df.duplicated(subset=non_id_cols, keep=False)
    df["flag_exact_duplicate_drop_candidate"] = df.duplicated(subset=non_id_cols, keep="first")

    # 2. Repeated (station, timestamp) and conflicting water_level_m
    df["flag_repeated_station_ts"] = df.duplicated(subset=["station", "timestamp"], keep=False)
    # transform('nunique', dropna=False) treats NaN + number as conflict if present
    ts_nunique_nonnull = df.groupby(["station", "timestamp"])["water_level_m"].transform("nunique")
    ts_na_count = df["water_level_m"].isna().groupby([df["station"], df["timestamp"]]).transform("sum")
    ts_nonnull_count = df["water_level_m"].notna().groupby([df["station"], df["timestamp"]]).transform("sum")
    df["flag_conflicting_station_ts"] = (ts_nunique_nonnull > 1) | ((ts_na_count > 0) & (ts_nonnull_count > 0))

    # 3. Value flags
    wl = df["water_level_m"]
    df["flag_missing_wl"] = wl.isna()
    df["flag_negative_wl"] = wl < 0
    df["flag_zero_wl"] = wl == 0
    df["flag_sub_1m_wl"] = wl < 1.0
    df["flag_lt_5m_wl"] = wl < 5.0
    df["flag_gt_1000m_wl"] = wl > 1000.0
    df["flag_gt_10000m_wl"] = wl > 10000.0
    df["flag_sentinel_approx_999_to_1025"] = (wl >= 950.0) & (wl <= 1050.0)

    # 4. Timestamp & chronological step checks
    df["flag_off_hour_timestamp"] = (df["timestamp"].dt.minute != 0) | (df["timestamp"].dt.second != 0)
    df = df.sort_values(["station", "timestamp", "sl_no"]).reset_index(drop=True)

    prev_ts = df.groupby("station")["timestamp"].shift(1)
    prev_wl = df.groupby("station")["water_level_m"].shift(1)
    df["prev_obs_gap_hours"] = (df["timestamp"] - prev_ts).dt.total_seconds() / 3600.0
    df["wl_diff_from_prev"] = df["water_level_m"] - prev_wl
    df["flag_sub_hourly_gap"] = (df["prev_obs_gap_hours"] > 0) & (df["prev_obs_gap_hours"] < 1.0)
    df["flag_missing_prior_hour"] = df["prev_obs_gap_hours"] > 1.0
    df["flag_jump_gt_10m_1h"] = (df["prev_obs_gap_hours"] == 1.0) & (df["wl_diff_from_prev"].abs() > 10.0)
    df["flag_jump_gt_50m_1h"] = (df["prev_obs_gap_hours"] == 1.0) & (df["wl_diff_from_prev"].abs() > 50.0)

    # 5. Flatline detection (run length >= 24 identical consecutive non-NaN readings on unique timestamps)
    dedup_ts = df.loc[~df["flag_exact_duplicate_drop_candidate"] & ~df["flag_conflicting_station_ts"]].copy()
    dedup_ts = dedup_ts.sort_values(["station", "timestamp"]).reset_index(drop=True)
    changed = (
        (dedup_ts["station"] != dedup_ts["station"].shift(1))
        | (dedup_ts["water_level_m"] != dedup_ts["water_level_m"].shift(1))
        | dedup_ts["water_level_m"].isna()
    )
    run_id = changed.cumsum()
    run_lengths = dedup_ts.groupby(run_id)["water_level_m"].transform("count")
    flatline_24h_rows = int((run_lengths >= 24).sum())
    flatline_168h_rows = int((run_lengths >= 168).sum())

    # Save quality-flagged dataset
    out_qc = INTERIM_WL_DIR / f"rwl_{tag}_quality_checked.csv"
    df.to_csv(out_qc, index=False)

    # Extract detailed diagnostic samples
    conflicts = df.loc[df["flag_conflicting_station_ts"]].copy()
    conflict_summary = (
        conflicts.groupby(["station", "timestamp"])["water_level_m"]
        .agg(
            count="size",
            n_unique="nunique",
            min_val="min",
            max_val="max",
            values=lambda s: [None if pd.isna(x) else float(x) for x in s.tolist()],
        )
        .reset_index()
    )
    conflict_summary["diff"] = conflict_summary["max_val"] - conflict_summary["min_val"]

    extreme_gt10000 = df.loc[df["flag_gt_10000m_wl"], ["sl_no", "station", "district", "timestamp", "mean_sea_level", "water_level_m"]].copy()
    extreme_gt10000["timestamp"] = extreme_gt10000["timestamp"].astype(str)

    # Interval distribution on unique (station, timestamp)
    st_ts_unique = df[["station", "timestamp"]].drop_duplicates().sort_values(["station", "timestamp"])
    st_ts_unique["gap_hr"] = st_ts_unique.groupby("station")["timestamp"].diff().dt.total_seconds() / 3600.0
    gaps = st_ts_unique["gap_hr"].dropna()

    summary = {
        "dataset_tag": tag,
        "total_raw_records": int(len(df)),
        "exact_duplicate_extra_rows": int(df["flag_exact_duplicate_drop_candidate"].sum()),
        "exact_duplicate_rows_involved": int(df["flag_exact_duplicate_excl_slno"].sum()),
        "repeated_station_ts_rows": int(df["flag_repeated_station_ts"].sum()),
        "repeated_station_ts_pairs": int(df.loc[df["flag_repeated_station_ts"]].groupby(["station", "timestamp"]).ngroups),
        "conflicting_station_ts_rows": int(df["flag_conflicting_station_ts"].sum()),
        "conflicting_station_ts_pairs": int(len(conflict_summary)),
        "missing_wl_count": int(df["flag_missing_wl"].sum()),
        "negative_wl_count": int(df["flag_negative_wl"].sum()),
        "zero_wl_count": int(df["flag_zero_wl"].sum()),
        "sub_1m_wl_count": int(df["flag_sub_1m_wl"].sum()),
        "lt_5m_wl_count": int(df["flag_lt_5m_wl"].sum()),
        "sentinel_950_to_1050_count": int(df["flag_sentinel_approx_999_to_1025"].sum()),
        "gt_1000m_wl_count": int(df["flag_gt_1000m_wl"].sum()),
        "gt_10000m_wl_count": int(df["flag_gt_10000m_wl"].sum()),
        "off_hour_timestamp_count": int(df["flag_off_hour_timestamp"].sum()),
        "jump_gt_10m_in_1h_count": int(df["flag_jump_gt_10m_1h"].sum()),
        "jump_gt_50m_in_1h_count": int(df["flag_jump_gt_50m_1h"].sum()),
        "flatline_24h_rows_in_nonconflict": flatline_24h_rows,
        "flatline_168h_rows_in_nonconflict": flatline_168h_rows,
        "whitespace_issues": whitespace_issues,
        "unique_station_ts_intervals": {
            "total": int(len(gaps)),
            "exact_1h": int((gaps == 1.0).sum()),
            "pct_exact_1h": float((gaps == 1.0).mean() * 100.0),
            "sub_hourly": int((gaps < 1.0).sum()),
            "gt_1h_gap": int((gaps > 1.0).sum()),
            "gt_24h_gap": int((gaps > 24.0).sum()),
            "max_gap_hours": float(gaps.max()),
        },
        "conflict_examples_top10": [
            {
                "station": str(r["station"]),
                "timestamp": str(r["timestamp"]),
                "count": int(r["count"]),
                "values": r["values"],
                "diff": None if pd.isna(r["diff"]) else float(r["diff"]),
            }
            for _, r in conflict_summary.sort_values("diff", ascending=False).head(10).iterrows()
        ],
        "extreme_gt10000m_records": extreme_gt10000.head(30).to_dict(orient="records"),
    }

    with open(METRICS_WL_DIR / f"02_quality_{tag}.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"\n================ DATA QUALITY AUDIT: {tag} ================")
    print(f"Total raw rows preserved:        {summary['total_raw_records']:,}")
    print(f"Exact duplicates (excl SlNo):    {summary['exact_duplicate_extra_rows']:,}")
    print(f"Conflicting (station, ts) pairs: {summary['conflicting_station_ts_pairs']:,} ({summary['conflicting_station_ts_rows']:,} rows)")
    print(f"Missing NaN water levels:        {summary['missing_wl_count']:,}")
    print(f"Negatives: {summary['negative_wl_count']} | Zeros: {summary['zero_wl_count']}")
    print(f"Sub-1m (<1m): {summary['sub_1m_wl_count']:,} | <5m: {summary['lt_5m_wl_count']:,}")
    print(f"950-1050 m band: {summary['sentinel_950_to_1050_count']:,} | >1,000m: {summary['gt_1000m_wl_count']:,} | >10,000m: {summary['gt_10000m_wl_count']:,}")
    print(f"1h jumps >10m: {summary['jump_gt_10m_in_1h_count']:,} | >50m: {summary['jump_gt_50m_in_1h_count']:,}")
    print(f"Flatline >=24h rows: {flatline_24h_rows:,} | >=168h (1wk): {flatline_168h_rows:,}")
    print(f"Off-hour timestamps: {summary['off_hour_timestamp_count']:,}")
    print(f"Whitespace issues: {whitespace_issues}")
    print(f"Saved flagged file: {out_qc}")
    return summary


def main() -> None:
    for tag, path in DATASETS.items():
        audit_dataset(tag, path)


if __name__ == "__main__":
    main()
