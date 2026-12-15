"""Phase 3 (Step 3): Leak-Free Water-Level Feature Engineering (_006 & _007).

Builds exact-timestamp lags, differences, rates of rise, backward-only rolling
statistics, and calendar/cyclical features from rwl_{tag}_processed.csv without
crossing stations, crossing timestamp gaps, or introducing future leakage.

Outputs per dataset (kept separate):
- data/interim/water_level/rwl_{tag}_features_all_1h_targets.csv
  (all rows with an exact t+1h target, retaining gap indicators)
- data/processed/water_level/rwl_{tag}_forecasting_features.csv
  (rows with uninterrupted 24h contiguous history <= t AND exact t+1h target,
   guaranteeing zero NaNs in modeling features and zero cross-gap rolling)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import INTERIM_WL_DIR, PROCESSED_WL_DIR, REPORTS_WL_DIR

TARGET_COL = "Target_Next_Hour_Water_Level"

FEATURE_COLS = [
    "wl_current",
    "wl_lag_1h",
    "wl_lag_2h",
    "wl_lag_3h",
    "wl_lag_6h",
    "wl_lag_12h",
    "wl_lag_24h",
    "wl_diff_1h",
    "wl_diff_3h",
    "wl_diff_6h",
    "wl_diff_24h",
    "rate_of_rise_3h",
    "rate_of_rise_6h",
    "wl_rolling_mean_6h",
    "wl_rolling_std_6h",
    "wl_rolling_min_6h",
    "wl_rolling_max_6h",
    "wl_rolling_mean_24h",
    "wl_rolling_std_24h",
    "wl_rolling_min_24h",
    "wl_rolling_max_24h",
    "hour",
    "day",
    "month",
    "dayofweek",
    "hour_sin",
    "hour_cos",
    "month_sin",
    "month_cos",
    "is_sw_monsoon_jun_sep",
    "latitude",
    "longitude",
    "mean_sea_level",
]


def assign_season(month: int) -> str:
    if month in (1, 2):
        return "Winter"
    if month in (3, 4, 5):
        return "Pre-Monsoon"
    if month in (6, 7, 8, 9):
        return "SW-Monsoon"
    return "Post-Monsoon"


def engineer_features(tag: str) -> dict:
    proc_path = PROCESSED_WL_DIR / f"rwl_{tag}_processed.csv"
    df = pd.read_csv(proc_path, low_memory=False)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values(["station", "timestamp"]).reset_index(drop=True)
    n_processed = len(df)

    # Exact (station, timestamp) lookup maps
    idx_wl = df.set_index(["station", "timestamp"])["water_level_m"]
    idx_flat = df.set_index(["station", "timestamp"])["flag_flatline_ge_24h"]
    idx_clean = df.set_index(["station", "timestamp"])["is_clean_regime_candidate"]

    # Target: strictly exact t + 1h at the same station
    ts_next = df["timestamp"] + pd.Timedelta(hours=1)
    next_idx = pd.MultiIndex.from_arrays([df["station"], ts_next])
    df[TARGET_COL] = next_idx.map(idx_wl)
    df["flag_target_flatline_ge_24h"] = next_idx.map(idx_flat).fillna(False).astype(bool)
    df["flag_target_is_clean_candidate"] = next_idx.map(idx_clean).fillna(False).astype(bool)

    # Contiguous uninterrupted 1h run length ending at t
    is_1h_step = (df["station"] == df["station"].shift(1)) & (df["prev_obs_gap_hours"] == 1.0)
    block_id = (~is_1h_step).cumsum()
    df["contiguous_1h_run"] = df.groupby(block_id).cumcount() + 1

    # Exact-hour lags (zero cross-gap shifting: only populated when contiguous 1h run covers lag k)
    df["wl_current"] = df["water_level_m"]
    for k in range(1, 25):
        shifted = df.groupby(block_id)["water_level_m"].shift(k)
        df[f"_exact_lag_{k}h"] = shifted

    for k in (1, 2, 3, 6, 12, 24):
        df[f"wl_lag_{k}h"] = df[f"_exact_lag_{k}h"]

    # Differences & rates of rise (strictly backward <= t)
    df["wl_diff_1h"] = df["wl_current"] - df["wl_lag_1h"]
    df["wl_diff_3h"] = df["wl_current"] - df["wl_lag_3h"]
    df["wl_diff_6h"] = df["wl_current"] - df["wl_lag_6h"]
    df["wl_diff_24h"] = df["wl_current"] - df["wl_lag_24h"]
    df["rate_of_rise_3h"] = df["wl_diff_3h"] / 3.0
    df["rate_of_rise_6h"] = df["wl_diff_6h"] / 6.0

    # Backward-only rolling windows inside contiguous 1h blocks (no cross-gap rolling!)
    grp_block = df.groupby(block_id)["water_level_m"]
    df["wl_rolling_mean_6h"] = grp_block.rolling(6, min_periods=6).mean().reset_index(level=0, drop=True)
    df["wl_rolling_std_6h"] = grp_block.rolling(6, min_periods=6).std(ddof=1).reset_index(level=0, drop=True)
    df["wl_rolling_min_6h"] = grp_block.rolling(6, min_periods=6).min().reset_index(level=0, drop=True)
    df["wl_rolling_max_6h"] = grp_block.rolling(6, min_periods=6).max().reset_index(level=0, drop=True)

    df["wl_rolling_mean_24h"] = grp_block.rolling(24, min_periods=24).mean().reset_index(level=0, drop=True)
    df["wl_rolling_std_24h"] = grp_block.rolling(24, min_periods=24).std(ddof=1).reset_index(level=0, drop=True)
    df["wl_rolling_min_24h"] = grp_block.rolling(24, min_periods=24).min().reset_index(level=0, drop=True)
    df["wl_rolling_max_24h"] = grp_block.rolling(24, min_periods=24).max().reset_index(level=0, drop=True)

    # Window quality/regime integrity flags over [t-23h, t] (strictly <= t)
    flat_roll24 = df.groupby(block_id)["flag_flatline_ge_24h"].rolling(24, min_periods=24).max().reset_index(level=0, drop=True)
    jump_roll24 = df.groupby(block_id)["flag_jump_gt_10m_1h"].rolling(23, min_periods=1).max().reset_index(level=0, drop=True)
    df["flag_window_24h_has_flatline_ge24h"] = flat_roll24.fillna(0).astype(bool)
    df["flag_window_24h_has_jump_gt10m"] = jump_roll24.fillna(0).astype(bool)
    df["flag_window_24h_mixed_lt5m_regime"] = (df["wl_rolling_min_24h"] < 5.0) & (df["wl_rolling_max_24h"] > 50.0)

    # Calendar & seasonal features from timestamp t
    df["hour"] = df["timestamp"].dt.hour
    df["day"] = df["timestamp"].dt.day
    df["month"] = df["timestamp"].dt.month
    df["dayofweek"] = df["timestamp"].dt.dayofweek
    df["season"] = df["month"].map(assign_season)
    df["hour_sin"] = np.sin(2.0 * np.pi * df["hour"] / 24.0)
    df["hour_cos"] = np.cos(2.0 * np.pi * df["hour"] / 24.0)
    df["month_sin"] = np.sin(2.0 * np.pi * (df["month"] - 1) / 12.0)
    df["month_cos"] = np.cos(2.0 * np.pi * (df["month"] - 1) / 12.0)
    df["is_sw_monsoon_jun_sep"] = df["month"].isin([6, 7, 8, 9]).astype(int)

    # Target diagnostic flags (NOT model inputs)
    df["flag_target_jump_gt10m"] = (df[TARGET_COL] - df["wl_current"]).abs() > 10.0

    # Clean candidate marker (all 24h window + t+1h clean, non-flatline <24h, same-regime, |Δ|<=10m)
    df["is_clean_modeling_candidate"] = (
        df["is_clean_regime_candidate"]
        & df["flag_target_is_clean_candidate"]
        & (~df["flag_window_24h_has_flatline_ge24h"])
        & (~df["flag_window_24h_has_jump_gt10m"])
        & (~df["flag_window_24h_mixed_lt5m_regime"])
        & (~df["flag_target_jump_gt10m"])
    )

    # Drop temporary internal lag columns
    df = df.drop(columns=[f"_exact_lag_{k}h" for k in range(1, 25)])

    # 1. Interim table: all rows with exact t+1h target
    all_1h = df.dropna(subset=[TARGET_COL]).sort_values(["timestamp", "station"]).reset_index(drop=True)
    all_1h["is_complete_24h_features"] = all_1h["contiguous_1h_run"] >= 25
    interim_path = INTERIM_WL_DIR / f"rwl_{tag}_features_all_1h_targets.csv"
    all_1h.to_csv(interim_path, index=False)

    # 2. Final forecasting feature dataset: complete gap-free 24h lag+rolling history (t-24h..t = 25 consecutive hours) + exact t+1h target
    final_df = all_1h.loc[all_1h["contiguous_1h_run"] >= 25].copy()
    final_df = final_df.sort_values(["timestamp", "station"]).reset_index(drop=True)

    # Verify zero NaNs across all modeling features + target
    nan_check = int(final_df[FEATURE_COLS + [TARGET_COL]].isna().sum().sum())
    assert nan_check == 0, f"Found {nan_check} NaNs in final features for {tag}!"

    final_path = PROCESSED_WL_DIR / f"rwl_{tag}_forecasting_features.csv"
    final_df.to_csv(final_path, index=False)

    summary = {
        "dataset_tag": tag,
        "processed_rows": int(n_processed),
        "rows_with_exact_t_plus_1h_target": int(len(all_1h)),
        "rows_with_complete_24h_history_and_target": int(len(final_df)),
        "rows_dropped_no_t_plus_1h": int(n_processed - len(all_1h)),
        "rows_dropped_incomplete_24h_history": int(len(all_1h) - len(final_df)),
        "zero_nans_in_features_and_target": True,
        "preserved_flags_counts_in_final": {
            "flatline_ge_24h_curr": int(final_df["flag_flatline_ge_24h"].sum()),
            "window_24h_has_flatline_ge24h": int(final_df["flag_window_24h_has_flatline_ge24h"].sum()),
            "lt_5m_regime_curr": int(final_df["flag_lt_5m_regime"].sum()),
            "window_24h_mixed_lt5m_regime": int(final_df["flag_window_24h_mixed_lt5m_regime"].sum()),
            "target_jump_gt10m": int(final_df["flag_target_jump_gt10m"].sum()),
            "clean_modeling_candidates": int(final_df["is_clean_modeling_candidate"].sum()),
        },
        "feature_cols": FEATURE_COLS,
        "target_col": TARGET_COL,
        "interim_path": str(interim_path),
        "final_path": str(final_path),
    }
    return summary


def main() -> None:
    s6 = engineer_features("006")
    s7 = engineer_features("007")
    out = {"006": s6, "007": s7}
    with open(REPORTS_WL_DIR / "14_feature_engineering_summary.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    for tag, s in [("006", s6), ("007", s7)]:
        print(f"\n=== FEATURE ENGINEERING SUMMARY: {tag} ===")
        print(f"Processed: {s['processed_rows']:,} -> Exact t+1h target: {s['rows_with_exact_t_plus_1h_target']:,} "
              f"-> Complete 24h gap-free features + target: {s['rows_with_complete_24h_history_and_target']:,}")
        print(f"Flags preserved in final: {s['preserved_flags_counts_in_final']}")


if __name__ == "__main__":
    main()
