"""Stage 4 (Dataset 5): Chronological Daily District IMD Rainfall Forecasting Evaluation.

Assesses whether daily district-mean IMD rainfall (24h ending 08:30 IST) can be
forecast next-day from strictly causal lagged/rolling/spatial features across all 33
verified Telangana districts.

Methodology:
  - Strictly causal features: current & lagged district rainfall (1d, 2d, 3d, 7d),
    causal 3d/7d/14d/30d rolling stats, state-wide spatial mean/max on <= t, and
    cyclical calendar features.
  - Chronological split keeping all 33 districts sharing each date together:
      Train (~70% earliest years), Val (~15% next), Test (~15% final, incl. 2025).
  - Benchmarks Persistence, Train-Climatology Monthly Mean, and Zero baselines against
    Ridge, RandomForest, ExtraTrees, and HistGradientBoosting (5-fold TimeSeriesSplit CV
    on Training data only -> Validation selection -> single untouched Test evaluation).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import ParameterGrid, TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[2]
from config import MODELS_IMD_DIR, PROCESSED_IMD_DIR as PROC_IMD_DIR, REPORTS_IMD_DIR
FIGURES_IMD_DIR = REPORTS_IMD_DIR / "figures"
RANDOM_SEED = 42
TARGET_COL = "Target_Next_Day_Rainfall_mm"


def calc_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mse = float(mean_squared_error(y_true, y_pred))
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def build_features(dist_daily: pd.DataFrame) -> tuple[pd.DataFrame, list[str], list[str], list[str]]:
    df = dist_daily.copy()
    df["obs_date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["district", "obs_date"]).reset_index(drop=True)

    # State-wide daily spatial context on date t ONLY (causal)
    state_ctx = (
        df.groupby("obs_date", as_index=False)
        .agg(
            state_mean_mm=("rainfall_mean_mm", "mean"),
            state_max_mm=("rainfall_max_mm", "max"),
            districts_rain_ge10mm=("rainfall_mean_mm", lambda s: int((s >= 10.0).sum())),
        )
    )
    df = df.merge(state_ctx, on="obs_date", how="left")

    # Exact calendar lookup per district (no cross-district or cross-gap lag leaks)
    g = df.groupby("district")
    df["rain_current_mm"] = df["rainfall_mean_mm"]
    df["rain_max_cell_mm"] = df["rainfall_max_mm"]
    for lag in (1, 2, 3, 7):
        df[f"rain_lag_{lag}d"] = g["rainfall_mean_mm"].shift(lag)
    df[TARGET_COL] = g["rainfall_mean_mm"].shift(-1)

    for win in (3, 7, 14, 30):
        df[f"rain_roll_mean_{win}d"] = g["rainfall_mean_mm"].transform(lambda s: s.rolling(win, min_periods=win).mean())
        df[f"rain_roll_max_{win}d"] = g["rainfall_mean_mm"].transform(lambda s: s.rolling(win, min_periods=win).max())
        df[f"rain_roll_std_{win}d"] = g["rainfall_mean_mm"].transform(lambda s: s.rolling(win, min_periods=win).std(ddof=1)).fillna(0.0)

    df["rain_diff_1d"] = df["rain_current_mm"] - df["rain_lag_1d"]
    df["state_diff_1d"] = df.groupby("district")["state_mean_mm"].diff(1)

    df["month"] = df["obs_date"].dt.month
    df["dayofyear"] = df["obs_date"].dt.dayofyear
    df["doy_sin"] = np.sin(2.0 * np.pi * df["dayofyear"] / 365.25)
    df["doy_cos"] = np.cos(2.0 * np.pi * df["dayofyear"] / 365.25)
    df["month_sin"] = np.sin(2.0 * np.pi * (df["month"] - 1) / 12.0)
    df["month_cos"] = np.cos(2.0 * np.pi * (df["month"] - 1) / 12.0)
    df["is_sw_monsoon_jun_sep"] = df["month"].isin([6, 7, 8, 9]).astype(int)

    # Filter strictly where all 30d history + exact t+1 day exist
    next_gap = g["obs_date"].shift(-1).sub(df["obs_date"]).dt.days
    prev30_gap = df["obs_date"].sub(g["obs_date"].shift(29)).dt.days
    df = df[(next_gap == 1) & (prev30_gap == 29)].copy().reset_index(drop=True)

    num_cols = [
        "rain_current_mm",
        "rain_max_cell_mm",
        "rain_lag_1d",
        "rain_lag_2d",
        "rain_lag_3d",
        "rain_lag_7d",
        "rain_diff_1d",
        "state_mean_mm",
        "state_max_mm",
        "state_diff_1d",
        "districts_rain_ge10mm",
        "rain_roll_mean_3d",
        "rain_roll_max_3d",
        "rain_roll_std_3d",
        "rain_roll_mean_7d",
        "rain_roll_max_7d",
        "rain_roll_std_7d",
        "rain_roll_mean_14d",
        "rain_roll_max_14d",
        "rain_roll_std_14d",
        "rain_roll_mean_30d",
        "rain_roll_max_30d",
        "rain_roll_std_30d",
        "month",
        "dayofyear",
        "doy_sin",
        "doy_cos",
        "month_sin",
        "month_cos",
        "is_sw_monsoon_jun_sep",
    ]
    cat_cols = ["district"]
    feat_cols = num_cols + cat_cols
    assert np.all(np.isfinite(df[num_cols + [TARGET_COL]].to_numpy(dtype=float)))
    return df.sort_values(["obs_date", "district"]).reset_index(drop=True), feat_cols, num_cols, cat_cols


def make_timestamp_cv(dates: pd.Series, n_splits: int = 5) -> list[tuple[np.ndarray, np.ndarray]]:
    u_dates = np.sort(dates.unique())
    tscv = TimeSeriesSplit(n_splits=n_splits)
    d_vals = dates.to_numpy()
    return [
        (np.where(np.isin(d_vals, u_dates[tr]))[0], np.where(np.isin(d_vals, u_dates[va]))[0])
        for tr, va in tscv.split(u_dates)
    ]


def main() -> None:
    dist_daily = pd.read_csv(PROC_IMD_DIR / "imd_telangana_district_daily.csv")
    df, feat_cols, num_cols, cat_cols = build_features(dist_daily)
    df.to_csv(PROC_IMD_DIR / "imd_telangana_district_features.csv", index=False)

    # Global chronological split by unique dates (~70% / ~15% / ~15%)
    u_dates = np.sort(df["obs_date"].unique())
    n_d = len(u_dates)
    tr_end = u_dates[int(0.70 * n_d)]
    va_end = u_dates[int(0.85 * n_d)]

    train_df = df[df["obs_date"] <= tr_end].copy().reset_index(drop=True)
    val_df = df[(df["obs_date"] > tr_end) & (df["obs_date"] <= va_end)].copy().reset_index(drop=True)
    test_df = df[df["obs_date"] > va_end].copy().reset_index(drop=True)

    assert train_df["obs_date"].max() < val_df["obs_date"].min()
    assert val_df["obs_date"].max() < test_df["obs_date"].min()

    train_df.to_csv(PROC_IMD_DIR / "imd_train.csv", index=False)
    val_df.to_csv(PROC_IMD_DIR / "imd_val.csv", index=False)
    test_df.to_csv(PROC_IMD_DIR / "imd_test.csv", index=False)

    X_tr, y_tr = train_df[feat_cols], train_df[TARGET_COL].to_numpy()
    X_va, y_va = val_df[feat_cols], val_df[TARGET_COL].to_numpy()
    X_te, y_te = test_df[feat_cols], test_df[TARGET_COL].to_numpy()

    # Baselines (computed strictly using Train climatology)
    train_df["next_month"] = (train_df["obs_date"] + pd.Timedelta(days=1)).dt.month
    val_df["next_month"] = (val_df["obs_date"] + pd.Timedelta(days=1)).dt.month
    test_df["next_month"] = (test_df["obs_date"] + pd.Timedelta(days=1)).dt.month
    clim_map = train_df.groupby(["district", "next_month"])[TARGET_COL].mean().to_dict()

    def clim_pred(dframe: pd.DataFrame) -> np.ndarray:
        return np.array([clim_map.get((r.district, r.next_month), 0.0) for r in dframe.itertuples(index=False)], dtype=float)

    baselines = {
        "Persistence_Baseline": (train_df["rain_current_mm"].to_numpy(), val_df["rain_current_mm"].to_numpy(), test_df["rain_current_mm"].to_numpy()),
        "Climatology_MonthMean_Baseline": (clim_pred(train_df), clim_pred(val_df), clim_pred(test_df)),
        "Zero_Baseline": (np.zeros_like(y_tr), np.zeros_like(y_va), np.zeros_like(y_te)),
    }

    prep_lin = ColumnTransformer([("num", StandardScaler(), num_cols), ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols)])
    prep_tree = ColumnTransformer([("num", "passthrough", num_cols), ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols)])
    prep_hist = ColumnTransformer([("num", "passthrough", num_cols), ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), cat_cols)])

    cv_folds = make_timestamp_cv(train_df["obs_date"], n_splits=5)

    # Candidate specs with concise chronological CV grids
    specs = [
        ("Ridge_Tuned", prep_lin, Ridge, {"alpha": [10.0, 100.0, 500.0], "random_state": [RANDOM_SEED]}),
        ("ExtraTrees_Tuned", prep_tree, ExtraTreesRegressor, {"n_estimators": [60], "max_depth": [8, 12], "min_samples_leaf": [15, 30], "max_features": [0.6], "random_state": [RANDOM_SEED], "n_jobs": [-1]}),
        ("RandomForest_Tuned", prep_tree, RandomForestRegressor, {"n_estimators": [60], "max_depth": [8, 12], "min_samples_leaf": [15, 30], "max_features": [0.6], "random_state": [RANDOM_SEED], "n_jobs": [-1]}),
        ("HistGradientBoosting_Tuned", prep_hist, HistGradientBoostingRegressor, {"max_iter": [120, 200], "learning_rate": [0.03, 0.06], "max_depth": [4, 6], "min_samples_leaf": [30], "l2_regularization": [1.0], "random_state": [RANDOM_SEED]}),
    ]

    val_rows = []
    for b_name, (p_tr, p_va, _) in baselines.items():
        val_rows.append({
            "model": b_name,
            "stage": "baseline",
            **{f"train_{k}": v for k, v in calc_metrics(y_tr, p_tr).items()},
            **{f"val_{k}": v for k, v in calc_metrics(y_va, p_va).items()},
            "cv_mean_rmse": np.nan,
        })

    tuned_pipes = {}
    best_configs = {}
    for m_name, prep, cls, grid in specs:
        best_rmse = np.inf
        best_params = None
        for params in ParameterGrid(grid):
            fold_rmses = []
            for tr_i, va_i in cv_folds:
                pipe = Pipeline([("prep", prep), ("model", cls(**params))])
                pipe.fit(X_tr.iloc[tr_i], y_tr[tr_i])
                p = np.maximum(0.0, pipe.predict(X_tr.iloc[va_i]))
                fold_rmses.append(calc_metrics(y_tr[va_i], p)["rmse"])
            m_rmse = float(np.mean(fold_rmses))
            if m_rmse < best_rmse:
                best_rmse = m_rmse
                best_params = params

        refit_params = dict(best_params)
        if "n_estimators" in refit_params:
            refit_params["n_estimators"] = 120
        final_pipe = Pipeline([("prep", prep), ("model", cls(**refit_params))])
        final_pipe.fit(X_tr, y_tr)
        tuned_pipes[m_name] = final_pipe
        best_configs[m_name] = {"params": refit_params, "cv_mean_rmse": best_rmse}

        p_tr = np.maximum(0.0, final_pipe.predict(X_tr))
        p_va = np.maximum(0.0, final_pipe.predict(X_va))
        val_rows.append({
            "model": m_name,
            "stage": "tuned",
            **{f"train_{k}": v for k, v in calc_metrics(y_tr, p_tr).items()},
            **{f"val_{k}": v for k, v in calc_metrics(y_va, p_va).items()},
            "cv_mean_rmse": best_rmse,
        })

    val_comp = pd.DataFrame(val_rows).sort_values("val_rmse").reset_index(drop=True)
    val_comp.to_csv(REPORTS_IMD_DIR / "04_imd_validation_comparison.csv", index=False)

    # Validation-only ML selection (never touch Test for selection!)
    ml_only = val_comp[val_comp["stage"] == "tuned"].sort_values("val_rmse").reset_index(drop=True)
    selected_name = str(ml_only.iloc[0]["model"])
    selected_pipe = tuned_pipes[selected_name]

    # Single untouched Test evaluation of Baselines + Validation-selected ML
    p_te_ml = np.maximum(0.0, selected_pipe.predict(X_te))
    test_rows = []
    for b_name, (_, _, p_te_b) in baselines.items():
        test_rows.append({"model": b_name, "test_n": int(len(y_te)), **calc_metrics(y_te, p_te_b)})
    test_rows.append({"model": selected_name, "test_n": int(len(y_te)), **calc_metrics(y_te, p_te_ml)})
    test_df_res = pd.DataFrame(test_rows).sort_values("rmse").reset_index(drop=True)
    test_df_res.to_csv(REPORTS_IMD_DIR / "04_imd_final_test_evaluation.csv", index=False)

    # Export model artifacts
    MODELS_IMD_DIR.mkdir(parents=True, exist_ok=True)
    best_model_path = MODELS_IMD_DIR / "best_imd_model.joblib"
    joblib.dump(selected_pipe, best_model_path)
    reloaded = joblib.load(best_model_path)
    repro_diff = float(np.max(np.abs(p_te_ml - np.maximum(0.0, reloaded.predict(X_te)))))
    assert repro_diff < 1e-12

    with open(MODELS_IMD_DIR / "feature_columns.json", "w", encoding="utf-8") as f:
        json.dump({"feature_columns_in_order": feat_cols, "numeric_features": num_cols, "categorical_features": cat_cols}, f, indent=2)

    pers_te_m = calc_metrics(y_te, baselines["Persistence_Baseline"][2])
    clim_te_m = calc_metrics(y_te, baselines["Climatology_MonthMean_Baseline"][2])
    ml_te_m = calc_metrics(y_te, p_te_ml)

    meta = {
        "dataset": "IMD 0.25-deg Daily Gridded Rainfall (Telangana 33 Districts)",
        "selected_ml_model": selected_name,
        "best_cv_config": best_configs[selected_name],
        "target_column": TARGET_COL,
        "target_unit": "mm/day (24h ending 08:30 IST)",
        "known_districts": sorted(train_df["district"].unique().tolist()),
        "splits": {
            "train": {"n": int(len(train_df)), "start": str(train_df["obs_date"].min().date()), "end": str(train_df["obs_date"].max().date())},
            "val": {"n": int(len(val_df)), "start": str(val_df["obs_date"].min().date()), "end": str(val_df["obs_date"].max().date())},
            "test": {"n": int(len(test_df)), "start": str(test_df["obs_date"].min().date()), "end": str(test_df["obs_date"].max().date())},
        },
        "validation_comparison": val_comp[["model", "stage", "val_mae", "val_rmse", "val_r2"]].to_dict(orient="records"),
        "test_metrics_selected_ml": ml_te_m,
        "test_metrics_persistence": pers_te_m,
        "test_metrics_climatology": clim_te_m,
        "ml_beats_persistence_test_rmse": bool(ml_te_m["rmse"] < pers_te_m["rmse"]),
        "ml_beats_persistence_test_mae": bool(ml_te_m["mae"] < pers_te_m["mae"]),
        "ml_beats_climatology_test_rmse": bool(ml_te_m["rmse"] < clim_te_m["rmse"]),
        "reproducibility_max_diff": repro_diff,
        "scope_disclaimer": "Forecasts next-day district-mean meteorological rainfall (mm/day) ONLY. Does NOT predict flood events.",
    }
    with open(MODELS_IMD_DIR / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    # Fig 3: IMD Test Model Comparison
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = np.arange(len(test_df_res))
    ax.bar(x - 0.18, test_df_res["mae"], width=0.35, color="#dd6b20", label="Test MAE (mm)")
    ax.bar(x + 0.18, test_df_res["rmse"], width=0.35, color="#2b6cb0", label="Test RMSE (mm)")
    ax.set_xticks(x)
    ax.set_xticklabels(test_df_res["model"], rotation=15, fontsize=8)
    ax.set_ylabel("Error (mm/day)")
    ax.set_title("IMD Next-Day District Rainfall Forecast: Untouched Test Performance")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES_IMD_DIR / "03_imd_test_model_comparison.png", dpi=150)
    plt.close(fig)

    print("=== IMD FORECASTING & EVALUATION COMPLETE ===")
    print("Splits:", json.dumps(meta["splits"], indent=2))
    print("\nValidation Comparison:\n", val_comp[["model", "stage", "val_mae", "val_rmse", "val_r2"]].to_string(index=False))
    print("\nUntouched Test Results:\n", test_df_res.to_string(index=False))


if __name__ == "__main__":
    main()
