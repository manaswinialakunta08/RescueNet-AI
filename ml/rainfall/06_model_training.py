"""Phase 6 & 8: Model Training, Rolling-Feature Ablation, and Time-Series Tuning.

Trains and validates:
1. Persistence baseline (Prediction = rainfall_current)
2. Linear Regression
3. Ridge Regression
4. Decision Tree Regressor
5. Random Forest Regressor
6. Extra Trees Regressor
7. Gradient Boosting Regressor
8. HistGradientBoostingRegressor

Includes:
- Rolling-feature ablation study on the Validation split
- Timestamp-grouped chronological TimeSeriesSplit CV on Training data only
- Hyperparameter tuning for promising models without touching the Test split
- Serialization of trained candidate models & metadata for Phase 7 evaluation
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
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import ParameterGrid, TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler
from sklearn.tree import DecisionTreeRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import METRICS_DIR, MODELS_DIR, PROCESSED_DIR, RANDOM_SEED, TARGET_COL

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


def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Compute MAE, MSE, RMSE, and R2 score."""
    mse = float(mean_squared_error(y_true, y_pred))
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def make_timestamp_cv_splits(timestamps: pd.Series, n_splits: int = 5) -> list[tuple[np.ndarray, np.ndarray]]:
    """Create chronological TimeSeriesSplit folds grouped by exact timestamp."""
    unique_ts = np.sort(timestamps.unique())
    tscv = TimeSeriesSplit(n_splits=n_splits)
    ts_vals = timestamps.to_numpy()
    folds = []
    for train_ts_idx, val_ts_idx in tscv.split(unique_ts):
        tr_ts = unique_ts[train_ts_idx]
        va_ts = unique_ts[val_ts_idx]
        tr_mask = np.isin(ts_vals, tr_ts)
        va_mask = np.isin(ts_vals, va_ts)
        folds.append((np.where(tr_mask)[0], np.where(va_mask)[0]))
    return folds


def build_standard_preprocessor(numeric_cols: list[str], categorical_cols: list[str], scale_numeric: bool) -> ColumnTransformer:
    """Build ColumnTransformer fit strictly on training data."""
    num_steps = [("imputer", SimpleImputer(strategy="median"))]
    if scale_numeric:
        num_steps.append(("scaler", StandardScaler()))
    num_pipe = Pipeline(num_steps)
    cat_pipe = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    return ColumnTransformer(
        transformers=[
            ("num", num_pipe, numeric_cols),
            ("cat", cat_pipe, categorical_cols),
        ]
    )


def build_hist_preprocessor(numeric_cols: list[str], categorical_cols: list[str]) -> ColumnTransformer:
    """Build ColumnTransformer preserving native NaNs for HistGradientBoostingRegressor."""
    cat_pipe = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    return ColumnTransformer(
        transformers=[
            ("num", "passthrough", numeric_cols),
            ("cat", cat_pipe, categorical_cols),
        ]
    )


def make_model_pipelines(numeric_cols: list[str], categorical_cols: list[str]) -> dict[str, Pipeline]:
    """Instantiate untuned candidate regression pipelines."""
    return {
        "LinearRegression": Pipeline([
            ("prep", build_standard_preprocessor(numeric_cols, categorical_cols, scale_numeric=True)),
            ("model", LinearRegression()),
        ]),
        "Ridge": Pipeline([
            ("prep", build_standard_preprocessor(numeric_cols, categorical_cols, scale_numeric=True)),
            ("model", Ridge(alpha=1.0, random_state=RANDOM_SEED)),
        ]),
        "DecisionTree": Pipeline([
            ("prep", build_standard_preprocessor(numeric_cols, categorical_cols, scale_numeric=False)),
            ("model", DecisionTreeRegressor(max_depth=10, min_samples_leaf=15, random_state=RANDOM_SEED)),
        ]),
        "RandomForest": Pipeline([
            ("prep", build_standard_preprocessor(numeric_cols, categorical_cols, scale_numeric=False)),
            ("model", RandomForestRegressor(
                n_estimators=150, max_depth=14, min_samples_leaf=10, n_jobs=-1, random_state=RANDOM_SEED
            )),
        ]),
        "ExtraTrees": Pipeline([
            ("prep", build_standard_preprocessor(numeric_cols, categorical_cols, scale_numeric=False)),
            ("model", ExtraTreesRegressor(
                n_estimators=150, max_depth=14, min_samples_leaf=10, n_jobs=-1, random_state=RANDOM_SEED
            )),
        ]),
        "GradientBoosting": Pipeline([
            ("prep", build_standard_preprocessor(numeric_cols, categorical_cols, scale_numeric=False)),
            ("model", GradientBoostingRegressor(
                n_estimators=150, max_depth=4, learning_rate=0.05, random_state=RANDOM_SEED
            )),
        ]),
        "HistGradientBoosting": Pipeline([
            ("prep", build_hist_preprocessor(numeric_cols, categorical_cols)),
            ("model", HistGradientBoostingRegressor(
                max_iter=200, max_depth=6, learning_rate=0.05, random_state=RANDOM_SEED,
                categorical_features=[len(numeric_cols), len(numeric_cols) + 1],
            )),
        ]),
    }


