"""Phase 7: Chronological Hyperparameter Tuning & Validation Selection.

Uses 5-fold TimeSeriesSplit strictly on bayyaram_train.csv (no future leakage,
no test-set involvement). Compares tuned and untuned candidates + baselines on
bayyaram_val.csv and selects the best validation ML model per target mode ('abs'
and 'delta') plus an overall primary ML candidate.
"""

from __future__ import annotations

import importlib.util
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
from sklearn.linear_model import Ridge
from sklearn.model_selection import ParameterGrid, TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import MODELS_RD_DIR, PROCESSED_RD_DIR, RANDOM_SEED, REPORTS_RD_DIR, TARGET_COL, TARGET_DELTA_COL

_spec = importlib.util.spec_from_file_location("m06", Path(__file__).resolve().parent / "06_model_training.py")
_m06 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_m06)
calc_metrics = _m06.calc_metrics


def build_est(model_name: str, params: dict, feature_cols: list[str]) -> Pipeline:
    steps = []
    if model_name == "Ridge_Tuned":
        steps.append(("preprocessor", ColumnTransformer([("num", StandardScaler(), feature_cols)], remainder="drop")))
        est = Ridge(**params, random_state=RANDOM_SEED)
    elif model_name == "DecisionTree_Tuned":
        est = DecisionTreeRegressor(**params, random_state=RANDOM_SEED)
    elif model_name == "RandomForest_Tuned":
        est = RandomForestRegressor(**params, random_state=RANDOM_SEED, n_jobs=-1)
    elif model_name == "ExtraTrees_Tuned":
        est = ExtraTreesRegressor(**params, random_state=RANDOM_SEED, n_jobs=-1)
    elif model_name == "GradientBoosting_Tuned":
        est = GradientBoostingRegressor(**params, random_state=RANDOM_SEED)
    elif model_name == "HistGradientBoosting_Tuned":
        est = HistGradientBoostingRegressor(**params, random_state=RANDOM_SEED)
    else:
        raise ValueError(f"Unsupported tuned model: {model_name}")
    steps.append(("model", est))
    return Pipeline(steps)


