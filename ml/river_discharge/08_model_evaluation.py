"""Phase 8 & 9: Final Untouched Test Evaluation, Audit & Artifact Export (River Discharge).

Evaluates ONLY Baselines (Persistence, Train-only Seasonal Month Mean, Zero) and
the Validation-selected models (ABS: GradientBoosting_Tuned, DELTA: DecisionTree_Tuned)
on the untouched chronological bayyaram_test.csv. Exports required model artifacts
under ml/models/river_discharge/ and evaluation tables/plots under reports/river_discharge/.
"""

from __future__ import annotations

import importlib.util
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    DISCHARGE_UNIT,
    FIGURES_RD_DIR,
    MODELS_RD_DIR,
    PROCESSED_RD_DIR,
    RAW_DISCHARGE_PATH,
    REPORTS_RD_DIR,
    TARGET_COL,
    TARGET_DELTA_COL,
)

_spec = importlib.util.spec_from_file_location("m06", Path(__file__).resolve().parent / "06_model_training.py")
_m06 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_m06)
calc_metrics = _m06.calc_metrics
sns.set_theme(style="whitegrid", context="notebook")


def predict_discharge(pipe: object, df_sub: pd.DataFrame, feat_cols: list[str], mode: str) -> np.ndarray:
    raw = pipe.predict(df_sub[feat_cols])
    pred = (df_sub["q_current"].to_numpy() + raw) if mode == "delta" else raw
    return np.maximum(0.0, pred)