def evaluate_cv_grid(
    model_name: str,
    base_pipeline_fn,
    param_grid: list[dict],
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    cv_folds: list[tuple[np.ndarray, np.ndarray]],
) -> tuple[Pipeline, dict, list[dict]]:
    """Run chronological CV grid search minimizing mean RMSE across folds."""
    results = []
    best_rmse = float("inf")
    best_params = None

    for params in param_grid:
        fold_maes, fold_rmses, fold_r2s = [], [], []
        for tr_idx, va_idx in cv_folds:
            pipe = base_pipeline_fn(params)
            pipe.fit(X_train.iloc[tr_idx], y_train[tr_idx])
            preds = pipe.predict(X_train.iloc[va_idx])
            m = regression_metrics(y_train[va_idx], preds)
            fold_maes.append(m["mae"])
            fold_rmses.append(m["rmse"])
            fold_r2s.append(m["r2"])
        mean_rmse = float(np.mean(fold_rmses))
        mean_mae = float(np.mean(fold_maes))
        mean_r2 = float(np.mean(fold_r2s))
        results.append({
            "model": model_name,
            "params": params,
            "cv_mean_mae": mean_mae,
            "cv_mean_rmse": mean_rmse,
            "cv_mean_r2": mean_r2,
        })
        if mean_rmse < best_rmse:
            best_rmse = mean_rmse
            best_params = params

    best_pipe = base_pipeline_fn(best_params)
    best_pipe.fit(X_train, y_train)
    best_record = [r for r in results if r["params"] == best_params][0]
    return best_pipe, best_record, results


