"""Phase 5: Timestamp and Measurement Validation for _006 and _007.

Checks on raw and deduplicated non-conflict streams:
- Invalid/unparseable timestamps, raw SlNo chronological disorder, duplicate timestamps
- Off-hour timestamps, irregular sampling intervals, and missing hourly grid coverage
- Negative, zero, and extreme high readings
- Decimal precision (0, 1, 2, 3, >3 decimal places) across years and stations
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
    REPORTS_WL_DIR,
    STANDARD_WL_COLUMN_MAP,
    TIMESTAMP_FORMAT,
)


def decimal_precision_counts(series: pd.Series) -> dict[str, int]:
    """Count decimal precision buckets on finite non-null numeric series."""
    s = series.dropna()
    if len(s) == 0:
        return {}
    # Format up to 6 decimals without scientific notation and count trailing non-zero digits
    rounded0 = np.isclose(s, np.round(s, 0), atol=1e-9)
    rounded1 = np.isclose(s, np.round(s, 1), atol=1e-9) & ~rounded0
    rounded2 = np.isclose(s, np.round(s, 2), atol=1e-9) & ~rounded0 & ~rounded1
    rounded3 = np.isclose(s, np.round(s, 3), atol=1e-9) & ~rounded0 & ~rounded1 & ~rounded2
    gt3 = ~(rounded0 | rounded1 | rounded2 | rounded3)
    return {
        "0_decimals_integer": int(rounded0.sum()),
        "1_decimal": int(rounded1.sum()),
        "2_decimals": int(rounded2.sum()),
        "3_decimals": int(rounded3.sum()),
        "gt_3_decimals": int(gt3.sum()),
    }


def validate_dataset(tag: str, raw_path: Path) -> dict:
    raw_df = pd.read_csv(raw_path, low_memory=False).rename(columns=STANDARD_WL_COLUMN_MAP)
    raw_df["station_clean"] = raw_df["station"].astype(str).str.strip()
    raw_df["timestamp"] = pd.to_datetime(raw_df["timestamp_raw"], format=TIMESTAMP_FORMAT, errors="coerce")

    invalid_ts = int(raw_df["timestamp"].isna().sum())

    # Raw ordering check within each station in file/SlNo order
    raw_sorted_slno = raw_df.sort_values(["station_clean", "sl_no"])
    prev_ts_raw_order = raw_sorted_slno.groupby("station_clean")["timestamp"].shift(1)
    out_of_order_count = int((raw_sorted_slno["timestamp"] < prev_ts_raw_order).sum())

    # Load provisional cleaned for post-dedup/post-conflict validation
    prov = pd.read_csv(INTERIM_WL_DIR / f"rwl_{tag}_provisional_cleaned.csv", low_memory=False)
    prov["timestamp"] = pd.to_datetime(prov["timestamp"])
    prov = prov.sort_values(["station", "timestamp"]).reset_index(drop=True)
    prov["year"] = prov["timestamp"].dt.year

    # Interval breakdown on provisional cleaned
    gaps = prov.groupby("station")["timestamp"].diff().dt.total_seconds() / 3600.0
    gaps_valid = gaps.dropna()
    off_hour = int(((prov["timestamp"].dt.minute != 0) | (prov["timestamp"].dt.second != 0)).sum())

    # Missing hourly observations relative to [first_ts, last_ts] span per station
    st_span = (
        prov.groupby("station", as_index=False)
        .agg(first_ts=("timestamp", "min"), last_ts=("timestamp", "max"), n_obs=("timestamp", "count"))
    )
    st_span["expected_hourly_slots"] = (
        ((st_span["last_ts"] - st_span["first_ts"]).dt.total_seconds() / 3600.0) + 1.0
    ).astype(int)
    st_span["on_hour_obs"] = (
        prov.assign(is_on_hour=(prov["timestamp"].dt.minute == 0) & (prov["timestamp"].dt.second == 0))
        .groupby("station")["is_on_hour"]
        .sum()
        .reindex(st_span["station"])
        .to_numpy()
        .astype(int)
    )
    st_span["missing_hourly_slots"] = st_span["expected_hourly_slots"] - st_span["on_hour_obs"]
    st_span["on_hour_completeness_pct"] = (
        st_span["on_hour_obs"] / st_span["expected_hourly_slots"] * 100.0
    ).round(2)
    st_span.to_csv(REPORTS_WL_DIR / f"10_hourly_completeness_{tag}.csv", index=False)

    # Measurement precision overall & by year
    prec_overall = decimal_precision_counts(prov["water_level_m"])
    prec_by_year = {
        str(y): decimal_precision_counts(sub["water_level_m"])
        for y, sub in prov.groupby("year")
    }

    summary = {
        "dataset_tag": tag,
        "raw_checks": {
            "raw_rows": int(len(raw_df)),
            "invalid_unparseable_timestamps": invalid_ts,
            "duplicate_station_timestamp_rows_raw": int(
                raw_df.duplicated(subset=["station_clean", "timestamp"], keep=False).sum()
            ),
            "out_of_chronological_order_steps_in_raw_slno": out_of_order_count,
            "negative_readings": int((raw_df["water_level_m"] < 0).sum()),
            "zero_readings": int((raw_df["water_level_m"] == 0).sum()),
            "extreme_gt_1000m": int((raw_df["water_level_m"] > 1000.0).sum()),
            "extreme_gt_10000m": int((raw_df["water_level_m"] > 10000.0).sum()),
        },
        "provisional_cleaned_checks": {
            "rows": int(len(prov)),
            "off_hour_timestamps": off_hour,
            "interval_counts": {
                "total_intervals": int(len(gaps_valid)),
                "sub_hourly_lt_1h": int((gaps_valid < 1.0).sum()),
                "exact_1h": int((gaps_valid == 1.0).sum()),
                "gap_gt_1h_to_6h": int(((gaps_valid > 1.0) & (gaps_valid <= 6.0)).sum()),
                "gap_gt_6h_to_24h": int(((gaps_valid > 6.0) & (gaps_valid <= 24.0)).sum()),
                "gap_gt_24h": int((gaps_valid > 24.0).sum()),
                "max_gap_hours": float(gaps_valid.max()),
            },
            "expected_hourly_slots_sum": int(st_span["expected_hourly_slots"].sum()),
            "on_hour_obs_sum": int(st_span["on_hour_obs"].sum()),
            "missing_hourly_slots_sum": int(st_span["missing_hourly_slots"].sum()),
            "overall_on_hour_completeness_pct": round(
                float(st_span["on_hour_obs"].sum() / st_span["expected_hourly_slots"].sum() * 100.0), 2
            ),
            "precision_overall": prec_overall,
            "precision_by_year": prec_by_year,
        },
    }
    return summary


def main() -> None:
    s6 = validate_dataset("006", DATASETS["006"])
    s7 = validate_dataset("007", DATASETS["007"])
    out = {"006": s6, "007": s7}
    with open(REPORTS_WL_DIR / "10_timestamp_and_measurement_validation.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    for tag, s in [("006", s6), ("007", s7)]:
        print(f"\n=== TIMESTAMP & MEASUREMENT VALIDATION: {tag} ===")
        print(f"Raw: invalid_ts={s['raw_checks']['invalid_unparseable_timestamps']}, "
              f"out_of_order={s['raw_checks']['out_of_chronological_order_steps_in_raw_slno']:,}, "
              f"neg={s['raw_checks']['negative_readings']}, zero={s['raw_checks']['zero_readings']}, "
              f">1000m={s['raw_checks']['extreme_gt_1000m']}")
        pc = s["provisional_cleaned_checks"]
        print(f"Provisional clean: rows={pc['rows']:,}, off_hour={pc['off_hour_timestamps']:,}, "
              f"on_hour_completeness={pc['overall_on_hour_completeness_pct']}%")
        print(f"Intervals: {pc['interval_counts']}")
        print(f"Precision: {pc['precision_overall']}")


if __name__ == "__main__":
    main()
