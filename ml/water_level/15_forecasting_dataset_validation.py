"""Phase 3 (Step 4): Independent Validation of Water-Level Forecasting Datasets.

Independently checks rwl_006_forecasting_features.csv and rwl_007_forecasting_features.csv
against rwl_{tag}_processed.csv to verify:
- Zero future leakage in lags and rolling statistics
- Zero cross-station lagging
- Zero cross-gap lagging (exact 1h contiguous grid)
- Target equals exact observation 1 hour ahead at the same station
- Zero missing values in all modeling features and target
- Preservation of all quality and regime flags
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import PROCESSED_WL_DIR, REPORTS_WL_DIR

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
TARGET_COL = "Target_Next_Hour_Water_Level"


def validate_forecasting_dataset(tag: str) -> dict:
    proc = pd.read_csv(PROCESSED_WL_DIR / f"rwl_{tag}_processed.csv", low_memory=False)
    proc["timestamp"] = pd.to_datetime(proc["timestamp"])
    feat = pd.read_csv(PROCESSED_WL_DIR / f"rwl_{tag}_forecasting_features.csv", low_memory=False)
    feat["timestamp"] = pd.to_datetime(feat["timestamp"])

    # 1. Zero NaNs in all features + target
    missing_counts = {c: int(feat[c].isna().sum()) for c in FEATURE_COLS + [TARGET_COL] if feat[c].isna().sum() > 0}
    assert len(missing_counts) == 0, f"Missing values in features for {tag}: {missing_counts}"

    # 2. Exact timestamp lookup verification against processed file
    lookup = proc.set_index(["station", "timestamp"])["water_level_m"]

    target_expected = feat.set_index([feat["station"], feat["timestamp"] + pd.Timedelta(hours=1)]).index.map(lookup)
    target_max_err = float(np.max(np.abs(feat[TARGET_COL].to_numpy() - target_expected.to_numpy())))
    assert target_max_err < 1e-12, f"Target mismatch for {tag}: {target_max_err}"

    lag_max_errs = {}
    for k in (1, 2, 3, 6, 12, 24):
        lag_expected = feat.set_index([feat["station"], feat["timestamp"] - pd.Timedelta(hours=k)]).index.map(lookup)
        assert lag_expected.isna().sum() == 0, f"Cross-gap lag_{k}h detected in {tag}!"
        err = float(np.max(np.abs(feat[f"wl_lag_{k}h"].to_numpy() - lag_expected.to_numpy())))
        assert err < 1e-12, f"Lag {k}h mismatch for {tag}: {err}"
        lag_max_errs[f"lag_{k}h"] = err

    # 3. Verify rolling_mean_6h & rolling_mean_24h on 200 random rows directly from exact past timestamps <= t
    rng = np.random.default_rng(42)
    sample_idx = rng.choice(len(feat), size=min(200, len(feat)), replace=False)
    max_roll6_err = 0.0
    max_roll24_err = 0.0
    for i in sample_idx:
        st = feat.loc[i, "station"]
        ts = feat.loc[i, "timestamp"]
        vals24 = [lookup.loc[(st, ts - pd.Timedelta(hours=h))] for h in range(24)]
        vals6 = vals24[:6]
        max_roll6_err = max(max_roll6_err, abs(float(feat.loc[i, "wl_rolling_mean_6h"]) - float(np.mean(vals6))))
        max_roll24_err = max(max_roll24_err, abs(float(feat.loc[i, "wl_rolling_mean_24h"]) - float(np.mean(vals24))))
    assert max_roll6_err < 1e-10 and max_roll24_err < 1e-10, "Rolling calculation mismatch!"

    # 4. Verify quality flags preserved
    required_flags = [
        "flag_flatline_ge_24h",
        "flag_flatline_ge_168h",
        "flag_lt_5m_regime",
        "flag_window_24h_has_flatline_ge24h",
        "flag_window_24h_has_jump_gt10m",
        "is_clean_regime_candidate",
        "is_clean_modeling_candidate",
    ]
    if tag == "007":
        required_flags.extend(["value_regime_band", "flag_post_nov2022_period"])
    for fl in required_flags:
        assert fl in feat.columns, f"Missing required flag {fl} in {tag}!"

    return {
        "dataset_tag": tag,
        "rows": int(len(feat)),
        "unique_stations": int(feat["station"].nunique()),
        "date_range": [str(feat["timestamp"].min()), str(feat["timestamp"].max())],
        "zero_nans_in_all_features_and_target": True,
        "target_exact_1h_max_error": target_max_err,
        "lags_exact_max_error": lag_max_errs,
        "rolling_6h_sample_max_error": max_roll6_err,
        "rolling_24h_sample_max_error": max_roll24_err,
        "required_flags_preserved": required_flags,
        "all_validation_checks_passed": True,
    }


def main() -> None:
    v6 = validate_forecasting_dataset("006")
    v7 = validate_forecasting_dataset("007")
    out = {"006": v6, "007": v7}
    with open(REPORTS_WL_DIR / "15_forecasting_dataset_validation.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    for tag, v in [("006", v6), ("007", v7)]:
        print(f"\n=== FORECASTING DATASET VALIDATION PASSED: {tag} ===")
        print(f"Rows: {v['rows']:,} | Stations: {v['unique_stations']} | Date range: {v['date_range']}")
        print(f"Max errors -> target_1h={v['target_exact_1h_max_error']:.2e}, "
              f"roll6={v['rolling_6h_sample_max_error']:.2e}, roll24={v['rolling_24h_sample_max_error']:.2e}")


if __name__ == "__main__":
    main()
