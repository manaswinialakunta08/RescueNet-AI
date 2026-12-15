"""Phase 7: Reproducible Preprocessing Pipeline for Water-Level Datasets (_006 & _007).

Produces separate, clean, audit-traceable processed datasets for _006 and _007
without modifying original raw CSVs or merging incompatible basins/datums.

Excluded records (saved to data/interim/water_level/audit/):
- Confirmed exact duplicate extra rows (excluding SlNo)
- Conflicting (station, timestamp) pairs (ambiguous ground truth)
- Missing NaN water_level_m rows (never zero-imputed)
- Physically impossible > 10,000 m telemetry corruptions (7.428e9 m)

Preserved with explicit flags:
- Legitimate stable readings (2-23 obs)
- Prolonged flatlines (>= 24h and >= 168h)
- Potential datum/regime shifts (< 5m, Poduttur bands, 1h jumps > 10m)
- Extreme positive values <= 10,000 m and off-hour timestamps
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    AUDIT_WL_DIR,
    DATASETS,
    PROCESSED_WL_DIR,
    REPORTS_WL_DIR,
    STANDARD_WL_COLUMN_MAP,
    TIMESTAMP_FORMAT,
)


def preprocess_dataset(tag: str, raw_path: Path) -> dict:
    raw_df = pd.read_csv(raw_path, low_memory=False)
    df = raw_df.rename(columns=STANDARD_WL_COLUMN_MAP).copy()
    n_raw = len(df)

    # 1. Parse timestamps & strip whitespace on string identifiers
    df["timestamp"] = pd.to_datetime(df["timestamp_raw"], format=TIMESTAMP_FORMAT, errors="coerce")
    for col in ["station", "district", "tehsil", "river", "basin", "tributary", "local_river"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()

    # 2. Replace '-' placeholder with NaN and identify 100%-empty columns
    placeholder_cols = ["block", "village", "subtributary", "sub_subtributary", "local_river"]
    for col in placeholder_cols:
        if col in df.columns:
            df[col] = df[col].replace("-", np.nan)
    dropped_empty_cols = [c for c in placeholder_cols if c in df.columns and df[c].isna().all()]

    # 3. Exact duplicate removal (excluding sl_no)
    non_id_cols = [c for c in df.columns if c not in ("sl_no", "timestamp")]
    is_exact_dup = df.duplicated(subset=non_id_cols, keep="first")
    n_exact_dup_removed = int(is_exact_dup.sum())
    dedup = df.loc[~is_exact_dup].copy()

    # 4. Separate conflicting (station, timestamp) pairs -> audit file
    ts_nunique = dedup.groupby(["station", "timestamp"])["water_level_m"].transform("nunique")
    ts_na = dedup["water_level_m"].isna().groupby([dedup["station"], dedup["timestamp"]]).transform("sum")
    ts_nonnull = dedup["water_level_m"].notna().groupby([dedup["station"], dedup["timestamp"]]).transform("sum")
    is_conflict = (ts_nunique > 1) | ((ts_na > 0) & (ts_nonnull > 0))
    conflicts_audit = dedup.loc[is_conflict].sort_values(["station", "timestamp", "sl_no"]).copy()
    conflicts_audit.to_csv(AUDIT_WL_DIR / f"rwl_{tag}_conflicts_audit.csv", index=False)
    n_conflict_excluded = int(is_conflict.sum())

    non_conflict = dedup.loc[~is_conflict].copy()
    # Handle any remaining identical-value duplicates revealed after whitespace strip
    extra_after_strip = int(non_conflict.duplicated(subset=["station", "timestamp"], keep="first").sum())
    if extra_after_strip > 0:
        non_conflict = non_conflict.drop_duplicates(subset=["station", "timestamp"], keep="first").copy()

    # 5. Separate missing NaN water_level_m -> audit file (never zero-fill)
    is_missing_wl = non_conflict["water_level_m"].isna()
    missing_audit = non_conflict.loc[is_missing_wl].copy()
    missing_audit.to_csv(AUDIT_WL_DIR / f"rwl_{tag}_missing_wl_audit.csv", index=False)
    n_missing_excluded = int(is_missing_wl.sum())

    # 6. Separate physically impossible > 10,000 m telemetry corruptions -> audit file
    is_corrupt_gt10k = non_conflict["water_level_m"] > 10000.0
    corrupt_audit = non_conflict.loc[is_corrupt_gt10k].copy()
    corrupt_audit.to_csv(AUDIT_WL_DIR / f"rwl_{tag}_corrupted_gt10000m_audit.csv", index=False)
    n_corrupt_excluded = int(is_corrupt_gt10k.sum())

    # 7. Build processed dataset (preserving extreme <= 10,000 m, flatlines, datum shifts with flags)
    proc = non_conflict.loc[(~is_missing_wl) & (~is_corrupt_gt10k)].drop(columns=dropped_empty_cols).copy()
    proc = proc.sort_values(["station", "timestamp"]).reset_index(drop=True)
    proc["source_dataset"] = f"rwl_{tag}"

    # Chronological step & anomaly flags (strictly backward-looking or run-length diagnostic)
    proc["prev_obs_gap_hours"] = proc.groupby("station")["timestamp"].diff().dt.total_seconds() / 3600.0
    proc["wl_diff_1h"] = np.where(
        proc["prev_obs_gap_hours"] == 1.0,
        proc["water_level_m"] - proc.groupby("station")["water_level_m"].shift(1),
        np.nan,
    )
    proc["flag_off_hour_timestamp"] = (proc["timestamp"].dt.minute != 0) | (proc["timestamp"].dt.second != 0)
    proc["flag_lt_5m_regime"] = proc["water_level_m"] < 5.0
    proc["flag_band_950_to_1050m"] = (proc["water_level_m"] >= 950.0) & (proc["water_level_m"] <= 1050.0)
    proc["flag_gt_1000m"] = proc["water_level_m"] > 1000.0
    proc["flag_jump_gt_10m_1h"] = proc["wl_diff_1h"].abs() > 10.0

    # Flatline run length on consecutive non-conflict readings
    changed = (
        (proc["station"] != proc["station"].shift(1))
        | (proc["water_level_m"] != proc["water_level_m"].shift(1))
    )
    proc["flatline_run_length"] = proc.groupby(changed.cumsum())["water_level_m"].transform("count")
    proc["flag_flatline_ge_24h"] = proc["flatline_run_length"] >= 24
    proc["flag_flatline_ge_168h"] = proc["flatline_run_length"] >= 168

    if tag == "007":
        proc["value_regime_band"] = np.where(
            proc["water_level_m"] < 20.0,
            "low_lt20m",
            np.where(proc["water_level_m"] <= 450.0, "mid_20_450m", "high_gt450m"),
        )
        proc["flag_post_nov2022_period"] = proc["timestamp"] >= pd.Timestamp("2022-11-01")

    proc["is_clean_regime_candidate"] = (
        (~proc["flag_flatline_ge_24h"])
        & (~proc["flag_jump_gt_10m_1h"])
        & (~proc["flag_band_950_to_1050m"])
        & (~proc["flag_gt_1000m"])
    )

    out_path = PROCESSED_WL_DIR / f"rwl_{tag}_processed.csv"
    proc.to_csv(out_path, index=False)

    return {
        "dataset_tag": tag,
        "raw_path": str(raw_path),
        "processed_path": str(out_path),
        "raw_rows": int(n_raw),
        "exact_duplicates_removed": n_exact_dup_removed,
        "extra_dups_after_whitespace_strip": extra_after_strip,
        "conflicting_rows_excluded": n_conflict_excluded,
        "missing_wl_rows_excluded": n_missing_excluded,
        "corrupted_gt10000m_excluded": n_corrupt_excluded,
        "dropped_100pct_empty_cols": dropped_empty_cols,
        "final_processed_rows": int(len(proc)),
        "retention_pct_of_raw": round(float(len(proc) / n_raw * 100.0), 2),
        "flagged_in_processed": {
            "off_hour_timestamps": int(proc["flag_off_hour_timestamp"].sum()),
            "lt_5m_regime": int(proc["flag_lt_5m_regime"].sum()),
            "band_950_to_1050m": int(proc["flag_band_950_to_1050m"].sum()),
            "gt_1000m": int(proc["flag_gt_1000m"].sum()),
            "jump_gt_10m_1h": int(proc["flag_jump_gt_10m_1h"].sum()),
            "flatline_ge_24h": int(proc["flag_flatline_ge_24h"].sum()),
            "flatline_ge_168h": int(proc["flag_flatline_ge_168h"].sum()),
            "clean_regime_candidates": int(proc["is_clean_regime_candidate"].sum()),
        },
    }


def main() -> None:
    s6 = preprocess_dataset("006", DATASETS["006"])
    s7 = preprocess_dataset("007", DATASETS["007"])
    out = {"006": s6, "007": s7}
    with open(REPORTS_WL_DIR / "11_preprocessing_summary.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    for tag, s in [("006", s6), ("007", s7)]:
        print(f"\n=== PREPROCESSING SUMMARY: {tag} ===")
        print(f"Raw: {s['raw_rows']:,} -> Exact dups removed: -{s['exact_duplicates_removed']:,} "
              f"-> Conflicts excluded: -{s['conflicting_rows_excluded']:,} "
              f"-> Missing NaN excluded: -{s['missing_wl_rows_excluded']:,} "
              f"-> Corrupt >10km excluded: -{s['corrupted_gt10000m_excluded']:,}")
        print(f"Final processed rows: {s['final_processed_rows']:,} ({s['retention_pct_of_raw']}%)")
        print(f"Retained flags: {s['flagged_in_processed']}")


if __name__ == "__main__":
    main()
