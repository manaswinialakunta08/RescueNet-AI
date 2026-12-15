"""Phase 4 & 5: Feature Engineering and Chronological Train/Validation/Test Split.

Strictly enforces temporal integrity and zero leakage:
- Target `Target_Next_Hour_Rainfall` is matched via exact (station, timestamp + 1h).
  Rows without an exact t+1h observation are dropped (never shifted across gaps).
- Lags (t-1h, t-2h, t-3h) and rolling statistics (over exact past hourly offsets
  {t, t-1h, t-2h} and {t, ..., t-5h}) are matched via exact timestamps <= t.
- Chronological split (~70% train / 15% val / 15% test) keeps all stations sharing
  the exact same timestamp together in the same split (no random shuffling, no
  timestamp overlap across splits).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import METRICS_DIR, PROCESSED_DIR, TARGET_COL

BASE_NUMERIC_FEATURES = [
    "rainfall_current",
    "rainfall_lag_1h",
    "rainfall_lag_2h",
    "rainfall_lag_3h",
    "has_lag_1h",
    "has_lag_2h",
    "has_lag_3h",
    "diff_1h",
    "hour",
    "day",
    "month",
    "dayofweek",
    "hour_sin",
    "hour_cos",
    "month_sin",
    "month_cos",
    "latitude",
    "longitude",
]

ROLLING_NUMERIC_FEATURES = [
    "rolling_mean_3h",
    "rolling_max_3h",
    "rolling_std_3h",
    "rolling_obs_count_3h",
    "rolling_mean_6h",
    "rolling_obs_count_6h",
]

CATEGORICAL_FEATURES = ["station", "district"]


def find_timestamp_cutoffs(timestamps: pd.Series, train_frac: float = 0.70, val_frac: float = 0.15) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Find timestamp boundaries near target fractions without splitting identical timestamps."""
    ts_counts = timestamps.value_counts().sort_index()
    cum_counts = ts_counts.cumsum()
    total = len(timestamps)

    train_target = total * train_frac
    val_target = total * (train_frac + val_frac)

    train_cutoff = cum_counts[cum_counts >= train_target].index[0]
    val_cutoff = cum_counts[cum_counts >= val_target].index[0]
    return pd.Timestamp(train_cutoff), pd.Timestamp(val_cutoff)


