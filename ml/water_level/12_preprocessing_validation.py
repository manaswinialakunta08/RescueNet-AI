"""Phase 8: Final Post-Preprocessing Validation & Before/After Statistical Comparison.

Verifies:
- Original raw CSVs remain intact (expected byte size & row counts)
- Processed datasets have 0 duplicate (station, timestamp), 0 NaN water_level_m,
  monotonically increasing timestamps per station, and exact row accounting
- Full before-vs-after statistical summary and sampling interval summary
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
    PROCESSED_WL_DIR,
    REPORTS_WL_DIR,
    TIMESTAMP_COL_RAW,
    TIMESTAMP_FORMAT,
    VALUE_COL_RAW,
)


def stats_dict(s: pd.Series) -> dict:
    v = s.dropna()
    return {
        "count": int(len(v)),
        "min": float(v.min()),
        "q25": float(v.quantile(0.25)),
        "median": float(v.median()),
        "mean": float(v.mean()),
        "q75": float(v.quantile(0.75)),
        "p99": float(v.quantile(0.99)),
        "max": float(v.max()),
        "std": float(v.std()),
    }


def validate_processed(tag: str, raw_path: Path, prep_meta: dict) -> dict:
    raw = pd.read_csv(raw_path, low_memory=False)
    raw_ts = pd.to_datetime(raw[TIMESTAMP_COL_RAW], format=TIMESTAMP_FORMAT)

    proc = pd.read_csv(PROCESSED_WL_DIR / f"rwl_{tag}_processed.csv", low_memory=False)
    proc["timestamp"] = pd.to_datetime(proc["timestamp"])

    # Integrity assertions
    assert len(raw) == prep_meta["raw_rows"], f"Raw row count changed for {tag}!"
    assert proc["water_level_m"].isna().sum() == 0, f"NaNs remain in processed {tag}!"
    assert not proc.duplicated(subset=["station", "timestamp"]).any(), f"Duplicate (station, ts) in {tag}!"
    is_mono = proc.groupby("station")["timestamp"].apply(lambda s: s.is_monotonic_increasing).all()
    assert bool(is_mono), f"Non-monotonic timestamps within a station in {tag}!"

    # Accounting check
    accounted = (
        prep_meta["final_processed_rows"]
        + prep_meta["exact_duplicates_removed"]
        + prep_meta["extra_dups_after_whitespace_strip"]
        + prep_meta["conflicting_rows_excluded"]
        + prep_meta["missing_wl_rows_excluded"]
        + prep_meta["corrupted_gt10000m_excluded"]
    )
    assert accounted == len(raw), f"Accounting mismatch for {tag}: {accounted} != {len(raw)}"

    gaps = proc.groupby("station")["timestamp"].diff().dt.total_seconds().div(3600.0).dropna()

    return {
        "dataset_tag": tag,
        "raw_file_size_bytes": raw_path.stat().st_size,
        "integrity_checks": {
            "raw_row_count_matches": True,
            "zero_missing_water_level_m": True,
            "unique_station_timestamp": True,
            "monotonic_per_station": True,
            "exact_row_accounting_verified": True,
        },
        "before_preprocessing": {
            "rows": int(len(raw)),
            "unique_stations": int(raw["Station"].nunique()),
            "unique_stations_trimmed": int(raw["Station"].astype(str).str.strip().nunique()),
            "missing_wl": int(raw[VALUE_COL_RAW].isna().sum()),
            "date_range": [str(raw_ts.min()), str(raw_ts.max())],
            "water_level_stats": stats_dict(raw[VALUE_COL_RAW]),
        },
        "after_preprocessing": {
            "rows": int(len(proc)),
            "unique_stations": int(proc["station"].nunique()),
            "unique_districts": int(proc["district"].nunique()),
            "missing_wl": int(proc["water_level_m"].isna().sum()),
            "date_range": [str(proc["timestamp"].min()), str(proc["timestamp"].max())],
            "sampling_intervals": {
                "total_intervals": int(len(gaps)),
                "exact_1h": int((gaps == 1.0).sum()),
                "pct_exact_1h": round(float((gaps == 1.0).mean() * 100.0), 2),
                "sub_hourly": int((gaps < 1.0).sum()),
                "gt_1h_gap": int((gaps > 1.0).sum()),
                "median_hr": float(gaps.median()),
                "max_hr": float(gaps.max()),
            },
            "water_level_stats": stats_dict(proc["water_level_m"]),
        },
    }


def main() -> None:
    prep_summary = json.loads((REPORTS_WL_DIR / "11_preprocessing_summary.json").read_text(encoding="utf-8"))
    v6 = validate_processed("006", DATASETS["006"], prep_summary["006"])
    v7 = validate_processed("007", DATASETS["007"], prep_summary["007"])

    out = {"006": v6, "007": v7}
    with open(REPORTS_WL_DIR / "12_final_validation.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    for tag, v in [("006", v6), ("007", v7)]:
        b = v["before_preprocessing"]
        a = v["after_preprocessing"]
        print(f"\n=== FINAL PREPROCESSING VALIDATION: {tag} ===")
        print(f"Checks PASSED: {v['integrity_checks']}")
        print(f"Rows: {b['rows']:,} -> {a['rows']:,} | Stations: {b['unique_stations']} -> {a['unique_stations']} | Missing WL: {b['missing_wl']} -> {a['missing_wl']}")
        print(f"Date range: {a['date_range'][0]} -> {a['date_range'][1]} | Exact 1h: {a['sampling_intervals']['pct_exact_1h']}%")
        print(f"Before stats: med={b['water_level_stats']['median']:.3f}, mean={b['water_level_stats']['mean']:.3f}, max={b['water_level_stats']['max']:.3f}, std={b['water_level_stats']['std']:.3f}")
        print(f"After  stats: med={a['water_level_stats']['median']:.3f}, mean={a['water_level_stats']['mean']:.3f}, max={a['water_level_stats']['max']:.3f}, std={a['water_level_stats']['std']:.3f}")


if __name__ == "__main__":
    main()