def main() -> None:
    sel = json.loads((REPORTS_RD_DIR / "07_tuning_and_validation_summary.json").read_text(encoding="utf-8"))
    feat_meta = json.loads((REPORTS_RD_DIR / "04_feature_engineering_summary.json").read_text(encoding="utf-8"))
    split_meta = json.loads((REPORTS_RD_DIR / "05_chronological_split_summary.json").read_text(encoding="utf-8"))
    audit_meta = json.loads((REPORTS_RD_DIR / "01_audit_summary.json").read_text(encoding="utf-8"))

    feature_cols: list[str] = sel["feature_columns"]
    train_df = pd.read_csv(PROCESSED_RD_DIR / "bayyaram_train.csv", low_memory=False)
    val_df = pd.read_csv(PROCESSED_RD_DIR / "bayyaram_val.csv", low_memory=False)
    test_df = pd.read_csv(PROCESSED_RD_DIR / "bayyaram_test.csv", low_memory=False)

    for d in (train_df, val_df, test_df):
        d["obs_date"] = pd.to_datetime(d["obs_date"])
        d["next_month"] = (d["obs_date"] + pd.Timedelta(days=1)).dt.month

    # Integrity & leakage verification
    strict_chrono = bool(
        (train_df["obs_date"].max() < val_df["obs_date"].min())
        and (val_df["obs_date"].max() < test_df["obs_date"].min())
    )
    assert strict_chrono, "Chronological split ordering failed!"
    for s_df in (train_df, val_df, test_df):
        assert np.all(np.isfinite(s_df[feature_cols].to_numpy(dtype=float))), "NaN/inf found in inputs!"
    assert TARGET_COL not in feature_cols and TARGET_DELTA_COL not in feature_cols

    y_test = test_df[TARGET_COL].to_numpy()
    q_curr = test_df["q_current"].to_numpy()
    train_monthly_means = train_df.groupby("next_month")[TARGET_COL].mean().to_dict()

    abs_pipe = joblib.load(sel["abs"]["selected_model_path"])
    delta_pipe = joblib.load(sel["delta"]["selected_model_path"])

    pred_abs = predict_discharge(abs_pipe, test_df, feature_cols, "abs")
    pred_delta = predict_discharge(delta_pipe, test_df, feature_cols, "delta")
    pred_pers = q_curr
    pred_seas = test_df["next_month"].map(train_monthly_means).fillna(0.0).to_numpy()
    pred_zero = np.zeros_like(y_test)

    preds = {
        f"{sel['abs']['selected_ml_model']} (ABS Primary)": pred_abs,
        f"{sel['delta']['selected_ml_model']} (DELTA Secondary)": pred_delta,
        "Persistence_Baseline": pred_pers,
        "Seasonal_MonthMean_Baseline": pred_seas,
        "Zero_Baseline": pred_zero,
    }

    # Masks for regime breakdown
    pos_mask = y_test > 0.0
    zero_mask = y_test == 0.0
    rapid_mask = (np.abs(test_df["q_diff_1d"].to_numpy()) >= 5.0) | (np.abs(y_test - q_curr) >= 5.0)
    no_mar2008_mask = ~test_df["flag_offseason_march2008_pulse"].to_numpy(dtype=bool)
    # Also exclude March 23 target (=198.4 on Mar 24)
    no_mar2008_target_mask = test_df["obs_date"] < pd.Timestamp("2008-03-01")

    summary_rows = []
    for label, p in preds.items():
        m_all = calc_metrics(y_test, p)
        m_zero = calc_metrics(y_test[zero_mask], p[zero_mask])
        m_rapid = calc_metrics(y_test[rapid_mask], p[rapid_mask]) if np.any(rapid_mask) else {}
        m_nomar = calc_metrics(y_test[no_mar2008_target_mask], p[no_mar2008_target_mask])
        summary_rows.append({
            "model": label,
            "test_n": int(len(y_test)),
            "test_mae": m_all["mae"],
            "test_rmse": m_all["rmse"],
            "test_r2": m_all["r2"],
            "pos_flow_n": int(pos_mask.sum()),
            "pos_flow_mae": m_all["pos_only_mae"],
            "pos_flow_mape_pct": m_all["pos_only_mape_pct"],
            "zero_flow_n": int(zero_mask.sum()),
            "zero_flow_mae": m_zero["mae"],
            "rapid_change_n": int(rapid_mask.sum()),
            "rapid_change_mae": m_rapid.get("mae", np.nan),
            "rapid_change_rmse": m_rapid.get("rmse", np.nan),
            "excl_mar2008_mae": m_nomar["mae"],
            "excl_mar2008_rmse": m_nomar["rmse"],
            "excl_mar2008_r2": m_nomar["r2"],
        })

    test_summary_df = pd.DataFrame(summary_rows).sort_values("test_mae")
    test_summary_df.to_csv(REPORTS_RD_DIR / "08_final_test_metrics.csv", index=False)

    # Row-by-row Test diagnostic table
    diag = test_df[["obs_date", "station", "q_lag_1d", "q_current", "q_diff_1d", TARGET_COL, "flag_offseason_march2008_pulse"]].copy()
    diag["pred_persistence"] = pred_pers
    diag["pred_abs_ml"] = pred_abs
    diag["pred_delta_ml"] = pred_delta
    diag["err_pers"] = diag[TARGET_COL] - diag["pred_persistence"]
    diag["err_abs_ml"] = diag[TARGET_COL] - diag["pred_abs_ml"]
    diag["err_delta_ml"] = diag[TARGET_COL] - diag["pred_delta_ml"]
    diag["year_month"] = diag["obs_date"].dt.to_period("M").astype(str)
    diag.to_csv(REPORTS_RD_DIR / "08_test_predictions_detail.csv", index=False)

    monthly_test = (
        diag.groupby("year_month", as_index=False)
        .agg(
            n=("obs_date", "count"),
            pos_targets=(TARGET_COL, lambda s: int((s > 0).sum())),
            pers_mae=("err_pers", lambda s: float(np.mean(np.abs(s)))),
            abs_ml_mae=("err_abs_ml", lambda s: float(np.mean(np.abs(s)))),
            delta_ml_mae=("err_delta_ml", lambda s: float(np.mean(np.abs(s)))),
            pers_rmse=("err_pers", lambda s: float(np.sqrt(np.mean(s**2)))),
            abs_ml_rmse=("err_abs_ml", lambda s: float(np.sqrt(np.mean(s**2)))),
            delta_ml_rmse=("err_delta_ml", lambda s: float(np.sqrt(np.mean(s**2)))),
        )
    )
    monthly_test.to_csv(REPORTS_RD_DIR / "08_test_monthly_results.csv", index=False)

    # Diagnostic check: what happens if VARDHAMANKOT (all-zero) were blindly appended
    df_all = pd.read_csv(PROCESSED_RD_DIR / "river_discharge_cleaned.csv", low_memory=False)
    vard_n = int((df_all["station"] == "VARDHAMANKOT").sum())

    # ==================== EXPORT ARTIFACTS TO ml/models/river_discharge/ ====================
    primary_mode = sel["primary_mode"]
    primary_pipe = abs_pipe if primary_mode == "abs" else delta_pipe
    secondary_pipe = delta_pipe if primary_mode == "abs" else abs_pipe

    best_model_path = MODELS_RD_DIR / "best_model.joblib"
    sec_model_path = MODELS_RD_DIR / "best_delta_model.joblib"
    joblib.dump(primary_pipe, best_model_path)
    joblib.dump(secondary_pipe, sec_model_path)

    # Serialization round-trip parity verification
    reloaded = joblib.load(best_model_path)
    pred_reload = predict_discharge(reloaded, test_df, feature_cols, primary_mode)
    repro_diff = float(np.max(np.abs((pred_abs if primary_mode == "abs" else pred_delta) - pred_reload)))
    assert repro_diff < 1e-12, f"Reload parity failed: {repro_diff}"

    # Station metadata CSV/JSON
    st_audit = pd.read_csv(REPORTS_RD_DIR / "river_discharge_audit.csv")
    station_info = {
        "modeling_station": "BAYYARAM",
        "excluded_all_zero_daily_station": "VARDHAMANKOT",
        "excluded_sparse_monthly_stations": ["BUTARAM", "MANDALAPADU", "MANGAPET", "PRODDATUR"],
        "stations_detail": st_audit.to_dict(orient="records"),
    }
    with open(MODELS_RD_DIR / "station_info.json", "w", encoding="utf-8") as f:
        json.dump(station_info, f, indent=2)

    with open(MODELS_RD_DIR / "feature_columns.json", "w", encoding="utf-8") as f:
        json.dump({
            "feature_columns_in_order": feature_cols,
            "feature_count": len(feature_cols),
            "target_column": TARGET_COL,
            "target_delta_column": TARGET_DELTA_COL,
            "target_unit": DISCHARGE_UNIT,
        }, f, indent=2)

    preprocessing_cfg = {
        "raw_file": str(RAW_DISCHARGE_PATH),
        "timestamp_format": "%d-%m-%Y %H:%M",
        "date_standardization": "obs_date = timestamp.dt.normalize()",
        "min_contiguous_history_days": 2,
        "required_consecutive_dates": "[t-1d, t]",
        "calendar_rolling_windows_days": [3, 7, 14],
        "non_negative_output_clip": True,
        "dash_placeholders_as_nan": ["tributary", "subtributary", "sub_subtributary", "local_river", "block", "village"],
    }
    with open(MODELS_RD_DIR / "preprocessing_config.json", "w", encoding="utf-8") as f:
        json.dump(preprocessing_cfg, f, indent=2)

    prediction_schema = {
        "required_station": "BAYYARAM",
        "unit": DISCHARGE_UNIT,
        "accepted_input_format": "Ordered daily dates ending at prediction origin date t with consecutive [t-1d, t] present and non-negative finite discharge (m3/sec). Up to 14 prior calendar days used for observed causal rolling stats.",
        "min_required_rows": 2,
        "recommended_history_days": 14,
        "required_fields_per_day": ["date (YYYY-MM-DD)", "discharge_m3_s (>= 0)"],
        "feature_columns_in_order": feature_cols,
    }
    with open(MODELS_RD_DIR / "prediction_schema.json", "w", encoding="utf-8") as f:
        json.dump(prediction_schema, f, indent=2)

    model_metadata = {
        "dataset": "Telangana River Discharge (Manual Daily)",
        "primary_target_mode": primary_mode,
        "selected_primary_model": sel[primary_mode]["selected_ml_model"],
        "selected_primary_stage": sel[primary_mode]["selected_stage"],
        "secondary_delta_model": sel["delta"]["selected_ml_model"],
        "best_cv_config_primary": sel[primary_mode]["best_cv_configs"].get(sel[primary_mode]["selected_ml_model"], {}),
        "station": "BAYYARAM",
        "target_column": TARGET_COL if primary_mode == "abs" else TARGET_DELTA_COL,
        "target_unit": DISCHARGE_UNIT,
        "feature_columns": feature_cols,
        "split_date_ranges": split_meta["adjusted_chronological_split"],
        "train_max_target_m3_s": float(train_df[TARGET_COL].max()),
        "test_max_target_m3_s": float(test_df[TARGET_COL].max()),
        "reproducibility_max_diff": repro_diff,
        "audit": {
            "strict_chronological_no_overlap": strict_chrono,
            "all_inputs_finite": True,
            "test_used_for_selection": False,
            "vardhamankot_all_zero_rows_excluded_from_metrics": vard_n,
        },
        "scope_disclaimer": (
            "Forecasts next-day manual river discharge (m3/sec) for BAYYARAM ONLY. "
            "Does NOT predict floods or issue flood-risk warnings; official danger thresholds "
            "and flood labels are not present in this dataset, and records end in March 2008."
        ),
    }
    with open(MODELS_RD_DIR / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(model_metadata, f, indent=2)

    eval_metrics = {
        "validation_selection": sel,
        "test_summary_table": summary_rows,
        "test_monthly_breakdown": monthly_test.to_dict(orient="records"),
    }
    with open(MODELS_RD_DIR / "evaluation_metrics.json", "w", encoding="utf-8") as f:
        json.dump(eval_metrics, f, indent=2)

    # ==================== VISUALIZATIONS ====================
    # Fig 6: Model Comparison (Val vs Test MAE & RMSE)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    plot_models = [
        ("Persistence\nBaseline", sel["abs"]["validation_metrics_persistence"]["val_mae"], calc_metrics(y_test, pred_pers)["mae"], sel["abs"]["validation_metrics_persistence"]["val_rmse"], calc_metrics(y_test, pred_pers)["rmse"]),
        ("GB Tuned\n(ABS Primary)", sel["abs"]["validation_metrics_selected_ml"]["val_mae"], calc_metrics(y_test, pred_abs)["mae"], sel["abs"]["validation_metrics_selected_ml"]["val_rmse"], calc_metrics(y_test, pred_abs)["rmse"]),
        ("DT Tuned\n(DELTA Sec.)", sel["delta"]["validation_metrics_selected_ml"]["val_mae"], calc_metrics(y_test, pred_delta)["mae"], sel["delta"]["validation_metrics_selected_ml"]["val_rmse"], calc_metrics(y_test, pred_delta)["rmse"]),
    ]
    x = np.arange(len(plot_models))
    axes[0].bar(x - 0.18, [p[1] for p in plot_models], width=0.35, color="#4299e1", label="Validation MAE")
    axes[0].bar(x + 0.18, [p[2] for p in plot_models], width=0.35, color="#c53030", label="Untouched Test MAE")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([p[0] for p in plot_models])
    axes[0].set_ylabel("MAE (m3/s)")
    axes[0].set_title("Validation vs Test MAE (Out-of-Range Peak Causes Test Degradation)")
    axes[0].legend()

    axes[1].bar(x - 0.18, [p[3] for p in plot_models], width=0.35, color="#4299e1", label="Validation RMSE")
    axes[1].bar(x + 0.18, [p[4] for p in plot_models], width=0.35, color="#c53030", label="Untouched Test RMSE")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels([p[0] for p in plot_models])
    axes[1].set_ylabel("RMSE (m3/s)")
    axes[1].set_title("Validation vs Test RMSE (m3/s)")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(FIGURES_RD_DIR / "06_model_comparison_val_test.png", dpi=150)
    plt.close(fig)

    # Fig 7: Actual vs Predicted Time Series on Sept 2006 Peak & Test Scatter
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.2))
    sep06 = diag[diag["year_month"] == "2006-09"]
    axes[0].plot(sep06["obs_date"], sep06[TARGET_COL], marker="o", color="#1a202c", lw=2, label="Actual Q(t+1)")
    axes[0].plot(sep06["obs_date"], sep06["pred_persistence"], marker="^", linestyle="--", color="#c53030", label="Persistence Q(t)")
    axes[0].plot(sep06["obs_date"], sep06["pred_abs_ml"], marker="s", color="#2b6cb0", label=f"{sel['abs']['selected_ml_model']} (ABS)")
    axes[0].plot(sep06["obs_date"], sep06["pred_delta_ml"], marker="d", color="#2f855a", label=f"{sel['delta']['selected_ml_model']} (DELTA)")
    axes[0].axhline(float(train_df[TARGET_COL].max()), color="#dd6b20", linestyle=":", label=f"Train Max Target ({train_df[TARGET_COL].max():.1f} m3/s)")
    axes[0].set_title("Sept 2006 Peak Wave (Test): Tree Extrapolation Cap vs Delta/Persistence")
    axes[0].set_ylabel("Next-Day Discharge (m3/s)")
    axes[0].tick_params(axis="x", rotation=25)
    axes[0].legend(fontsize=8)

    axes[1].scatter(y_test, pred_pers, color="#c53030", alpha=0.7, label="Persistence", s=40)
    axes[1].scatter(y_test, pred_abs, color="#2b6cb0", alpha=0.8, label="ABS Primary ML", s=40)
    axes[1].scatter(y_test, pred_delta, color="#2f855a", alpha=0.7, marker="d", label="DELTA Secondary ML", s=35)
    hi = float(max(y_test.max(), pred_pers.max(), pred_abs.max(), pred_delta.max())) * 1.05
    axes[1].plot([0, hi], [0, hi], "k--", lw=1)
    axes[1].set_title("Untouched Test (n=60): Actual vs Predicted Discharge (m3/s)")
    axes[1].set_xlabel("Actual Q(t+1) (m3/s)")
    axes[1].set_ylabel("Predicted Q(t+1) (m3/s)")
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES_RD_DIR / "07_actual_vs_predicted_test.png", dpi=150)
    plt.close(fig)

    # Fig 8: Residual Comparison (Persistence vs ABS ML vs DELTA ML)
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    axes[0].hist(diag["err_pers"], bins=20, alpha=0.5, color="#c53030", label="Persistence")
    axes[0].hist(diag["err_abs_ml"], bins=20, alpha=0.5, color="#2b6cb0", label="ABS ML")
    axes[0].axvline(0, color="k", linestyle="--", lw=1)
    axes[0].set_title("Test Residual Distribution (Actual - Predicted)")
    axes[0].set_xlabel("Residual (m3/s)")
    axes[0].legend()

    regime_labels = ["Positive Flow (n=10)", "Zero Flow (n=50)", "Rapid Change >=5 m3/s"]
    p_maes = [calc_metrics(y_test[pos_mask], pred_pers[pos_mask])["mae"], calc_metrics(y_test[zero_mask], pred_pers[zero_mask])["mae"], calc_metrics(y_test[rapid_mask], pred_pers[rapid_mask])["mae"]]
    a_maes = [calc_metrics(y_test[pos_mask], pred_abs[pos_mask])["mae"], calc_metrics(y_test[zero_mask], pred_abs[zero_mask])["mae"], calc_metrics(y_test[rapid_mask], pred_abs[rapid_mask])["mae"]]
    d_maes = [calc_metrics(y_test[pos_mask], pred_delta[pos_mask])["mae"], calc_metrics(y_test[zero_mask], pred_delta[zero_mask])["mae"], calc_metrics(y_test[rapid_mask], pred_delta[rapid_mask])["mae"]]
    xr = np.arange(len(regime_labels))
    axes[1].bar(xr - 0.25, p_maes, width=0.25, color="#c53030", label="Persistence")
    axes[1].bar(xr, a_maes, width=0.25, color="#2b6cb0", label="ABS ML")
    axes[1].bar(xr + 0.25, d_maes, width=0.25, color="#2f855a", label="DELTA ML")
    axes[1].set_xticks(xr)
    axes[1].set_xticklabels(regime_labels)
    axes[1].set_ylabel("MAE (m3/s)")
    axes[1].set_title("Test MAE by Flow Regime")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(FIGURES_RD_DIR / "08_residual_and_regime_errors.png", dpi=150)
    plt.close(fig)

    print("=== PHASE 8 UNTOUCHED TEST EVALUATION COMPLETE ===")
    print(test_summary_df.to_string(index=False))
    print("\nMonthly Test Breakdown:")
    print(monthly_test.to_string(index=False))


if __name__ == "__main__":
    main()