def main() -> None:
    feat_meta = json.loads((REPORTS_RD_DIR / "04_feature_engineering_summary.json").read_text(encoding="utf-8"))
    feature_cols: list[str] = feat_meta["feature_columns"]

    train_df = pd.read_csv(PROCESSED_RD_DIR / "bayyaram_train.csv", low_memory=False)
    val_df = pd.read_csv(PROCESSED_RD_DIR / "bayyaram_val.csv", low_memory=False)
    untuned_df = pd.read_csv(REPORTS_RD_DIR / "06_untuned_validation_comparison.csv")

    X_tr, X_va = train_df[feature_cols], val_df[feature_cols]
    y_tr_abs, y_va_abs = train_df[TARGET_COL].to_numpy(), val_df[TARGET_COL].to_numpy()
    y_tr_delta = train_df[TARGET_DELTA_COL].to_numpy()
    q_tr_curr, q_va_curr = train_df["q_current"].to_numpy(), val_df["q_current"].to_numpy()

    param_grids = {
        "Ridge_Tuned": list(ParameterGrid({"alpha": [0.1, 1.0, 10.0, 100.0, 500.0]})),
        "DecisionTree_Tuned": list(ParameterGrid({"max_depth": [2, 3, 5, 8], "min_samples_leaf": [1, 3, 10]})),
        "RandomForest_Tuned": list(ParameterGrid({"n_estimators": [150], "max_depth": [3, 6, 10], "min_samples_leaf": [1, 3, 8], "max_features": [0.6, 1.0]})),
        "ExtraTrees_Tuned": list(ParameterGrid({"n_estimators": [150], "max_depth": [3, 6, 10], "min_samples_leaf": [1, 3, 8], "max_features": [0.6, 1.0]})),
        "GradientBoosting_Tuned": list(ParameterGrid({"n_estimators": [50, 100], "learning_rate": [0.03, 0.08], "max_depth": [2, 3], "min_samples_leaf": [2, 5]})),
        "HistGradientBoosting_Tuned": list(ParameterGrid({"max_iter": [50, 100], "learning_rate": [0.03, 0.08], "max_depth": [2, 4], "min_samples_leaf": [5, 15]})),
    }

    tscv = TimeSeriesSplit(n_splits=5)
    tuned_dir = MODELS_RD_DIR / "tuned"
    tuned_dir.mkdir(parents=True, exist_ok=True)

    selection_summary = {}
    for mode in ("abs", "delta"):
        mode_dir = tuned_dir / mode
        mode_dir.mkdir(parents=True, exist_ok=True)
        y_fit = y_tr_abs if mode == "abs" else y_tr_delta

        tuned_rows = []
        best_cv_configs = {}

        for m_name, grid in param_grids.items():
            best_score = np.inf
            best_params = None
            best_cv_rmse = np.inf

            for params in grid:
                fold_maes, fold_rmses = [], []
                for tr_idx, va_idx in tscv.split(X_tr):
                    pipe = build_est(m_name, params, feature_cols)
                    pipe.fit(X_tr.iloc[tr_idx], y_fit[tr_idx])
                    raw_p = pipe.predict(X_tr.iloc[va_idx])
                    pred_q = np.maximum(0.0, (q_tr_curr[va_idx] + raw_p) if mode == "delta" else raw_p)
                    m = calc_metrics(y_tr_abs[va_idx], pred_q)
                    fold_maes.append(m["mae"])
                    fold_rmses.append(m["rmse"])

                mean_mae = float(np.mean(fold_maes))
                mean_rmse = float(np.mean(fold_rmses))
                if mean_mae < best_score or (np.isclose(mean_mae, best_score) and mean_rmse < best_cv_rmse):
                    best_score = mean_mae
                    best_cv_rmse = mean_rmse
                    best_params = params

            # Refit best config on full training set
            final_pipe = build_est(m_name, best_params, feature_cols)
            final_pipe.fit(X_tr, y_fit)
            out_path = mode_dir / f"{m_name}.joblib"
            joblib.dump(final_pipe, out_path)

            raw_tr = final_pipe.predict(X_tr)
            raw_va = final_pipe.predict(X_va)
            pred_tr = np.maximum(0.0, (q_tr_curr + raw_tr) if mode == "delta" else raw_tr)
            pred_va = np.maximum(0.0, (q_va_curr + raw_va) if mode == "delta" else raw_va)

            tr_m = calc_metrics(y_tr_abs, pred_tr)
            va_m = calc_metrics(y_va_abs, pred_va)

            best_cv_configs[m_name] = {
                "params": best_params,
                "cv_mean_mae": best_score,
                "cv_mean_rmse": best_cv_rmse,
            }
            tuned_rows.append({
                "target_mode": mode,
                "model": m_name,
                "stage": "tuned",
                "train_mae": tr_m["mae"],
                "train_rmse": tr_m["rmse"],
                "train_r2": tr_m["r2"],
                "val_mae": va_m["mae"],
                "val_rmse": va_m["rmse"],
                "val_r2": va_m["r2"],
                "val_pos_mae": va_m["pos_only_mae"],
                "val_pos_mape_pct": va_m["pos_only_mape_pct"],
                "cv_mean_mae": best_score,
                "cv_mean_rmse": best_cv_rmse,
                "model_path": str(out_path),
            })

        # Combine baselines + untuned + tuned strictly on Validation MAE / RMSE
        u_sub = untuned_df[untuned_df["target_mode"] == mode].copy()
        u_sub["model_path"] = u_sub.apply(
            lambda r: str(MODELS_RD_DIR / "untuned" / mode / f"{r['model']}.joblib")
            if r["stage"] == "untuned" else "",
            axis=1,
        )
        all_comp = pd.concat([u_sub, pd.DataFrame(tuned_rows)], ignore_index=True)
        all_comp = all_comp.sort_values(["val_mae", "val_rmse"], ascending=[True, True]).reset_index(drop=True)
        all_comp.to_csv(REPORTS_RD_DIR / f"07_val_comparison_{mode}.csv", index=False)

        ml_only = all_comp[all_comp["stage"].isin(["untuned", "tuned"])].reset_index(drop=True)
        winner = ml_only.iloc[0]
        pers = all_comp[all_comp["model"] == "Persistence_Baseline"].iloc[0]

        selection_summary[mode] = {
            "target_mode": mode,
            "selected_ml_model": str(winner["model"]),
            "selected_stage": str(winner["stage"]),
            "selected_model_path": str(winner["model_path"]),
            "validation_metrics_selected_ml": {
                "val_mae": float(winner["val_mae"]),
                "val_rmse": float(winner["val_rmse"]),
                "val_r2": float(winner["val_r2"]),
                "val_pos_mae": float(winner["val_pos_mae"]),
                "val_pos_mape_pct": float(winner["val_pos_mape_pct"]),
            },
            "validation_metrics_persistence": {
                "val_mae": float(pers["val_mae"]),
                "val_rmse": float(pers["val_rmse"]),
                "val_r2": float(pers["r2"]) if "r2" in pers else float(pers["val_r2"]),
                "val_pos_mae": float(pers["val_pos_mae"]),
                "val_pos_mape_pct": float(pers["val_pos_mape_pct"]),
            },
            "best_cv_configs": best_cv_configs,
        }
        print(f"\n=== VALIDATION SELECTION ({mode.upper()}): {winner['model']} ({winner['stage']}) ===")
        print(all_comp[["model", "stage", "val_mae", "val_rmse", "val_r2", "val_pos_mae"]].to_string(index=False))

    # Select overall primary ML experiment strictly by Validation MAE / RMSE
    abs_m = selection_summary["abs"]["validation_metrics_selected_ml"]
    del_m = selection_summary["delta"]["validation_metrics_selected_ml"]
    primary_mode = "delta" if (del_m["val_mae"], del_m["val_rmse"]) <= (abs_m["val_mae"], abs_m["val_rmse"]) else "abs"
    selection_summary["primary_mode"] = primary_mode
    selection_summary["feature_columns"] = feature_cols

    with open(REPORTS_RD_DIR / "07_tuning_and_validation_summary.json", "w", encoding="utf-8") as f:
        json.dump(selection_summary, f, indent=2)

    print(f"\nOverall Validation-Selected Primary Mode: {primary_mode.upper()} -> {selection_summary[primary_mode]['selected_ml_model']}")


if __name__ == "__main__":
    main()