def run_training_and_tuning() -> None:
    train_df = pd.read_csv(PROCESSED_DIR / "train.csv", low_memory=False)
    val_df = pd.read_csv(PROCESSED_DIR / "val.csv", low_memory=False)
    train_df["timestamp"] = pd.to_datetime(train_df["timestamp"])

    y_train = train_df[TARGET_COL].to_numpy()
    y_val = val_df[TARGET_COL].to_numpy()

    # 1. Persistence Baseline on Train and Validation
    pers_train = regression_metrics(y_train, train_df["rainfall_current"].to_numpy())
    pers_val = regression_metrics(y_val, val_df["rainfall_current"].to_numpy())

    # 2. Rolling Feature Ablation Study on Validation
    ablation_rows = []
    for feat_label, num_cols in [
        ("without_rolling", BASE_NUMERIC_FEATURES),
        ("with_rolling", BASE_NUMERIC_FEATURES + ROLLING_NUMERIC_FEATURES),
    ]:
        cols = num_cols + CATEGORICAL_FEATURES
        for mname in ("Ridge", "RandomForest", "HistGradientBoosting"):
            pipe = make_model_pipelines(num_cols, CATEGORICAL_FEATURES)[mname]
            pipe.fit(train_df[cols], y_train)
            val_m = regression_metrics(y_val, pipe.predict(val_df[cols]))
            ablation_rows.append({"feature_set": feat_label, "model": mname, **val_m})
    ablation_df = pd.DataFrame(ablation_rows)
    ablation_df.to_csv(METRICS_DIR / "06_rolling_feature_ablation.csv", index=False)

    # Decide feature set strictly from Validation RMSE
    mean_rmse_no_roll = ablation_df.loc[ablation_df["feature_set"] == "without_rolling", "rmse"].mean()
    mean_rmse_with_roll = ablation_df.loc[ablation_df["feature_set"] == "with_rolling", "rmse"].mean()
    use_rolling = bool(mean_rmse_with_roll < mean_rmse_no_roll)
    selected_num_cols = (
        BASE_NUMERIC_FEATURES + ROLLING_NUMERIC_FEATURES if use_rolling else BASE_NUMERIC_FEATURES
    )
    feature_cols = selected_num_cols + CATEGORICAL_FEATURES

    print("=== ROLLING FEATURE ABLATION (VALIDATION) ===")
    print(ablation_df.to_string(index=False))
    print(f"Selected feature set: {'with_rolling' if use_rolling else 'without_rolling'} "
          f"(mean val RMSE {mean_rmse_with_roll:.4f} vs {mean_rmse_no_roll:.4f})")

    # 3. Train all untuned models on selected feature set
    X_train = train_df[feature_cols]
    X_val = val_df[feature_cols]

    untuned_pipelines = make_model_pipelines(selected_num_cols, CATEGORICAL_FEATURES)
    candidate_models: dict[str, Pipeline] = {}
    training_records = [
        {"model": "Persistence_Baseline", "stage": "baseline",
         **{f"train_{k}": v for k, v in pers_train.items()},
         **{f"val_{k}": v for k, v in pers_val.items()}}
    ]

    for name, pipe in untuned_pipelines.items():
        pipe.fit(X_train, y_train)
        tr_m = regression_metrics(y_train, pipe.predict(X_train))
        va_m = regression_metrics(y_val, pipe.predict(X_val))
        candidate_models[name] = pipe
        training_records.append({
            "model": name,
            "stage": "untuned",
            **{f"train_{k}": v for k, v in tr_m.items()},
            **{f"val_{k}": v for k, v in va_m.items()},
        })

    # 4. Phase 8: TimeSeriesSplit Hyperparameter Tuning on Training Data
    cv_folds = make_timestamp_cv_splits(train_df["timestamp"], n_splits=5)
    tuning_logs = []

    # Tune Ridge
    ridge_grid = list(ParameterGrid({"alpha": [0.1, 1.0, 10.0, 50.0, 200.0, 1000.0]}))
    ridge_tuned, ridge_cv_best, ridge_all = evaluate_cv_grid(
        "Ridge_Tuned",
        lambda p: Pipeline([
            ("prep", build_standard_preprocessor(selected_num_cols, CATEGORICAL_FEATURES, scale_numeric=True)),
            ("model", Ridge(alpha=p["alpha"], random_state=RANDOM_SEED)),
        ]),
        ridge_grid, X_train, y_train, cv_folds,
    )
    tuning_logs.extend(ridge_all)

    # Tune RandomForest
    rf_grid = list(ParameterGrid({
        "n_estimators": [150],
        "max_depth": [8, 12, 16],
        "min_samples_leaf": [5, 15, 30],
        "max_features": [0.7, 1.0],
    }))
    rf_tuned, rf_cv_best, rf_all = evaluate_cv_grid(
        "RandomForest_Tuned",
        lambda p: Pipeline([
            ("prep", build_standard_preprocessor(selected_num_cols, CATEGORICAL_FEATURES, scale_numeric=False)),
            ("model", RandomForestRegressor(n_jobs=-1, random_state=RANDOM_SEED, **p)),
        ]),
        rf_grid, X_train, y_train, cv_folds,
    )
    tuning_logs.extend(rf_all)

    # Tune ExtraTrees
    et_grid = list(ParameterGrid({
        "n_estimators": [150],
        "max_depth": [8, 12, 16],
        "min_samples_leaf": [5, 15, 30],
        "max_features": [0.7, 1.0],
    }))
    et_tuned, et_cv_best, et_all = evaluate_cv_grid(
        "ExtraTrees_Tuned",
        lambda p: Pipeline([
            ("prep", build_standard_preprocessor(selected_num_cols, CATEGORICAL_FEATURES, scale_numeric=False)),
            ("model", ExtraTreesRegressor(n_jobs=-1, random_state=RANDOM_SEED, **p)),
        ]),
        et_grid, X_train, y_train, cv_folds,
    )
    tuning_logs.extend(et_all)

    # Tune HistGradientBoosting
    hgb_grid = list(ParameterGrid({
        "max_iter": [150, 250],
        "max_depth": [4, 6],
        "learning_rate": [0.03, 0.05],
        "min_samples_leaf": [20, 50],
        "l2_regularization": [0.1, 1.0],
    }))
    hgb_tuned, hgb_cv_best, hgb_all = evaluate_cv_grid(
        "HistGradientBoosting_Tuned",
        lambda p: Pipeline([
            ("prep", build_hist_preprocessor(selected_num_cols, CATEGORICAL_FEATURES)),
            ("model", HistGradientBoostingRegressor(
                random_state=RANDOM_SEED,
                categorical_features=[len(selected_num_cols), len(selected_num_cols) + 1],
                **p,
            )),
        ]),
        hgb_grid, X_train, y_train, cv_folds,
    )
    tuning_logs.extend(hgb_all)

    for tname, tpipe, tcv in [
        ("Ridge_Tuned", ridge_tuned, ridge_cv_best),
        ("RandomForest_Tuned", rf_tuned, rf_cv_best),
        ("ExtraTrees_Tuned", et_tuned, et_cv_best),
        ("HistGradientBoosting_Tuned", hgb_tuned, hgb_cv_best),
    ]:
        tr_m = regression_metrics(y_train, tpipe.predict(X_train))
        va_m = regression_metrics(y_val, tpipe.predict(X_val))
        candidate_models[tname] = tpipe
        training_records.append({
            "model": tname,
            "stage": "tuned",
            "cv_mean_mae": tcv["cv_mean_mae"],
            "cv_mean_rmse": tcv["cv_mean_rmse"],
            "cv_mean_r2": tcv["cv_mean_r2"],
            **{f"train_{k}": v for k, v in tr_m.items()},
            **{f"val_{k}": v for k, v in va_m.items()},
        })

    results_df = pd.DataFrame(training_records).sort_values("val_rmse")
    results_df.to_csv(METRICS_DIR / "06_training_validation_comparison.csv", index=False)

    tuning_summary = {
        "selected_feature_set": "with_rolling" if use_rolling else "without_rolling",
        "feature_cols": feature_cols,
        "numeric_cols": selected_num_cols,
        "categorical_cols": CATEGORICAL_FEATURES,
        "cv_n_splits": len(cv_folds),
        "best_cv_configs": {
            "Ridge_Tuned": ridge_cv_best,
            "RandomForest_Tuned": rf_cv_best,
            "ExtraTrees_Tuned": et_cv_best,
            "HistGradientBoosting_Tuned": hgb_cv_best,
        },
        "all_cv_trials": tuning_logs,
    }
    with open(METRICS_DIR / "06_tuning_summary.json", "w", encoding="utf-8") as f:
        json.dump(tuning_summary, f, indent=2)

    # Save candidate pipelines to models/candidates/ for Phase 7 test evaluation
    cand_dir = MODELS_DIR / "candidates"
    cand_dir.mkdir(parents=True, exist_ok=True)
    for name, pipe in candidate_models.items():
        joblib.dump(pipe, cand_dir / f"{name}.joblib")

    print("\n=== TRAINING & VALIDATION COMPARISON (SORTED BY VAL RMSE) ===")
    cols_show = ["model", "stage", "train_mae", "train_rmse", "val_mae", "val_rmse", "val_r2"]
    print(results_df[cols_show].to_string(index=False))


if __name__ == "__main__":
    run_training_and_tuning()
