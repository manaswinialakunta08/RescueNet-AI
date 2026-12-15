"""Phase 4 (Steps 2-4): Baseline and ML Model Training (_006 & _007).

Trains on Training data ONLY and compares on Validation data ONLY (Test is untouched):
- Persistence Baseline: Predicted WL(t+1) = wl_current (equivalently Zero-Change ΔWL = 0)
- 7 ML Regression Algorithms: LinearRegression, Ridge, DecisionTree, RandomForest,
  ExtraTrees, GradientBoosting, HistGradientBoosting

Strategies evaluated:
- Dataset _006:
  1) 006_all_clean_abs:  Train on all clean candidates (includes flag_lt_5m_regime), predict WL(t+1)
  2) 006_ge5m_abs:       Train on clean >=5m regime (~flag_lt_5m_regime & rolling_min_24h>=5), predict WL(t+1)
  3) 006_all_clean_delta: Train on all clean candidates, predict ΔWL = WL(t+1) - wl_current
  4) 006_ge5m_delta:     Train on clean >=5m regime, predict ΔWL = WL(t+1) - wl_current
- Dataset _007 (Poduttur Post-Nov 2022 clean candidates):
  1) 007_post_abs:       Predict WL(t+1)
  2) 007_post_delta:     Predict ΔWL = WL(t+1) - wl_current
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    ExtraTreesRegressor,
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler
from sklearn.tree import DecisionTreeRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import MODELS_WL_DIR, PROCESSED_WL_DIR, REPORTS_WL_DIR

RANDOM_SEED = 42
TARGET_COL = "Target_Next_Hour_Water_Level"

NUMERIC_FEATURES_006 = [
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
CATEGORICAL_FEATURES_006 = ["station"]

# For single-station _007 (Poduttur), exclude constant station/coords/mean_sea_level
NUMERIC_FEATURES_007 = [
    c for c in NUMERIC_FEATURES_006 if c not in ("latitude", "longitude", "mean_sea_level")
]
CATEGORICAL_FEATURES_007: list[str] = []


def calc_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mse = float(mean_squared_error(y_true, y_pred))
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def make_preprocessor(num_cols: list[str], cat_cols: list[str], scale: bool, for_hist: bool) -> ColumnTransformer:
    num_pipe = StandardScaler() if scale else "passthrough"
    if not cat_cols:
        return ColumnTransformer([("num", num_pipe, num_cols)])
    cat_pipe = (
        OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
        if for_hist
        else OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    )
    return ColumnTransformer([
        ("num", num_pipe, num_cols),
        ("cat", cat_pipe, cat_cols),
    ])


def build_models(num_cols: list[str], cat_cols: list[str]) -> dict[str, Pipeline]:
    hist_cat_idx = [len(num_cols) + i for i in range(len(cat_cols))] if cat_cols else None
    return {
        "LinearRegression": Pipeline([
            ("prep", make_preprocessor(num_cols, cat_cols, scale=True, for_hist=False)),
            ("model", LinearRegression()),
        ]),
        "Ridge": Pipeline([
            ("prep", make_preprocessor(num_cols, cat_cols, scale=True, for_hist=False)),
            ("model", Ridge(alpha=1.0, random_state=RANDOM_SEED)),
        ]),
        "DecisionTree": Pipeline([
            ("prep", make_preprocessor(num_cols, cat_cols, scale=False, for_hist=False)),
            ("model", DecisionTreeRegressor(max_depth=12, min_samples_leaf=15, random_state=RANDOM_SEED)),
        ]),
        "RandomForest": Pipeline([
            ("prep", make_preprocessor(num_cols, cat_cols, scale=False, for_hist=False)),
            ("model", RandomForestRegressor(
                n_estimators=100, max_depth=14, min_samples_leaf=10, n_jobs=-1, random_state=RANDOM_SEED
            )),
        ]),
        "ExtraTrees": Pipeline([
            ("prep", make_preprocessor(num_cols, cat_cols, scale=False, for_hist=False)),
            ("model", ExtraTreesRegressor(
                n_estimators=100, max_depth=14, min_samples_leaf=10, n_jobs=-1, random_state=RANDOM_SEED
            )),
        ]),
        "GradientBoosting": Pipeline([
            ("prep", make_preprocessor(num_cols, cat_cols, scale=False, for_hist=False)),
            ("model", GradientBoostingRegressor(
                n_estimators=100, max_depth=4, learning_rate=0.05, subsample=0.8, random_state=RANDOM_SEED
            )),
        ]),
        "HistGradientBoosting": Pipeline([
            ("prep", make_preprocessor(num_cols, cat_cols, scale=False, for_hist=True)),
            ("model", HistGradientBoostingRegressor(
                max_iter=150, max_depth=6, learning_rate=0.05, random_state=RANDOM_SEED,
                categorical_features=hist_cat_idx,
            )),
        ]),
    }


def run_strategy(
    dataset_tag: str,
    strategy_name: str,
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    num_cols: list[str],
    cat_cols: list[str],
    target_mode: str,
) -> list[dict]:
    """Train baseline + 7 models on train_df and score reconstructed WL(t+1) on val_df."""
    feat_cols = num_cols + cat_cols
    X_tr = train_df[feat_cols]
    X_va = val_df[feat_cols]

    y_tr_abs = train_df[TARGET_COL].to_numpy()
    y_va_abs = val_df[TARGET_COL].to_numpy()

    curr_tr = train_df["wl_current"].to_numpy()
    curr_va = val_df["wl_current"].to_numpy()

    y_tr_fit = (y_tr_abs - curr_tr) if target_mode == "delta" else y_tr_abs

    # Persistence Baseline (equivalently Zero-Change baseline in delta mode)
    pers_tr_m = calc_metrics(y_tr_abs, curr_tr)
    pers_va_m = calc_metrics(y_va_abs, curr_va)

    records = [{
        "dataset": dataset_tag,
        "strategy": strategy_name,
        "target_mode": target_mode,
        "model": "Persistence_Baseline",
        "train_n": int(len(train_df)),
        "val_n": int(len(val_df)),
        **{f"train_{k}": v for k, v in pers_tr_m.items()},
        **{f"val_{k}": v for k, v in pers_va_m.items()},
    }]

    strat_dir = MODELS_WL_DIR / "untuned" / strategy_name
    strat_dir.mkdir(parents=True, exist_ok=True)

    for mname, pipe in build_models(num_cols, cat_cols).items():
        pipe.fit(X_tr, y_tr_fit)
        raw_tr_pred = pipe.predict(X_tr)
        raw_va_pred = pipe.predict(X_va)

        recon_tr_pred = (curr_tr + raw_tr_pred) if target_mode == "delta" else raw_tr_pred
        recon_va_pred = (curr_va + raw_va_pred) if target_mode == "delta" else raw_va_pred

        tr_m = calc_metrics(y_tr_abs, recon_tr_pred)
        va_m = calc_metrics(y_va_abs, recon_va_pred)

        # Also log direct delta metrics when target_mode == 'delta'
        if target_mode == "delta":
            delta_true_va = y_va_abs - curr_va
            delta_r2_va = float(r2_score(delta_true_va, raw_va_pred))
        else:
            delta_r2_va = np.nan

        joblib.dump(pipe, strat_dir / f"{mname}.joblib")
        records.append({
            "dataset": dataset_tag,
            "strategy": strategy_name,
            "target_mode": target_mode,
            "model": mname,
            "train_n": int(len(train_df)),
            "val_n": int(len(val_df)),
            **{f"train_{k}": v for k, v in tr_m.items()},
            **{f"val_{k}": v for k, v in va_m.items()},
            "val_delta_r2": delta_r2_va,
        })

    return records


def main() -> None:
    # Load _006 Train and Val ONLY (never touch Test!)
    tr6_raw = pd.read_csv(PROCESSED_WL_DIR / "rwl_006_train.csv", low_memory=False)
    va6_raw = pd.read_csv(PROCESSED_WL_DIR / "rwl_006_val.csv", low_memory=False)

    tr6_clean = tr6_raw.loc[tr6_raw["is_clean_modeling_candidate"]].copy()
    va6_clean = va6_raw.loc[va6_raw["is_clean_modeling_candidate"]].copy()
    tr6_ge5 = tr6_clean.loc[
        (~tr6_clean["flag_lt_5m_regime"]) & (tr6_clean["wl_rolling_min_24h"] >= 5.0)
    ].copy()

    # Load _007 Post-Nov 2022 Train and Val ONLY
    tr7_raw = pd.read_csv(PROCESSED_WL_DIR / "rwl_007_post_nov2022_train.csv", low_memory=False)
    va7_raw = pd.read_csv(PROCESSED_WL_DIR / "rwl_007_post_nov2022_val.csv", low_memory=False)
    tr7_clean = tr7_raw.loc[tr7_raw["is_clean_modeling_candidate"]].copy()
    va7_clean = va7_raw.loc[va7_raw["is_clean_modeling_candidate"]].copy()

    all_records = []
    all_records.extend(run_strategy("006", "006_all_clean_abs", tr6_clean, va6_clean, NUMERIC_FEATURES_006, CATEGORICAL_FEATURES_006, "absolute"))
    all_records.extend(run_strategy("006", "006_ge5m_abs", tr6_ge5, va6_clean, NUMERIC_FEATURES_006, CATEGORICAL_FEATURES_006, "absolute"))
    all_records.extend(run_strategy("006", "006_all_clean_delta", tr6_clean, va6_clean, NUMERIC_FEATURES_006, CATEGORICAL_FEATURES_006, "delta"))
    all_records.extend(run_strategy("006", "006_ge5m_delta", tr6_ge5, va6_clean, NUMERIC_FEATURES_006, CATEGORICAL_FEATURES_006, "delta"))

    all_records.extend(run_strategy("007", "007_post_abs", tr7_clean, va7_clean, NUMERIC_FEATURES_007, CATEGORICAL_FEATURES_007, "absolute"))
    all_records.extend(run_strategy("007", "007_post_delta", tr7_clean, va7_clean, NUMERIC_FEATURES_007, CATEGORICAL_FEATURES_007, "delta"))

    res_df = pd.DataFrame(all_records)
    res_df.to_csv(REPORTS_WL_DIR / "17_untuned_validation_comparison.csv", index=False)

    print("=== _006 VALIDATION RESULTS (SORTED BY VAL MAE) ===")
    s6 = res_df[res_df["dataset"] == "006"].sort_values("val_mae")
    print(s6[["strategy", "model", "train_n", "val_mae", "val_rmse", "val_r2"]].head(15).to_string(index=False))

    print("\n=== _007 VALIDATION RESULTS (SORTED BY VAL MAE) ===")
    s7 = res_df[res_df["dataset"] == "007"].sort_values("val_mae")
    print(s7[["strategy", "model", "train_n", "val_mae", "val_rmse", "val_r2"]].to_string(index=False))


if __name__ == "__main__":
    main()