def build_features() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Create exact-timestamp lag/rolling features, target, and chronological splits."""
    base_path = PROCESSED_DIR / "rainfall_modeling_base.csv"
    if not base_path.exists():
        raise FileNotFoundError(
            f"Modeling base file not found at {base_path}. Run 04_preprocessing.py first."
        )

    df = pd.read_csv(base_path, low_memory=False)
    df["timestamp"] = pd.to_datetime(df["timestamp"])

    # Fast exact (station, timestamp) -> rainfall_mm lookup
    lookup = df.set_index(["station", "timestamp"])["rainfall_mm"]

    # Target: exact t + 1h at the same station
    ts_next_1h = df["timestamp"] + pd.Timedelta(hours=1)
    df[TARGET_COL] = df.set_index([df["station"], ts_next_1h]).index.map(lookup)

    # Exact past hourly offsets: t-1h .. t-5h (all strictly <= t, zero leakage)
    for h in range(1, 6):
        ts_lag = df["timestamp"] - pd.Timedelta(hours=h)
        df[f"_lag_{h}h"] = df.set_index([df["station"], ts_lag]).index.map(lookup)

    # Drop rows without an exact next-hour target
    n_before_target_filter = len(df)
    feat_df = df.dropna(subset=[TARGET_COL]).copy()
    feat_df = feat_df.sort_values(["timestamp", "station"]).reset_index(drop=True)
    n_with_target = len(feat_df)

    # Current & Lag features
    feat_df["rainfall_current"] = feat_df["rainfall_mm"]
    feat_df["rainfall_lag_1h"] = feat_df["_lag_1h"]
    feat_df["rainfall_lag_2h"] = feat_df["_lag_2h"]
    feat_df["rainfall_lag_3h"] = feat_df["_lag_3h"]

    feat_df["has_lag_1h"] = feat_df["rainfall_lag_1h"].notna().astype(int)
    feat_df["has_lag_2h"] = feat_df["rainfall_lag_2h"].notna().astype(int)
    feat_df["has_lag_3h"] = feat_df["rainfall_lag_3h"].notna().astype(int)

    feat_df["diff_1h"] = feat_df["rainfall_current"] - feat_df["rainfall_lag_1h"]

    # Rolling statistics over exact hourly grid <= t (never mixing irregular gaps)
    win3_cols = ["rainfall_current", "_lag_1h", "_lag_2h"]
    win6_cols = ["rainfall_current", "_lag_1h", "_lag_2h", "_lag_3h", "_lag_4h", "_lag_5h"]

    feat_df["rolling_mean_3h"] = feat_df[win3_cols].mean(axis=1, skipna=True)
    feat_df["rolling_max_3h"] = feat_df[win3_cols].max(axis=1, skipna=True)
    feat_df["rolling_std_3h"] = feat_df[win3_cols].std(axis=1, ddof=1, skipna=True).fillna(0.0)
    feat_df["rolling_obs_count_3h"] = feat_df[win3_cols].notna().sum(axis=1)

    feat_df["rolling_mean_6h"] = feat_df[win6_cols].mean(axis=1, skipna=True)
    feat_df["rolling_obs_count_6h"] = feat_df[win6_cols].notna().sum(axis=1)

    # Calendar / cyclical features from current timestamp t
    feat_df["hour"] = feat_df["timestamp"].dt.hour
    feat_df["day"] = feat_df["timestamp"].dt.day
    feat_df["month"] = feat_df["timestamp"].dt.month
    feat_df["dayofweek"] = feat_df["timestamp"].dt.dayofweek

    feat_df["hour_sin"] = np.sin(2.0 * np.pi * feat_df["hour"] / 24.0)
    feat_df["hour_cos"] = np.cos(2.0 * np.pi * feat_df["hour"] / 24.0)
    feat_df["month_sin"] = np.sin(2.0 * np.pi * (feat_df["month"] - 1) / 12.0)
    feat_df["month_cos"] = np.cos(2.0 * np.pi * (feat_df["month"] - 1) / 12.0)

    # Drop temporary internal lag columns (_lag_1h .. _lag_5h)
    feat_df = feat_df.drop(columns=[f"_lag_{h}h" for h in range(1, 6)])

    # Global chronological split keeping identical timestamps together
    train_cutoff, val_cutoff = find_timestamp_cutoffs(feat_df["timestamp"], 0.70, 0.15)
    train_df = feat_df.loc[feat_df["timestamp"] <= train_cutoff].copy()
    val_df = feat_df.loc[
        (feat_df["timestamp"] > train_cutoff) & (feat_df["timestamp"] <= val_cutoff)
    ].copy()
    test_df = feat_df.loc[feat_df["timestamp"] > val_cutoff].copy()

    # Verify zero timestamp overlap across splits
    assert train_df["timestamp"].max() < val_df["timestamp"].min()
    assert val_df["timestamp"].max() < test_df["timestamp"].min()

    # Save datasets
    feat_df.to_csv(PROCESSED_DIR / "rainfall_features_full.csv", index=False)
    train_df.to_csv(PROCESSED_DIR / "train.csv", index=False)
    val_df.to_csv(PROCESSED_DIR / "val.csv", index=False)
    test_df.to_csv(PROCESSED_DIR / "test.csv", index=False)

    def split_stats(sub: pd.DataFrame) -> dict:
        return {
            "rows": int(len(sub)),
            "pct_of_total": round(float(len(sub) / n_with_target * 100.0), 2),
            "min_ts": str(sub["timestamp"].min()),
            "max_ts": str(sub["timestamp"].max()),
            "unique_timestamps": int(sub["timestamp"].nunique()),
            "unique_stations": int(sub["station"].nunique()),
            "current_mean": round(float(sub["rainfall_current"].mean()), 3),
            "current_median": round(float(sub["rainfall_current"].median()), 3),
            "target_mean": round(float(sub[TARGET_COL].mean()), 3),
            "target_median": round(float(sub[TARGET_COL].median()), 3),
            "pct_current_gt50": round(float((sub["rainfall_current"] > 50.0).mean() * 100.0), 2),
            "pct_target_gt50": round(float((sub[TARGET_COL] > 50.0).mean() * 100.0), 2),
            "pct_has_lag_1h": round(float(sub["has_lag_1h"].mean() * 100.0), 2),
            "pct_has_lag_3h": round(float(sub["has_lag_3h"].mean() * 100.0), 2),
        }

    summary = {
        "modeling_base_rows": int(n_before_target_filter),
        "rows_with_exact_next_hour_target": int(n_with_target),
        "rows_dropped_no_next_hour_target": int(n_before_target_filter - n_with_target),
        "base_numeric_features": BASE_NUMERIC_FEATURES,
        "rolling_numeric_features": ROLLING_NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "target_col": TARGET_COL,
        "split_boundaries": {
            "train_max_cutoff": str(train_cutoff),
            "val_max_cutoff": str(val_cutoff),
        },
        "splits": {
            "train": split_stats(train_df),
            "val": split_stats(val_df),
            "test": split_stats(test_df),
        },
    }
    with open(METRICS_DIR / "05_feature_engineering_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=== PHASE 4 & 5: FEATURE ENGINEERING & CHRONOLOGICAL SPLIT ===")
    print(f"Modeling base rows: {n_before_target_filter:,}")
    print(f"Rows with exact t+1h target: {n_with_target:,} (dropped {n_before_target_filter - n_with_target:,} without t+1h)")
    for name in ("train", "val", "test"):
        s = summary["splits"][name]
        print(
            f"  {name.upper():5s}: {s['rows']:6,} rows ({s['pct_of_total']:5.2f}%) | "
            f"{s['min_ts']} -> {s['max_ts']} | target median={s['target_median']:.2f}, "
            f">50mm={s['pct_target_gt50']:.1f}%"
        )
    return train_df, val_df, test_df


if __name__ == "__main__":
    build_features()
