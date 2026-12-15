"""Phase 4 & 5: Chronological Hyperparameter Tuning & Validation-Only Selection.

Tunes promising models using 5-fold timestamp-grouped TimeSeriesSplit CV on
Training data ONLY for:
- Dataset 006 Absolute-Level Experiment (006_ge5m_abs, compatible >=5m regime)
- Dataset 006 Water-Level-Change Experiment (006_all_clean_delta, ΔWL)
- Dataset 007 Poduttur Post-Nov 2022 Water-Level-Change Experiment (007_post_delta)
- Dataset 007 Poduttur Post-Nov 2022 Absolute-Level Experiment (007_post_abs)

Selects the best ML model for EACH experiment strictly on Validation performance
(MAE primary, RMSE secondary) without inspecting Test data.
"""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import ParameterGrid, TimeSeriesSplit
from sklearn.pipeline import Pipeline

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import MODELS_WL_DIR, PROCESSED_WL_DIR, REPORTS_WL_DIR

mod17 = importlib.import_module("17_model_training")

RANDOM_SEED = mod17.RANDOM_SEED
TARGET_COL = mod17.TARGET_COL
NUMERIC_FEATURES_006 = mod17.NUMERIC_FEATURES_006
CATEGORICAL_FEATURES_006 = mod17.CATEGORICAL_FEATURES_006
NUMERIC_FEATURES_007 = mod17.NUMERIC_FEATURES_007
CATEGORICAL_FEATURES_007 = mod17.CATEGORICAL_FEATURES_007
calc_metrics = mod17.calc_metrics
make_preprocessor = mod17.make_preprocessor


def make_timestamp_cv_folds(timestamps: pd.Series, n_splits: int = 5) -> list[tuple[np.ndarray, np.ndarray]]:
    """Chronological TimeSeriesSplit folds grouped by exact timestamp."""
    unique_ts = np.sort(timestamps.unique())
    tscv = TimeSeriesSplit(n_splits=n_splits)
    ts_vals = timestamps.to_numpy()
    folds = []
    for tr_ts_idx, va_ts_idx in tscv.split(unique_ts):
        tr_ts = unique_ts[tr_ts_idx]
        va_ts = unique_ts[va_ts_idx]
        folds.append((np.where(np.isin(ts_vals, tr_ts))[0], np.where(np.isin(ts_vals, va_ts))[0]))
    return folds


def cv_tune_model(
    model_label: str,
    pipeline_builder,
    param_grid: list[dict],
    X_train: pd.DataFrame,
    y_train_fit: np.ndarray,
    y_train_abs: np.ndarray,
    curr_train: np.ndarray,
    target_mode: str,
    cv_folds: list[tuple[np.ndarray, np.ndarray]],
    final_refit_override: dict | None = None,
) -> tuple[Pipeline, dict, list[dict]]:
    """Tune hyperparameters on chronological Training CV folds minimizing mean CV MAE."""
    trials = []
    best_mae = float("inf")
    best_params = None

    for params in param_grid:
        maes, rmses = [], []
        for tr_idx, va_idx in cv_folds:
            pipe = pipeline_builder(params)
            pipe.fit(X_train.iloc[tr_idx], y_train_fit[tr_idx])
            raw_pred = pipe.predict(X_train.iloc[va_idx])
            recon = (curr_train[va_idx] + raw_pred) if target_mode == "delta" else raw_pred
            m = calc_metrics(y_train_abs[va_idx], recon)
            maes.append(m["mae"])
            rmses.append(m["rmse"])
        mean_mae = float(np.mean(maes))
        mean_rmse = float(np.mean(rmses))
        trials.append({
            "model": model_label,
            "params": params,
            "cv_mean_mae": mean_mae,
            "cv_mean_rmse": mean_rmse,
        })
        if mean_mae < best_mae:
            best_mae = mean_mae
            best_params = params

    refit_params = dict(best_params)
    if final_refit_override:
        refit_params.update(final_refit_override)
    best_pipe = pipeline_builder(refit_params)
    best_pipe.fit(X_train, y_train_fit)
    best_rec = [t for t in trials if t["params"] == best_params][0]
    best_rec["final_refit_params"] = refit_params
    return best_pipe, best_rec, trials


