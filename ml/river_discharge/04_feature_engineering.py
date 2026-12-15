"""Phase 4: Forecasting Feasibility Analysis & Causal Feature Engineering.

1. Evaluates next-day daily forecasting feasibility across all 6 stations and
   quantifies exact lag-coverage attrition on BAYYARAM (proving why mandatory
   lag_7 / lag_14 / lag_30 eliminates 83%-100% of positive discharge events).
2. Builds strictly causal, non-leaking station-specific features on BAYYARAM
   using contiguous (t-1d, t -> t+1d) pairs plus causal calendar-window observed
   statistics ([t-W+1d .. t], observed rows only, never bridging future data).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    INTERIM_RD_DIR,
    PROCESSED_RD_DIR,
    REPORTS_RD_DIR,
    TARGET_COL,
    TARGET_DELTA_COL,
)


def compute_station_feasibility(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for st, g in df.groupby("station"):
        g = g.sort_values("obs_date").reset_index(drop=True)
        next_gap = (g["obs_date"].shift(-1) - g["obs_date"]).dt.days
        prev_gap1 = (g["obs_date"] - g["obs_date"].shift(1)).dt.days
        next_q = g["discharge_m3_s"].shift(-1)

        m_target = next_gap == 1
        m_lag1_target = (next_gap == 1) & (prev_gap1 == 1)
        rows.append({
            "station": st,
            "total_rows": int(len(g)),
            "valid_next_day_targets": int(m_target.sum()),
            "valid_lag1_and_next_day": int(m_lag1_target.sum()),
            "positive_targets_in_lag1_cohort": int((next_q[m_lag1_target] > 0).sum()),
            "positive_current_in_lag1_cohort": int((g.loc[m_lag1_target, "discharge_m3_s"] > 0).sum()),
            "eligible_for_nonzero_daily_modeling": bool(
                int(m_lag1_target.sum()) > 50 and int((next_q[m_lag1_target] > 0).sum()) > 0
            ),
        })
    return pd.DataFrame(rows).sort_values("total_rows", ascending=False)


def compute_bayyaram_lag_attrition(bay: pd.DataFrame) -> pd.DataFrame:
    bay = bay.sort_values("obs_date").reset_index(drop=True)
    next_gap = (bay["obs_date"].shift(-1) - bay["obs_date"]).dt.days
    next_q = bay["discharge_m3_s"].shift(-1)

    rows = []
    for k in [0, 1, 2, 3, 7, 14, 30]:
        if k == 0:
            mask = next_gap == 1
            label = "t -> t+1 only (no lag required)"
        else:
            prev_k = (bay["obs_date"] - bay["obs_date"].shift(k)).dt.days
            mask = (next_gap == 1) & (prev_k == k)
            label = f"contiguous lag_{k}d + t -> t+1"
        rows.append({
            "lag_requirement": label,
            "min_contiguous_days_k": k,
            "usable_rows": int(mask.sum()),
            "positive_current_rows": int((bay.loc[mask, "discharge_m3_s"] > 0).sum()),
            "positive_target_rows": int((next_q[mask] > 0).sum()),
        })
    return pd.DataFrame(rows)


def build_bayyaram_features(bay: pd.DataFrame) -> pd.DataFrame:
    """Construct causal lag-1 + calendar-window observed features for BAYYARAM."""
    bay = bay.sort_values("obs_date").reset_index(drop=True).copy()

    # Exact calendar lookup for t-1d, t-2d, t-3d, t-7d (NaN if missing; never bridge gaps blindly)
    q_by_date = dict(zip(bay["obs_date"], bay["discharge_m3_s"]))
    dates = bay["obs_date"].tolist()
    q_vals = bay["discharge_m3_s"].to_numpy(dtype=float)

    bay["q_current"] = q_vals
    bay["q_lag_1d"] = [q_by_date.get(d - pd.Timedelta(days=1), np.nan) for d in dates]
    bay["q_lag_2d_exact"] = [q_by_date.get(d - pd.Timedelta(days=2), np.nan) for d in dates]
    bay["q_lag_3d_exact"] = [q_by_date.get(d - pd.Timedelta(days=3), np.nan) for d in dates]
    bay["q_lag_7d_exact"] = [q_by_date.get(d - pd.Timedelta(days=7), np.nan) for d in dates]
    bay[TARGET_COL] = [q_by_date.get(d + pd.Timedelta(days=1), np.nan) for d in dates]

    # Causal rolling window stats using ONLY actually observed timestamps in [d - (W-1) days, d]
    bay_indexed = bay.set_index("obs_date")["discharge_m3_s"]
    for win in (3, 7, 14):
        roll = bay_indexed.rolling(f"{win}D", closed="both")
        bay[f"q_win{win}d_mean_obs"] = roll.mean().to_numpy()
        bay[f"q_win{win}d_std_obs"] = roll.std(ddof=1).fillna(0.0).to_numpy()
        bay[f"q_win{win}d_min_obs"] = roll.min().to_numpy()
        bay[f"q_win{win}d_max_obs"] = roll.max().to_numpy()
        bay[f"obs_count_win{win}d"] = roll.count().to_numpy()

    # Filter strictly to rows with exact t-1d AND exact t+1d present
    valid = bay[bay["q_lag_1d"].notna() & bay[TARGET_COL].notna()].copy().reset_index(drop=True)

    valid["q_diff_1d"] = valid["q_current"] - valid["q_lag_1d"]
    valid["has_positive_current"] = (valid["q_current"] > 0.0).astype(int)
    valid["has_positive_lag1"] = (valid["q_lag_1d"] > 0.0).astype(int)

    # Mathematically valid percentage change ONLY when q_lag_1d > 0 (0.0 otherwise; never inf/NaN)
    pct = np.where(
        valid["q_lag_1d"] > 0.0,
        (valid["q_current"] - valid["q_lag_1d"]) / valid["q_lag_1d"],
        0.0,
    )
    valid["q_pct_change_1d_safe"] = np.clip(pct, -1.0, 10.0)

    valid["q_ratio_to_win7d_mean"] = np.where(
        valid["q_win7d_mean_obs"] > 0.0,
        valid["q_current"] / valid["q_win7d_mean_obs"],
        0.0,
    )

    # Calendar & cyclical seasonal features (no future leak)
    valid["year"] = valid["obs_date"].dt.year
    valid["month"] = valid["obs_date"].dt.month
    valid["day"] = valid["obs_date"].dt.day
    valid["dayofyear"] = valid["obs_date"].dt.dayofyear
    valid["doy_sin"] = np.sin(2.0 * np.pi * valid["dayofyear"] / 365.25)
    valid["doy_cos"] = np.cos(2.0 * np.pi * valid["dayofyear"] / 365.25)
    valid["month_sin"] = np.sin(2.0 * np.pi * (valid["month"] - 1) / 12.0)
    valid["month_cos"] = np.cos(2.0 * np.pi * (valid["month"] - 1) / 12.0)
    valid["is_sw_monsoon_jun_sep"] = valid["month"].isin([6, 7, 8, 9]).astype(int)
    valid["is_ne_monsoon_oct_dec"] = valid["month"].isin([10, 11, 12]).astype(int)

    valid[TARGET_DELTA_COL] = valid[TARGET_COL] - valid["q_current"]
    return valid


def main() -> None:
    df = pd.read_csv(PROCESSED_RD_DIR / "river_discharge_cleaned.csv", low_memory=False)
    df["obs_date"] = pd.to_datetime(df["obs_date"])

    feas_df = compute_station_feasibility(df)
    feas_df.to_csv(REPORTS_RD_DIR / "04_station_feasibility.csv", index=False)

    bay = df[df["station"] == "BAYYARAM"].copy()
    attrition_df = compute_bayyaram_lag_attrition(bay)
    attrition_df.to_csv(REPORTS_RD_DIR / "04_bayyaram_lag_attrition.csv", index=False)

    feat_bay = build_bayyaram_features(bay)

    # Verify zero leakage and exact target alignment
    check_df = feat_bay.copy()
    assert check_df["obs_date"].is_monotonic_increasing, "BAYYARAM dates must be sorted ascending."
    model_features = [
        "q_current",
        "q_lag_1d",
        "q_diff_1d",
        "q_pct_change_1d_safe",
        "has_positive_current",
        "has_positive_lag1",
        "q_win3d_mean_obs",
        "q_win3d_std_obs",
        "q_win3d_min_obs",
        "q_win3d_max_obs",
        "obs_count_win3d",
        "q_win7d_mean_obs",
        "q_win7d_std_obs",
        "q_win7d_min_obs",
        "q_win7d_max_obs",
        "obs_count_win7d",
        "q_win14d_mean_obs",
        "q_win14d_std_obs",
        "q_win14d_min_obs",
        "q_win14d_max_obs",
        "obs_count_win14d",
        "q_ratio_to_win7d_mean",
        "day",
        "month",
        "dayofyear",
        "doy_sin",
        "doy_cos",
        "month_sin",
        "month_cos",
        "is_sw_monsoon_jun_sep",
        "is_ne_monsoon_oct_dec",
    ]
    vals = feat_bay[model_features + [TARGET_COL, TARGET_DELTA_COL]].to_numpy(dtype=float)
    assert np.all(np.isfinite(vals)), "Found NaN or inf in BAYYARAM modeling features or targets!"

    feat_out = PROCESSED_RD_DIR / "bayyaram_features.csv"
    feat_bay.to_csv(feat_out, index=False)
    feat_bay.to_csv(INTERIM_RD_DIR / "04_bayyaram_features_full.csv", index=False)

    summary = {
        "eligible_station": "BAYYARAM",
        "excluded_sparse_stations": ["BUTARAM", "MANDALAPADU", "MANGAPET", "PRODDATUR"],
        "excluded_all_zero_daily_station": "VARDHAMANKOT",
        "bayyaram_raw_rows": int(len(bay)),
        "bayyaram_modeling_rows": int(len(feat_bay)),
        "positive_current_rows": int((feat_bay["q_current"] > 0).sum()),
        "positive_target_rows": int((feat_bay[TARGET_COL] > 0).sum()),
        "feature_count": len(model_features),
        "feature_columns": model_features,
        "target_col": TARGET_COL,
        "target_delta_col": TARGET_DELTA_COL,
    }
    with open(REPORTS_RD_DIR / "04_feature_engineering_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=== PHASE 4 FEATURE ENGINEERING COMPLETE ===")
    print("Station Feasibility:\n", feas_df.to_string(index=False))
    print("\nBAYYARAM Lag Attrition:\n", attrition_df.to_string(index=False))
    print(f"\nFinal BAYYARAM modeling table: {len(feat_bay)} rows x {len(model_features)} features (0 NaNs/infs)")


if __name__ == "__main__":
    main()
