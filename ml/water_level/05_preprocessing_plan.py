"""Phase 5: Reproducible Preprocessing Plan & Provisional Cleaning (_006 & _007).

Preserves raw CSVs unmodified and executes traceable provisional cleaning:
1. Standardizes column names and strips trailing whitespace in string identifiers
   (e.g. 'Murreduvagu ', 'Bichkunda ', 'Pitlam ').
2. Converts '-' placeholder strings to NaN and identifies 100%-empty columns.
3. Deduplicates exact duplicate rows (excluding SlNo).
4. Separates / excludes:
   - Missing NaN water_level_m rows (never imputed with 0.0)
   - Conflicting (station, timestamp) pairs (cannot uniquely define stage)
   - Mathematically impossible telemetry corruptions (> 10,000 m, i.e. 7.428e9 m)
5. Preserves ALL remaining extreme positive values, < 5 m regime shifts, 1h jumps,
   and >= 24h flatlines WITH explicit quality flags so downstream datum-harmonization
   decisions are transparent and reversible.

Saves provisional cleaned datasets to data/interim/water_level/ and accounting
report to reports/metrics/water_level/05_preprocessing_plan.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import INTERIM_WL_DIR, METRICS_WL_DIR


def process_single(tag: str) -> dict:
    qc_path = INTERIM_WL_DIR / f"rwl_{tag}_quality_checked.csv"
    df = pd.read_csv(qc_path, low_memory=False)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    n_raw = len(df)

    # 1. Strip whitespace in categorical text columns
    for col in ["station", "district", "tehsil", "river", "basin", "tributary", "local_river"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()

    # 2. Replace '-' placeholder strings with NaN and drop 100%-empty columns
    placeholder_cols = ["block", "village", "subtributary", "sub_subtributary", "local_river"]
    for col in placeholder_cols:
        if col in df.columns:
            df[col] = df[col].replace("-", np.nan)
    dropped_empty_cols = [c for c in placeholder_cols if c in df.columns and df[c].isna().all()]

    # 3. Drop exact duplicates (excluding sl_no)
    prov = df.loc[~df["flag_exact_duplicate_drop_candidate"]].copy()
    n_after_dedup = len(prov)

    # 4. Exclude missing NaN water_level_m, conflicting (station, timestamp), and >10,000m corruption
    #    Note: after whitespace stripping, re-check exact (station, timestamp) uniqueness
    n_missing_wl = int(prov["flag_missing_wl"].sum())
    n_conflict = int(prov["flag_conflicting_station_ts"].sum())
    n_corrupt_gt10k = int(prov["flag_gt_10000m_wl"].sum())

    mask_keep = (
        (~prov["flag_missing_wl"])
        & (~prov["flag_conflicting_station_ts"])
        & (~prov["flag_gt_10000m_wl"])
    )
    prov_clean = prov.loc[mask_keep].drop(columns=dropped_empty_cols).copy()
    prov_clean = prov_clean.sort_values(["station", "timestamp", "sl_no"]).reset_index(drop=True)

    # Ensure no (station, timestamp) collisions remain after whitespace stripping
    dup_after_strip = int(prov_clean.duplicated(subset=["station", "timestamp"]).sum())
    if dup_after_strip > 0:
        prov_clean = prov_clean.drop_duplicates(subset=["station", "timestamp"], keep="first").reset_index(drop=True)

    # Recompute clean chronological step & flatline flags on the provisional cleaned series
    prov_clean["clean_prev_gap_hours"] = (
        prov_clean.groupby("station")["timestamp"].diff().dt.total_seconds() / 3600.0
    )
    prov_clean["clean_wl_diff_1h"] = np.where(
        prov_clean["clean_prev_gap_hours"] == 1.0,
        prov_clean["water_level_m"] - prov_clean.groupby("station")["water_level_m"].shift(1),
        np.nan,
    )
    prov_clean["flag_clean_jump_gt_10m_1h"] = prov_clean["clean_wl_diff_1h"].abs() > 10.0

    changed = (
        (prov_clean["station"] != prov_clean["station"].shift(1))
        | (prov_clean["water_level_m"] != prov_clean["water_level_m"].shift(1))
    )
    run_len = prov_clean.groupby(changed.cumsum())["water_level_m"].transform("count")
    prov_clean["flatline_run_length"] = run_len
    prov_clean["flag_flatline_ge_24h"] = run_len >= 24

    out_path = INTERIM_WL_DIR / f"rwl_{tag}_provisional_cleaned.csv"
    prov_clean.to_csv(out_path, index=False)

    return {
        "dataset_tag": tag,
        "raw_records": int(n_raw),
        "after_exact_dedup": int(n_after_dedup),
        "exact_duplicates_removed": int(n_raw - n_after_dedup),
        "dropped_100pct_empty_cols": dropped_empty_cols,
        "excluded_missing_wl_in_dedup": n_missing_wl,
        "excluded_conflicting_rows_in_dedup": n_conflict,
        "excluded_corrupt_gt10000m_in_dedup": n_corrupt_gt10k,
        "dup_after_whitespace_strip_removed": dup_after_strip,
        "provisional_cleaned_records": int(len(prov_clean)),
        "retention_pct_of_raw": round(float(len(prov_clean) / n_raw * 100.0), 2),
        "retained_flagged_counts": {
            "lt_5m_regime": int((prov_clean["water_level_m"] < 5.0).sum()),
            "band_950_1050m": int(((prov_clean["water_level_m"] >= 950.0) & (prov_clean["water_level_m"] <= 1050.0)).sum()),
            "gt_1000m_le_10000m": int((prov_clean["water_level_m"] > 1000.0).sum()),
            "clean_1h_jump_gt_10m": int(prov_clean["flag_clean_jump_gt_10m_1h"].sum()),
            "flatline_ge_24h": int(prov_clean["flag_flatline_ge_24h"].sum()),
            "off_hour_timestamps": int(prov_clean["flag_off_hour_timestamp"].sum()),
        },
        "output_path": str(out_path),
    }


def main() -> None:
    res_006 = process_single("006")
    res_007 = process_single("007")

    plan = {
        "datasets": {"006": res_006, "007": res_007},
        "recommended_next_stage_rules": [
            "1. Keep _006 (Godavari) and _007 (Krishna) tagged by source_dataset and basin; combine only after per-station datum verification.",
            "2. Never impute missing timestamps or NaN water levels with 0.0 (river stage is continuous, not event-based; 0.0 does not occur in either dataset).",
            "3. Resolve datum/regime shifts per station before modeling (e.g., Poduttur <5m in 2021-2022 vs ~539m in 2022-2025; _006 stations switching between <5m depth and MeanSeaLevel-scale stage).",
            "4. Inspect and isolate >=24h flatlines (sensor freezes) and >=950m/1h-jump >10m spikes using domain/agency verification before selecting training targets.",
            "5. Use strict chronological splits (no random shuffling) keeping identical timestamps together, and compute station baselines/scalers on training data only.",
        ],
    }

    with open(METRICS_WL_DIR / "05_preprocessing_plan.json", "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)

    print("=== PHASE 5: PROVISIONAL PREPROCESSING COMPLETE ===")
    for tag, r in [("006", res_006), ("007", res_007)]:
        print(
            f"Dataset {tag}: raw={r['raw_records']:,} -> dedup={r['after_exact_dedup']:,} -> "
            f"provisional_cleaned={r['provisional_cleaned_records']:,} ({r['retention_pct_of_raw']}%)"
        )
        print(f"  Retained flagged: {r['retained_flagged_counts']}")


if __name__ == "__main__":
    main()