def tune_experiment(
    exp_key: str,
    dataset_tag: str,
    strategy_name: str,
    target_mode: str,
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    num_cols: list[str],
    cat_cols: list[str],
    untuned_val_df: pd.DataFrame,
) -> dict:
    feat_cols = num_cols + cat_cols
    X_tr = train_df[feat_cols]
    X_va = val_df[feat_cols]
    y_tr_abs = train_df[TARGET_COL].to_numpy()
    y_va_abs = val_df[TARGET_COL].to_numpy()
    curr_tr = train_df["wl_current"].to_numpy()
    curr_va = val_df["wl_current"].to_numpy()
    y_tr_fit = (y_tr_abs - curr_tr) if target_mode == "delta" else y_tr_abs

    cv_folds = make_timestamp_cv_folds(pd.to_datetime(train_df["timestamp"]), n_splits=5)
    hist_cat_idx = [len(num_cols) + i for i in range(len(cat_cols))] if cat_cols else None

    all_trials = []
    tuned_rows = []
    tuned_dir = MODELS_WL_DIR / "tuned" / strategy_name
    tuned_dir.mkdir(parents=True, exist_ok=True)

    # 1. Ridge
    ridge_grid = list(ParameterGrid({"alpha": [0.1, 1.0, 10.0, 100.0, 500.0]}))
    ridge_pipe, ridge_best, ridge_trials = cv_tune_model(
        "Ridge_Tuned",
        lambda p: Pipeline([
            ("prep", make_preprocessor(num_cols, cat_cols, scale=True, for_hist=False)),
            ("model", Ridge(alpha=p["alpha"], random_state=RANDOM_SEED)),
        ]),
        ridge_grid, X_tr, y_tr_fit, y_tr_abs, curr_tr, target_mode, cv_folds,
    )
    all_trials.extend(ridge_trials)
    print(f"[{exp_key}] Tuned Ridge best CV MAE={ridge_best['cv_mean_mae']:.4f}", flush=True)

    # 2. HistGradientBoosting
    hgb_grid = list(ParameterGrid({
        "max_iter": [150, 250],
        "max_depth": [4, 6],
        "learning_rate": [0.03, 0.05],
        "min_samples_leaf": [30],
        "l2_regularization": [1.0],
    }))
    hgb_pipe, hgb_best, hgb_trials = cv_tune_model(
        "HistGradientBoosting_Tuned",
        lambda p: Pipeline([
            ("prep", make_preprocessor(num_cols, cat_cols, scale=False, for_hist=True)),
            ("model", HistGradientBoostingRegressor(
                random_state=RANDOM_SEED, categorical_features=hist_cat_idx, **p
            )),
        ]),
        hgb_grid, X_tr, y_tr_fit, y_tr_abs, curr_tr, target_mode, cv_folds,
    )
    all_trials.extend(hgb_trials)
    print(f"[{exp_key}] Tuned HistGradientBoosting best CV MAE={hgb_best['cv_mean_mae']:.4f}", flush=True)

    # 3. RandomForest
    n_cv_trees = 35 if len(X_tr) > 50000 else 60
    rf_grid = list(ParameterGrid({
        "n_estimators": [n_cv_trees],
        "max_depth": [10, 14],
        "min_samples_leaf": [10, 30],
        "max_features": [0.6],
    }))
    rf_pipe, rf_best, rf_trials = cv_tune_model(
        "RandomForest_Tuned",
        lambda p: Pipeline([
            ("prep", make_preprocessor(num_cols, cat_cols, scale=False, for_hist=False)),
            ("model", RandomForestRegressor(n_jobs=-1, random_state=RANDOM_SEED, **p)),
        ]),
        rf_grid, X_tr, y_tr_fit, y_tr_abs, curr_tr, target_mode, cv_folds,
        final_refit_override={"n_estimators": 100},
    )
    all_trials.extend(rf_trials)
    print(f"[{exp_key}] Tuned RandomForest best CV MAE={rf_best['cv_mean_mae']:.4f}", flush=True)

    # 4. ExtraTrees
    et_grid = list(ParameterGrid({
        "n_estimators": [n_cv_trees],
        "max_depth": [10, 14],
        "min_samples_leaf": [10, 30],
        "max_features": [0.6],
    }))
    et_pipe, et_best, et_trials = cv_tune_model(
        "ExtraTrees_Tuned",
        lambda p: Pipeline([
            ("prep", make_preprocessor(num_cols, cat_cols, scale=False, for_hist=False)),
            ("model", ExtraTreesRegressor(n_jobs=-1, random_state=RANDOM_SEED, **p)),
        ]),
        et_grid, X_tr, y_tr_fit, y_tr_abs, curr_tr, target_mode, cv_folds,
        final_refit_override={"n_estimators": 100},
    )
    all_trials.extend(et_trials)
    print(f"[{exp_key}] Tuned ExtraTrees best CV MAE={et_best['cv_mean_mae']:.4f}", flush=True)

    tuned_pipes = {
        "Ridge_Tuned": (ridge_pipe, ridge_best),
        "HistGradientBoosting_Tuned": (hgb_pipe, hgb_best),
        "RandomForest_Tuned": (rf_pipe, rf_best),
        "ExtraTrees_Tuned": (et_pipe, et_best),
    }

    for tname, (tpipe, tbest) in tuned_pipes.items():
        raw_tr = tpipe.predict(X_tr)
        raw_va = tpipe.predict(X_va)
        rec_tr = (curr_tr + raw_tr) if target_mode == "delta" else raw_tr
        rec_va = (curr_va + raw_va) if target_mode == "delta" else raw_va
        tr_m = calc_metrics(y_tr_abs, rec_tr)
        va_m = calc_metrics(y_va_abs, rec_va)

        joblib.dump(tpipe, tuned_dir / f"{tname}.joblib")
        tuned_rows.append({
            "dataset": dataset_tag,
            "strategy": strategy_name,
            "target_mode": target_mode,
            "model": tname,
            "stage": "tuned",
            "cv_mean_mae": tbest["cv_mean_mae"],
            "cv_mean_rmse": tbest["cv_mean_rmse"],
            **{f"train_{k}": v for k, v in tr_m.items()},
            **{f"val_{k}": v for k, v in va_m.items()},
        })

    base_and_untuned = untuned_val_df.loc[untuned_val_df["strategy"] == strategy_name].copy()
    base_and_untuned["stage"] = np.where(base_and_untuned["model"] == "Persistence_Baseline", "baseline", "untuned")
    combined = pd.concat([base_and_untuned, pd.DataFrame(tuned_rows)], ignore_index=True)
    combined = combined.sort_values(["val_mae", "val_rmse"]).reset_index(drop=True)
    combined.to_csv(REPORTS_WL_DIR / f"18_val_comparison_{exp_key}.csv", index=False)

    ml_only = combined[combined["model"] != "Persistence_Baseline"].sort_values(["val_mae", "val_rmse"])
    selected_name = str(ml_only.iloc[0]["model"])
    selected_row = ml_only.iloc[0].to_dict()
    pers_row = combined[combined["model"] == "Persistence_Baseline"].iloc[0].to_dict()

    selected_path = (
        tuned_dir / f"{selected_name}.joblib"
        if selected_name.endswith("_Tuned")
        else MODELS_WL_DIR / "untuned" / strategy_name / f"{selected_name}.joblib"
    )

    return {
        "experiment_key": exp_key,
        "dataset_tag": dataset_tag,
        "selected_strategy": strategy_name,
        "target_mode": target_mode,
        "selected_ml_model": selected_name,
        "selected_model_path": str(selected_path),
        "numeric_features": num_cols,
        "categorical_features": cat_cols,
        "feature_cols": feat_cols,
        "validation_metrics_persistence": {
            "val_mae": float(pers_row["val_mae"]),
            "val_rmse": float(pers_row["val_rmse"]),
            "val_r2": float(pers_row["val_r2"]),
        },
        "validation_metrics_selected_ml": {
            "val_mae": float(selected_row["val_mae"]),
            "val_rmse": float(selected_row["val_rmse"]),
            "val_r2": float(selected_row["val_r2"]),
        },
        "best_cv_configs": {k: v[1] for k, v in tuned_pipes.items()},
        "all_cv_trials": all_trials,
    }


