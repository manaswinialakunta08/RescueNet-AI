"""Phase 3: Reproducible Preprocessing Pipeline.

Produces distinct, traceable dataset stages while keeping the original raw CSV
untouched:
1. Raw dataset (read-only): data/raw/rainfall/rainfall_tel_hr_telangana_sw_ts_2021_2025.csv
2. Quality-checked dataset: data/interim/rainfall_quality_checked.csv (from Phase 2.2)
3. Provisional cleaned dataset: data/interim/rainfall_provisional_cleaned.csv
   - Standardized column names and parsed timestamps
   - Converts '-' placeholders to NaN and drops the 9 columns that are 100% missing
   - Drops exact duplicate rows (excluding SlNo)
   - Retains conflicting, negative, off-hour, and extreme values with explicit flags
4. Final modelling base dataset: data/processed/rainfall_modeling_base.csv
   - Excludes conflicting (station, timestamp) pairs (ambiguous ground truth)
   - Excludes physically invalid negative rainfall records (< 0 mm)
   - Retains extreme positive records (with regime/outlier flags preserved)
   - Never imputes missing hourly timestamps with 0.0

Also produces a quantitative preprocessing report and station availability table.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import INTERIM_DIR, METRICS_DIR, PROCESSED_DIR

PLACEHOLDER_EMPTY_COLS = [
    "tehsil",
    "block",
    "village",
    "river",
    "basin",
    "tributary",
    "subtributary",
    "sub_subtributary",
    "local_river",
]


def run_preprocessing() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Execute reproducible preprocessing from quality-checked data."""
    qc_path = INTERIM_DIR / "rainfall_quality_checked.csv"
    if not qc_path.exists():
        raise FileNotFoundError(
            f"Quality-checked file not found at {qc_path}. Run 03_data_quality.py first."
        )

    df_qc = pd.read_csv(qc_path, low_memory=False)
    df_qc["timestamp"] = pd.to_datetime(df_qc["timestamp"])
    n_raw = len(df_qc)

    # Step 1: Replace '-' placeholder strings with NaN and verify 100% empty columns
    for col in PLACEHOLDER_EMPTY_COLS:
        df_qc[col] = df_qc[col].replace("-", np.nan)
    dropped_empty_cols = [c for c in PLACEHOLDER_EMPTY_COLS if df_qc[c].isna().all()]

    # Step 2: Deduplicate exact duplicates (excluding sl_no) -> Provisional Cleaned
    prov_df = df_qc.loc[~df_qc["flag_exact_duplicate_drop_candidate"]].copy()
    prov_df = prov_df.drop(columns=dropped_empty_cols)
    prov_df = prov_df.sort_values(["station", "timestamp", "sl_no"]).reset_index(drop=True)
    n_after_exact_dedup = len(prov_df)
    n_exact_dup_removed = n_raw - n_after_exact_dedup

    prov_path = INTERIM_DIR / "rainfall_provisional_cleaned.csv"
    prov_df.to_csv(prov_path, index=False)

    # Step 3: Build Final Modeling Base (exclude conflicting station-timestamps and negatives)
    mask_conflict = prov_df["flag_conflicting_station_ts"]
    mask_negative = prov_df["flag_negative_value"]
    mask_overlap_conflict_neg = mask_conflict & mask_negative

    n_conflict_rows_excluded = int(mask_conflict.sum())
    n_negative_rows_total = int(mask_negative.sum())
    n_overlap_rows = int(mask_overlap_conflict_neg.sum())

    model_base = prov_df.loc[(~mask_conflict) & (~mask_negative)].copy()
    model_base = model_base.sort_values(["timestamp", "station"]).reset_index(drop=True)
    n_final_base = len(model_base)

    # Verify uniqueness of (station, timestamp) in final modeling base
    assert not model_base.duplicated(subset=["station", "timestamp"]).any(), (
        "Duplicate (station, timestamp) remains in final modeling base!"
    )

    model_base_path = PROCESSED_DIR / "rainfall_modeling_base.csv"
    model_base.to_csv(model_base_path, index=False)

    # Step 4: Station-level data availability check on final modeling base
    avail_rows = []
    for st, sub in model_base.groupby("station"):
        sub_sorted = sub.sort_values("timestamp")
        diffs_h = sub_sorted["timestamp"].diff().dt.total_seconds() / 3600.0
        span_h = (
            (sub_sorted["timestamp"].max() - sub_sorted["timestamp"].min()).total_seconds() / 3600.0
        ) + 1.0
        avail_rows.append(
            {
                "station": st,
                "district": sub_sorted["district"].iloc[0],
                "n_valid_records": int(len(sub_sorted)),
                "first_ts": str(sub_sorted["timestamp"].min()),
                "last_ts": str(sub_sorted["timestamp"].max()),
                "span_hours": round(float(span_h), 1),
                "temporal_coverage_pct": round(float(len(sub_sorted) / span_h * 100.0), 2),
                "exact_1h_pairs": int((diffs_h == 1.0).sum()),
                "pct_gt50mm": round(float((sub_sorted["rainfall_mm"] > 50.0).mean() * 100.0), 2),
            }
        )
    avail_df = pd.DataFrame(avail_rows).sort_values("n_valid_records", ascending=False)
    avail_df.to_csv(METRICS_DIR / "04_station_availability.csv", index=False)

    # Step 5: Preprocessing accounting report
    report = {
        "datasets": {
            "raw_read_only": "data/raw/rainfall/rainfall_tel_hr_telangana_sw_ts_2021_2025.csv",
            "quality_checked": str(qc_path),
            "provisional_cleaned": str(prov_path),
            "final_modeling_base": str(model_base_path),
        },
        "row_accounting": {
            "raw_records": int(n_raw),
            "exact_duplicates_removed": int(n_exact_dup_removed),
            "provisional_cleaned_records": int(n_after_exact_dedup),
            "conflicting_station_ts_rows_excluded": n_conflict_rows_excluded,
            "negative_value_rows_total_in_provisional": n_negative_rows_total,
            "overlap_conflict_and_negative": n_overlap_rows,
            "net_excluded_from_provisional_to_modeling": int(n_after_exact_dedup - n_final_base),
            "final_modeling_base_records": int(n_final_base),
            "retention_pct_of_raw": round(float(n_final_base / n_raw * 100.0), 2),
        },
        "retained_flagged_counts_in_modeling_base": {
            "off_hour_timestamps": int(model_base["flag_off_hour_timestamp"].sum()),
            "gt_50mm_extreme_or_regime_b": int(model_base["flag_gt_50mm"].sum()),
            "gt_100mm": int(model_base["flag_gt_100mm"].sum()),
            "gt_200mm": int(model_base["flag_gt_200mm"].sum()),
            "gt_500mm": int(model_base["flag_gt_500mm"].sum()),
        },
        "columns_dropped_100pct_placeholder": dropped_empty_cols,
        "missing_timestamp_policy": (
            "Missing hourly intervals are NOT imputed with 0.0 because raw dataset contains "
            "0 zero readings (zero_count=0) and no source metadata confirms unrecorded hours equal 0 mm."
        ),
        "extreme_value_policy": (
            "Extreme positive values (>50, >200, >500 mm) are preserved in final_modeling_base "
            "with explicit flags so modeling and error analysis quantify distribution-shift impact honestly."
        ),
    }

    report_json = METRICS_DIR / "04_preprocessing_report.json"
    with open(report_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    txt_lines = [
        "=== PHASE 3: PREPROCESSING REPORT ===",
        f"Raw records (untouched):              {n_raw:,}",
        f"Exact duplicates removed:             -{n_exact_dup_removed:,}",
        f"Provisional cleaned records:          {n_after_exact_dedup:,}",
        f"Conflicting (station, ts) excluded:   -{n_conflict_rows_excluded:,}",
        f"Negative values (<0 mm) excluded:     -{n_negative_rows_total:,} (overlap with conflicts: {n_overlap_rows})",
        f"Final modeling base records:          {n_final_base:,} ({report['row_accounting']['retention_pct_of_raw']}% of raw)",
        f"Dropped 100%-placeholder columns:     {dropped_empty_cols}",
        f"Retained extreme (>50mm) in base:     {report['retained_flagged_counts_in_modeling_base']['gt_50mm_extreme_or_regime_b']:,}",
        f"Retained off-hour rows in base:       {report['retained_flagged_counts_in_modeling_base']['off_hour_timestamps']:,}",
        f"Unique stations retained:             {model_base['station'].nunique()} | Districts: {model_base['district'].nunique()}",
    ]
    report_txt = METRICS_DIR / "04_preprocessing_report.txt"
    report_txt.write_text("\n".join(txt_lines), encoding="utf-8")

    print("\n".join(txt_lines))
    print(f"\nSaved provisional cleaned to {prov_path}")
    print(f"Saved final modeling base to {model_base_path}")
    return prov_df, model_base


if __name__ == "__main__":
    run_preprocessing()
