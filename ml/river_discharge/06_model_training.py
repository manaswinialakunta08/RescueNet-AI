"""Phase 6: Baseline & Untuned ML Model Training (BAYYARAM Daily Discharge).

Implements:
  - Persistence Baseline: Q_hat(t+1) = Q(t)
  - Seasonal Naive Baseline: Q_hat(t+1) = Train-only mean discharge for month(t+1)
  - Zero Baseline: Q_hat(t+1) = 0.0
and all 7 regression families (LinearRegression, Ridge, DecisionTree, RandomForest,
ExtraTrees, GradientBoosting, HistGradientBoosting) under BOTH:
  - Absolute target mode ('abs'): predict Q(t+1) directly
  - Daily change target mode ('delta'): predict ΔQ = Q(t+1) - Q(t) -> Q_hat = max(0, Q(t) + ΔQ)
Trained strictly on bayyaram_train.csv and evaluated on bayyaram_val.csv only.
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
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import MODELS_RD_DIR, PROCESSED_RD_DIR, RANDOM_SEED, REPORTS_RD_DIR, TARGET_COL, TARGET_DELTA_COL


def calc_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mse = float(mean_squared_error(y_true, y_pred))
    pos = y_true > 0.0
    mape_pos = float(np.mean(np.abs((y_true[pos] - y_pred[pos]) / y_true[pos])) * 100.0) if np.any(pos) else np.nan
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": float(r2_score(y_true, y_pred)),
        "pos_only_mae": float(mean_absolute_error(y_true[pos], y_pred[pos])) if np.any(pos) else np.nan,
        "pos_only_mape_pct": mape_pos,
    }


def make_pipeline(model_name: str, feature_cols: list[str]) -> Pipeline:
    needs_scaling = model_name in {"LinearRegression", "Ridge"}
    steps = []
    if needs_scaling:
        pre = ColumnTransformer([("num", StandardScaler(), feature_cols)], remainder="drop")
        steps.append(("preprocessor", pre))

    if model_name == "LinearRegression":
        est = LinearRegression()
    elif model_name == "Ridge":
        est = Ridge(alpha=1.0, random_state=RANDOM_SEED)
    elif model_name == "DecisionTree":
        est = DecisionTreeRegressor(random_state=RANDOM_SEED)
    elif model_name == "RandomForest":
        est = RandomForestRegressor(n_estimators=200, random_state=RANDOM_SEED, n_jobs=-1)
    elif model_name == "ExtraTrees":
        est = ExtraTreesRegressor(n_estimators=200, random_state=RANDOM_SEED, n_jobs=-1)
    elif model_name == "GradientBoosting":
        est = GradientBoostingRegressor(random_state=RANDOM_SEED)
    elif model_name == "HistGradientBoosting":
        est = HistGradientBoostingRegressor(random_state=RANDOM_SEED)
    else:
        raise ValueError(f"Unknown model_name: {model_name}")

    steps.append(("model", est))
    return Pipeline(steps)


def main() -> None:
    feat_meta = json.loads((REPORTS_RD_DIR / "04_feature_engineering_summary.json").read_text(encoding="utf-8"))
    feature_cols: list[str] = feat_meta["feature_columns"]

    train_df = pd.read_csv(PROCESSED_RD_DIR / "bayyaram_train.csv", low_memory=False)
    val_df = pd.read_csv(PROCESSED_RD_DIR / "bayyaram_val.csv", low_memory=False)
    for d in (train_df, val_df):
        d["obs_date"] = pd.to_datetime(d["obs_date"])
        d["next_month"] = (d["obs_date"] + pd.Timedelta(days=1)).dt.month

    X_tr, X_va = train_df[feature_cols], val_df[feature_cols]
    y_tr_abs, y_va_abs = train_df[TARGET_COL].to_numpy(), val_df[TARGET_COL].to_numpy()
    y_tr_delta = train_df[TARGET_DELTA_COL].to_numpy()
    q_tr_curr, q_va_curr = train_df["q_current"].to_numpy(), val_df["q_current"].to_numpy()

    # Train-only Seasonal Monthly Mean map for target date month(t+1)
    train_monthly_means = train_df.groupby("next_month")[TARGET_COL].mean().to_dict()

    untuned_dir = MODELS_RD_DIR / "untuned"
    untuned_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    # Baselines (identical level predictions across both modes)
    for mode in ("abs", "delta"):
        baselines = [
            ("Persistence_Baseline", q_tr_curr, q_va_curr),
            (
                "Seasonal_MonthMean_Baseline",
                train_df["next_month"].map(train_monthly_means).fillna(0.0).to_numpy(),
                val_df["next_month"].map(train_monthly_means).fillna(0.0).to_numpy(),
            ),
            ("Zero_Baseline", np.zeros_like(y_tr_abs), np.zeros_like(y_va_abs)),
        ]
        for b_name, p_tr, p_va in baselines:
            tr_m = calc_metrics(y_tr_abs, p_tr)
            va_m = calc_metrics(y_va_abs, p_va)
            rows.append({
                "target_mode": mode,
                "model": b_name,
                "stage": "baseline",
                "train_mae": tr_m["mae"],
                "train_rmse": tr_m["rmse"],
                "train_r2": tr_m["r2"],
                "val_mae": va_m["mae"],
                "val_rmse": va_m["rmse"],
                "val_r2": va_m["r2"],
                "val_pos_mae": va_m["pos_only_mae"],
                "val_pos_mape_pct": va_m["pos_only_mape_pct"],
            })

    model_names = [
        "LinearRegression",
        "Ridge",
        "DecisionTree",
        "RandomForest",
        "ExtraTrees",
        "GradientBoosting",
        "HistGradientBoosting",
    ]
    for mode in ("abs", "delta"):
        mode_dir = untuned_dir / mode
        mode_dir.mkdir(parents=True, exist_ok=True)
        y_fit = y_tr_abs if mode == "abs" else y_tr_delta

        for m_name in model_names:
            pipe = make_pipeline(m_name, feature_cols)
            pipe.fit(X_tr, y_fit)
            joblib.dump(pipe, mode_dir / f"{m_name}.joblib")

            raw_tr = pipe.predict(X_tr)
            raw_va = pipe.predict(X_va)
            # Enforce physical non-negativity Q >= 0 m3/s
            pred_tr = np.maximum(0.0, (q_tr_curr + raw_tr) if mode == "delta" else raw_tr)
            pred_va = np.maximum(0.0, (q_va_curr + raw_va) if mode == "delta" else raw_va)

            tr_m = calc_metrics(y_tr_abs, pred_tr)
            va_m = calc_metrics(y_va_abs, pred_va)
            rows.append({
                "target_mode": mode,
                "model": m_name,
                "stage": "untuned",
                "train_mae": tr_m["mae"],
                "train_rmse": tr_m["rmse"],
                "train_r2": tr_m["r2"],
                "val_mae": va_m["mae"],
                "val_rmse": va_m["rmse"],
                "val_r2": va_m["r2"],
                "val_pos_mae": va_m["pos_only_mae"],
                "val_pos_mape_pct": va_m["pos_only_mape_pct"],
            })

    comp_df = pd.DataFrame(rows).sort_values(["target_mode", "val_mae", "val_rmse"])
    comp_df.to_csv(REPORTS_RD_DIR / "06_untuned_validation_comparison.csv", index=False)

    print("=== PHASE 6 UNTUNED VALIDATION COMPARISON COMPLETE ===")
    print(comp_df.to_string(index=False))


if __name__ == "__main__":
    main()