def main() -> None:
    untuned_df = pd.read_csv(REPORTS_WL_DIR / "17_untuned_validation_comparison.csv", dtype={"dataset": str})

    tr6_raw = pd.read_csv(PROCESSED_WL_DIR / "rwl_006_train.csv", low_memory=False)
    va6_raw = pd.read_csv(PROCESSED_WL_DIR / "rwl_006_val.csv", low_memory=False)
    tr6_clean = tr6_raw.loc[tr6_raw["is_clean_modeling_candidate"]].copy()
    va6_clean = va6_raw.loc[va6_raw["is_clean_modeling_candidate"]].copy()
    tr6_ge5 = tr6_clean.loc[(~tr6_clean["flag_lt_5m_regime"]) & (tr6_clean["wl_rolling_min_24h"] >= 5.0)].copy()

    tr7_raw = pd.read_csv(PROCESSED_WL_DIR / "rwl_007_post_nov2022_train.csv", low_memory=False)
    va7_raw = pd.read_csv(PROCESSED_WL_DIR / "rwl_007_post_nov2022_val.csv", low_memory=False)
    tr7_clean = tr7_raw.loc[tr7_raw["is_clean_modeling_candidate"]].copy()
    va7_clean = va7_raw.loc[va7_raw["is_clean_modeling_candidate"]].copy()

    # Tune BOTH 006 approaches (compatible >=5m absolute & all-clean delta) + BOTH 007 approaches
    exp_006_abs = tune_experiment(
        "006_abs", "006", "006_ge5m_abs", "absolute",
        tr6_ge5, va6_clean, NUMERIC_FEATURES_006, CATEGORICAL_FEATURES_006, untuned_df,
    )
    exp_006_delta = tune_experiment(
        "006_delta", "006", "006_all_clean_delta", "delta",
        tr6_clean, va6_clean, NUMERIC_FEATURES_006, CATEGORICAL_FEATURES_006, untuned_df,
    )
    exp_007_abs = tune_experiment(
        "007_abs", "007", "007_post_abs", "absolute",
        tr7_clean, va7_clean, NUMERIC_FEATURES_007, CATEGORICAL_FEATURES_007, untuned_df,
    )
    exp_007_delta = tune_experiment(
        "007_delta", "007", "007_post_delta", "delta",
        tr7_clean, va7_clean, NUMERIC_FEATURES_007, CATEGORICAL_FEATURES_007, untuned_df,
    )

    # Also copy primary per-dataset validation comparisons for backward compatibility
    pd.read_csv(REPORTS_WL_DIR / "18_val_comparison_006_delta.csv").to_csv(
        REPORTS_WL_DIR / "18_val_comparison_006.csv", index=False
    )
    pd.read_csv(REPORTS_WL_DIR / "18_val_comparison_007_delta.csv").to_csv(
        REPORTS_WL_DIR / "18_val_comparison_007.csv", index=False
    )

    # Select overall best approach per dataset strictly from Validation MAE
    best_006 = (
        exp_006_delta
        if exp_006_delta["validation_metrics_selected_ml"]["val_mae"] <= exp_006_abs["validation_metrics_selected_ml"]["val_mae"]
        else exp_006_abs
    )
    best_007 = (
        exp_007_delta
        if exp_007_delta["validation_metrics_selected_ml"]["val_mae"] <= exp_007_abs["validation_metrics_selected_ml"]["val_mae"]
        else exp_007_abs
    )

    summary = {
        "experiments": {
            "006_abs": exp_006_abs,
            "006_delta": exp_006_delta,
            "007_abs": exp_007_abs,
            "007_delta": exp_007_delta,
        },
        "006": best_006,
        "007": best_007,
    }
    with open(REPORTS_WL_DIR / "18_tuning_and_selection_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    for ek in ("006_abs", "006_delta", "007_abs", "007_delta"):
        df_c = pd.read_csv(REPORTS_WL_DIR / f"18_val_comparison_{ek}.csv")
        e = summary["experiments"][ek]
        print(f"\n=== VALIDATION COMPARISON: {ek} (Selected: {e['selected_ml_model']}) ===")
        print(df_c[["model", "stage", "val_mae", "val_rmse", "val_r2"]].head(8).to_string(index=False))


if __name__ == "__main__":
    main()
