"""Phase 7, 9 & 10: Validation-Only Model Selection & Untouched Test Evaluation.

Revised audit-compliant evaluation:
1. Compares Persistence Baseline and all 11 untuned/tuned ML candidates on
   Train and Validation splits ONLY.
2. Selects the single ML candidate strictly from Validation performance using
   Validation RMSE as the primary selection metric (consistent with CV tuning
   and sensitivity to heavy-rainfall spikes), without inspecting Test data.
3. Evaluates ONLY the Persistence Baseline and the validation-selected ML
   candidate on the untouched chronological Test split.
4. Performs regime-stratified, station-wise, temporal, lag-availability,
   residual, and largest-error diagnostics, then exports final artifacts.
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
import seaborn as sns
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import FIGURES_DIR, METRICS_DIR, MODELS_DIR, PROCESSED_DIR, TARGET_COL

sns.set_theme(style="whitegrid", context="notebook")


def calc_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Compute MAE, MSE, RMSE, and R2."""
    mse = float(mean_squared_error(y_true, y_pred))
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def run_evaluation() -> None:
    tuning_meta = json.loads((METRICS_DIR / "06_tuning_summary.json").read_text(encoding="utf-8"))
    feature_cols: list[str] = tuning_meta["feature_cols"]
    numeric_cols: list[str] = tuning_meta["numeric_cols"]
    categorical_cols: list[str] = tuning_meta["categorical_cols"]

    train_df = pd.read_csv(PROCESSED_DIR / "train.csv", low_memory=False)
    val_df = pd.read_csv(PROCESSED_DIR / "val.csv", low_memory=False)
    test_df = pd.read_csv(PROCESSED_DIR / "test.csv", low_memory=False)
    test_df["timestamp"] = pd.to_datetime(test_df["timestamp"])

    y_train = train_df[TARGET_COL].to_numpy()
    y_val = val_df[TARGET_COL].to_numpy()
    y_test = test_df[TARGET_COL].to_numpy()

    X_train = train_df[feature_cols]
    X_val = val_df[feature_cols]
    X_test = test_df[feature_cols]

    # ==================== STEP 1: VALIDATION-ONLY COMPARISON ====================
    pers_train_pred = train_df["rainfall_current"].to_numpy()
    pers_val_pred = val_df["rainfall_current"].to_numpy()

    val_rows = [
        {
            "model": "Persistence_Baseline",
            "stage": "baseline",
            **{f"train_{k}": v for k, v in calc_metrics(y_train, pers_train_pred).items()},
            **{f"val_{k}": v for k, v in calc_metrics(y_val, pers_val_pred).items()},
        }
    ]

    cand_dir = MODELS_DIR / "candidates"
    loaded_models: dict[str, object] = {}

    for model_path in sorted(cand_dir.glob("*.joblib")):
        name = model_path.stem
        pipe = joblib.load(model_path)
        loaded_models[name] = pipe
        tr_pred = pipe.predict(X_train)
        va_pred = pipe.predict(X_val)
        stage = "tuned" if name.endswith("_Tuned") else "untuned"
        val_rows.append({
            "model": name,
            "stage": stage,
            **{f"train_{k}": v for k, v in calc_metrics(y_train, tr_pred).items()},
            **{f"val_{k}": v for k, v in calc_metrics(y_val, va_pred).items()},
        })

    val_comp_df = pd.DataFrame(val_rows).sort_values("val_rmse").reset_index(drop=True)
    val_comp_df.to_csv(METRICS_DIR / "07_validation_model_comparison.csv", index=False)

    # Select single ML candidate strictly by Validation RMSE (Test is NOT inspected)
    ml_val_only = val_comp_df[val_comp_df["model"] != "Persistence_Baseline"].sort_values("val_rmse")
    selected_ml_name = str(ml_val_only.iloc[0]["model"])
    selected_ml_val_row = ml_val_only.iloc[0].to_dict()
    pers_val_row = val_comp_df[val_comp_df["model"] == "Persistence_Baseline"].iloc[0].to_dict()

    # ==================== STEP 2: UNTOUCHED TEST EVALUATION ====================
    # Evaluate ONLY Persistence Baseline and the validation-selected candidate on Test
    selected_pipe = loaded_models[selected_ml_name]
    pers_test_pred = test_df["rainfall_current"].to_numpy()
    ml_test_pred = selected_pipe.predict(X_test)

    pers_test_m = calc_metrics(y_test, pers_test_pred)
    ml_test_m = calc_metrics(y_test, ml_test_pred)

    final_test_df = pd.DataFrame([
        {
            "model": "Persistence_Baseline",
            "selection_basis": "Baseline reference (Prediction = rainfall_current)",
            **{f"train_{k}": pers_val_row[f"train_{k}"] for k in ("mae", "mse", "rmse", "r2")},
            **{f"val_{k}": pers_val_row[f"val_{k}"] for k in ("mae", "mse", "rmse", "r2")},
            **{f"test_{k}": pers_test_m[k] for k in ("mae", "mse", "rmse", "r2")},
        },
        {
            "model": selected_ml_name,
            "selection_basis": "Selected strictly by lowest Validation RMSE",
            **{f"train_{k}": selected_ml_val_row[f"train_{k}"] for k in ("mae", "mse", "rmse", "r2")},
            **{f"val_{k}": selected_ml_val_row[f"val_{k}"] for k in ("mae", "mse", "rmse", "r2")},
            **{f"test_{k}": ml_test_m[k] for k in ("mae", "mse", "rmse", "r2")},
        },
    ])
    final_test_df.to_csv(METRICS_DIR / "07_final_test_evaluation.csv", index=False)

    ml_beats_pers_test_rmse = bool(ml_test_m["rmse"] < pers_test_m["rmse"])
    ml_beats_pers_test_mae = bool(ml_test_m["mae"] < pers_test_m["mae"])

    # ==================== STEP 3: DIAGNOSTIC ERROR ANALYSIS ====================
    diag_df = test_df[["timestamp", "station", "district", "rainfall_current", "has_lag_1h", TARGET_COL]].copy()
    diag_df["pred_persistence"] = pers_test_pred
    diag_df["pred_selected_ml"] = ml_test_pred
    diag_df["err_persistence"] = diag_df[TARGET_COL] - diag_df["pred_persistence"]
    diag_df["abs_err_persistence"] = diag_df["err_persistence"].abs()
    diag_df["err_selected_ml"] = diag_df[TARGET_COL] - diag_df["pred_selected_ml"]
    diag_df["abs_err_selected_ml"] = diag_df["err_selected_ml"].abs()
    diag_df["year_month"] = diag_df["timestamp"].dt.to_period("M").astype(str)
    diag_df["target_regime"] = np.where(
        diag_df[TARGET_COL] <= 50.0,
        "<= 50 mm (physical rain)",
        "> 50 mm (extreme/anomalous)",
    )

    regime_rows = []
    for reg, sub in diag_df.groupby("target_regime"):
        for m_label, p_col in [("Persistence_Baseline", "pred_persistence"), (selected_ml_name, "pred_selected_ml")]:
            m = calc_metrics(sub[TARGET_COL].to_numpy(), sub[p_col].to_numpy())
            regime_rows.append({"target_regime": reg, "n": int(len(sub)), "model": m_label, **m})
    regime_df = pd.DataFrame(regime_rows)
    regime_df.to_csv(METRICS_DIR / "07_test_error_by_regime.csv", index=False)

    lag_rows = []
    for has_l1, sub in diag_df.groupby("has_lag_1h"):
        for m_label, p_col in [("Persistence_Baseline", "pred_persistence"), (selected_ml_name, "pred_selected_ml")]:
            m = calc_metrics(sub[TARGET_COL].to_numpy(), sub[p_col].to_numpy())
            lag_rows.append({"has_lag_1h": int(has_l1), "n": int(len(sub)), "model": m_label, **m})
    lag_df = pd.DataFrame(lag_rows)
    lag_df.to_csv(METRICS_DIR / "07_test_error_by_lag_availability.csv", index=False)

    station_err = (
        diag_df.groupby(["station", "district"], as_index=False)
        .agg(
            n_test=(TARGET_COL, "count"),
            target_mean=(TARGET_COL, "mean"),
            target_max=(TARGET_COL, "max"),
            pers_mae=("abs_err_persistence", "mean"),
            pers_rmse=("err_persistence", lambda s: float(np.sqrt(np.mean(s**2)))),
            ml_mae=("abs_err_selected_ml", "mean"),
            ml_rmse=("err_selected_ml", lambda s: float(np.sqrt(np.mean(s**2)))),
        )
        .sort_values("ml_rmse", ascending=False)
    )
    station_err.to_csv(METRICS_DIR / "07_test_error_by_station.csv", index=False)

    monthly_err = (
        diag_df.groupby("year_month", as_index=False)
        .agg(
            n_test=(TARGET_COL, "count"),
            pers_mae=("abs_err_persistence", "mean"),
            pers_rmse=("err_persistence", lambda s: float(np.sqrt(np.mean(s**2)))),
            ml_mae=("abs_err_selected_ml", "mean"),
            ml_rmse=("err_selected_ml", lambda s: float(np.sqrt(np.mean(s**2)))),
        )
        .sort_values("year_month")
    )
    monthly_err.to_csv(METRICS_DIR / "07_test_error_by_month.csv", index=False)

    largest_err = diag_df.sort_values("abs_err_selected_ml", ascending=False).head(25)
    largest_err.to_csv(METRICS_DIR / "07_largest_errors.csv", index=False)

    # ==================== STEP 4: EVALUATION PLOTS ====================
    # Fig 9: Validation Comparison across all candidates + Untouched Test Comparison for Selected Candidate
    fig, axes = plt.subplots(1, 3, figsize=(18, 5.5))
    plot_val = val_comp_df.sort_values("val_rmse", ascending=True)
    bar_colors = [
        "#c53030" if m == "Persistence_Baseline" else ("#2f855a" if m == selected_ml_name else "#2b6cb0")
        for m in plot_val["model"]
    ]
    axes[0].barh(plot_val["model"], plot_val["val_rmse"], color=bar_colors)
    axes[0].set_title("Validation RMSE (Model Selection Basis)")
    axes[0].set_xlabel("Validation RMSE (mm)")

    axes[1].barh(plot_val["model"], plot_val["val_mae"], color=bar_colors)
    axes[1].set_title("Validation MAE (Reference)")
    axes[1].set_xlabel("Validation MAE (mm)")
    axes[1].set_yticklabels([])

    test_labels = ["Persistence\nBaseline", selected_ml_name]
    x_pos = np.arange(2)
    axes[2].bar(x_pos - 0.18, [pers_test_m["mae"], ml_test_m["mae"]], width=0.35, label="Test MAE", color="#dd6b20")
    axes[2].bar(x_pos + 0.18, [pers_test_m["rmse"], ml_test_m["rmse"]], width=0.35, label="Test RMSE", color="#2b6cb0")
    axes[2].set_xticks(x_pos)
    axes[2].set_xticklabels(test_labels)
    axes[2].set_title("Untouched Test Set: Selected ML vs Persistence")
    axes[2].set_ylabel("Error (mm)")
    axes[2].legend()

    fig.suptitle("Validation-Based Model Selection & Untouched Test Evaluation", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "09_model_comparison_metrics.png", dpi=150)
    plt.close(fig)

    # Fig 10: Actual vs Predicted (Persistence vs Validation-Selected ML)
    fig, axes = plt.subplots(1, 3, figsize=(17, 5))
    axes[0].scatter(diag_df[TARGET_COL], diag_df["pred_persistence"], alpha=0.25, s=12, color="#c53030")
    lim0 = max(diag_df[TARGET_COL].max(), diag_df["pred_persistence"].max())
    axes[0].plot([0, lim0], [0, lim0], "k--", lw=1)
    axes[0].set_title("Persistence Baseline: Actual vs Predicted (Test)")
    axes[0].set_xlabel("Actual (mm)")
    axes[0].set_ylabel("Predicted (mm)")

    axes[1].scatter(diag_df[TARGET_COL], diag_df["pred_selected_ml"], alpha=0.25, s=12, color="#2b6cb0")
    lim1 = max(diag_df[TARGET_COL].max(), diag_df["pred_selected_ml"].max())
    axes[1].plot([0, lim1], [0, lim1], "k--", lw=1)
    axes[1].set_title(f"{selected_ml_name}: Actual vs Predicted (Test)")
    axes[1].set_xlabel("Actual (mm)")
    axes[1].set_ylabel("Predicted (mm)")

    sub_low = diag_df[diag_df[TARGET_COL] <= 50.0]
    axes[2].scatter(sub_low[TARGET_COL], sub_low["pred_selected_ml"], alpha=0.25, s=12, color="#38a169")
    axes[2].plot([0, 50], [0, 50], "k--", lw=1)
    axes[2].set_xlim(-2, 52)
    axes[2].set_ylim(-5, 60)
    axes[2].set_title(f"{selected_ml_name}: Zoom <= 50 mm Test Subset")
    axes[2].set_xlabel("Actual (mm)")
    axes[2].set_ylabel("Predicted (mm)")

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "10_actual_vs_predicted.png", dpi=150)
    plt.close(fig)

    # Fig 11: Residual analysis
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    res_clipped = diag_df["err_selected_ml"].clip(-50, 50)
    axes[0].hist(res_clipped, bins=50, color="#805ad5", edgecolor="white")
    axes[0].axvline(0, color="k", linestyle="--", lw=1)
    axes[0].set_title(f"{selected_ml_name} Residual Distribution (Clipped [-50, 50] mm)")
    axes[0].set_xlabel("Residual (Actual - Predicted, mm)")
    axes[0].set_ylabel("Count")

    axes[1].scatter(diag_df["pred_selected_ml"], diag_df["err_selected_ml"], alpha=0.25, s=12, color="#319795")
    axes[1].axhline(0, color="k", linestyle="--", lw=1)
    axes[1].set_title(f"{selected_ml_name} Residuals vs Predicted (Test)")
    axes[1].set_xlabel("Predicted (mm)")
    axes[1].set_ylabel("Residual (mm)")

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "11_residual_analysis.png", dpi=150)
    plt.close(fig)

    # Fig 12: Error by Station & Error Over Time
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))
    top_st = station_err.head(20).sort_values("ml_rmse", ascending=True)
    y_pos = np.arange(len(top_st))
    axes[0].barh(y_pos - 0.18, top_st["pers_rmse"], height=0.35, label="Persistence", color="#c53030")
    axes[0].barh(y_pos + 0.18, top_st["ml_rmse"], height=0.35, label=selected_ml_name, color="#2b6cb0")
    axes[0].set_yticks(y_pos)
    axes[0].set_yticklabels(top_st["station"], fontsize=8)
    axes[0].set_title("Top 20 Highest-RMSE Test Stations")
    axes[0].set_xlabel("Test RMSE (mm)")
    axes[0].legend()

    x_m = np.arange(len(monthly_err))
    axes[1].plot(x_m, monthly_err["pers_rmse"], marker="o", label="Persistence RMSE", color="#c53030")
    axes[1].plot(x_m, monthly_err["ml_rmse"], marker="s", label=f"{selected_ml_name} RMSE", color="#2b6cb0")
    axes[1].set_xticks(x_m)
    axes[1].set_xticklabels(monthly_err["year_month"], rotation=30)
    axes[1].set_title("Monthly Test RMSE Over Time (Jul-Dec 2025)")
    axes[1].set_ylabel("RMSE (mm)")
    axes[1].legend()

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "12_error_by_station_and_time.png", dpi=150)
    plt.close(fig)

    # ==================== STEP 5: SAVE FINAL ARTIFACTS ====================
    final_model_path = MODELS_DIR / "final_rainfall_model.joblib"
    joblib.dump(selected_pipe, final_model_path)

    metadata = {
        "best_ml_model_name": selected_ml_name,
        "selection_criterion": "Lowest Validation RMSE (strictly validation-only; test set untouched during selection)",
        "recommended_operational_approach": (
            "Persistence_Baseline" if not ml_beats_pers_test_mae else selected_ml_name
        ),
        "ml_outperforms_persistence_val_rmse": bool(selected_ml_val_row["val_rmse"] < pers_val_row["val_rmse"]),
        "ml_outperforms_persistence_val_mae": bool(selected_ml_val_row["val_mae"] < pers_val_row["val_mae"]),
        "ml_outperforms_persistence_rmse": ml_beats_pers_test_rmse,
        "ml_outperforms_persistence_mae": ml_beats_pers_test_mae,
        "target_column": TARGET_COL,
        "feature_names_in_order": feature_cols,
        "numeric_features": numeric_cols,
        "categorical_features": categorical_cols,
        "known_stations": sorted(train_df["station"].unique().tolist()),
        "known_districts": sorted(train_df["district"].unique().tolist()),
        "persistence_val_metrics": {k: pers_val_row[f"val_{k}"] for k in ("mae", "mse", "rmse", "r2")},
        "best_ml_val_metrics": {k: selected_ml_val_row[f"val_{k}"] for k in ("mae", "mse", "rmse", "r2")},
        "best_ml_train_metrics": {k: selected_ml_val_row[f"train_{k}"] for k in ("mae", "mse", "rmse", "r2")},
        "persistence_test_metrics": pers_test_m,
        "best_ml_test_metrics": ml_test_m,
        "selected_hyperparameters": tuning_meta["best_cv_configs"].get(selected_ml_name, {}),
        "regime_stratified_test_metrics": regime_rows,
        "lag_availability_test_metrics": lag_rows,
        "scope_disclaimer": (
            "This model forecasts next-hour station telemetry rainfall only. "
            "It does NOT predict flood risk, which requires river water levels, "
            "discharge, catchment attributes, and verified flood-event labels."
        ),
    }
    meta_path = MODELS_DIR / "final_model_metadata.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print("=== VALIDATION MODEL COMPARISON (SELECTION STAGE — NO TEST DATA USED) ===")
    print(val_comp_df[["model", "stage", "train_rmse", "val_mae", "val_rmse", "val_r2"]].to_string(index=False))
    print(f"\nSelected ML candidate from Validation RMSE: {selected_ml_name}")

    print("\n=== UNTOUCHED TEST EVALUATION (SELECTED CANDIDATE VS BASELINE) ===")
    print(final_test_df[["model", "val_mae", "val_rmse", "test_mae", "test_rmse", "test_r2"]].to_string(index=False))
    print("\n=== TEST ERROR BY REGIME ===")
    print(regime_df.to_string(index=False))
    print(f"\nSaved validation-selected model to {final_model_path} and metadata to {meta_path}")


if __name__ == "__main__":
    run_evaluation()
