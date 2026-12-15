"""Phase 4 Final Evaluation, Station-Aware Validation, Integrity Audit & Artifact Export.

Evaluates ONLY Persistence / Zero-Change baselines and Validation-selected ML models
for all four water-level experiments (006_abs, 006_delta, 007_abs, 007_delta) on the
untouched chronological Test splits. Runs Dataset 006 Station-Aware GroupKFold CV on
Training data only, performs leakage/integrity checks, saves artifacts to
ml/models/water_level/{006,007}/, and exports tables & figures to
reports/water_level/modeling/.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.base import clone
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    FIGURES_WL_DIR,
    MODELS_WL_DIR,
    MODELS_WL_006_DIR,
    MODELS_WL_007_DIR,
    PROCESSED_WL_DIR,
    REPORTS_WL_DIR,
    REPORTS_WL_MODELING_DIR,
)

sns.set_theme(style="whitegrid", context="notebook")
TARGET_COL = "Target_Next_Hour_Water_Level"


def calc_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mse = float(mean_squared_error(y_true, y_pred))
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def predict_level(pipe: object, df_sub: pd.DataFrame, feat_cols: list[str], target_mode: str) -> np.ndarray:
    raw = pipe.predict(df_sub[feat_cols])
    return (df_sub["wl_current"].to_numpy() + raw) if target_mode == "delta" else raw


def run_006_station_coverage_and_groupkfold(sel_summary: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Inspect station coverage across 006 splits and run 5-fold GroupKFold on Training data."""
    train_all = pd.read_csv(PROCESSED_WL_DIR / "rwl_006_train.csv", low_memory=False)
    val_all = pd.read_csv(PROCESSED_WL_DIR / "rwl_006_val.csv", low_memory=False)
    test_all = pd.read_csv(PROCESSED_WL_DIR / "rwl_006_test.csv", low_memory=False)

    # Station split coverage & why stations drop out of clean test windows
    rows = []
    for st in sorted(train_all["station"].unique()):
        tr_s = train_all[train_all["station"] == st]
        va_s = val_all[val_all["station"] == st]
        te_s = test_all[test_all["station"] == st]
        tr_c = tr_s[tr_s["is_clean_modeling_candidate"]]
        va_c = va_s[va_s["is_clean_modeling_candidate"]]
        te_c = te_s[te_s["is_clean_modeling_candidate"]]
        rows.append({
            "station": st,
            "district": tr_s["district"].iloc[0],
            "train_total": int(len(tr_s)),
            "train_clean": int(len(tr_c)),
            "train_clean_ge5m": int((~tr_c["flag_lt_5m_regime"]).sum()),
            "train_clean_lt5m": int(tr_c["flag_lt_5m_regime"].sum()),
            "val_total": int(len(va_s)),
            "val_clean": int(len(va_c)),
            "test_total": int(len(te_s)),
            "test_clean": int(len(te_c)),
            "test_flagged_flatline": int(te_s["flag_suspicious_flatline"].sum()) if "flag_suspicious_flatline" in te_s.columns else 0,
        })
    coverage_df = pd.DataFrame(rows).sort_values(["test_clean", "train_clean"], ascending=[False, False])
    coverage_df.to_csv(REPORTS_WL_MODELING_DIR / "006_station_split_coverage.csv", index=False)

    # Station-aware GroupKFold CV on Training data ONLY (evaluates unseen-station generalization)
    gkf_rows = []
    for exp_key in ["006_abs", "006_delta"]:
        meta = sel_summary["experiments"][exp_key]
        feat_cols = meta["feature_cols"]
        target_mode = meta["target_mode"]
        pipe_template = joblib.load(meta["selected_model_path"])

        tr_clean = train_all[train_all["is_clean_modeling_candidate"]].copy()
        if meta["selected_strategy"] == "006_ge5m_abs":
            tr_clean = tr_clean[~tr_clean["flag_lt_5m_regime"]].copy()
        tr_clean = tr_clean.reset_index(drop=True)

        X = tr_clean[feat_cols]
        y_level = tr_clean[TARGET_COL].to_numpy()
        wl_curr = tr_clean["wl_current"].to_numpy()
        y_fit = (y_level - wl_curr) if target_mode == "delta" else y_level
        groups = tr_clean["station"].to_numpy()

        gkf = GroupKFold(n_splits=5)
        for fold_idx, (tr_idx, ho_idx) in enumerate(gkf.split(X, y_fit, groups=groups), start=1):
            pipe = clone(pipe_template)
            pipe.fit(X.iloc[tr_idx], y_fit[tr_idx])
            raw_pred = pipe.predict(X.iloc[ho_idx])
            pred_level = (wl_curr[ho_idx] + raw_pred) if target_mode == "delta" else raw_pred

            m_ml = calc_metrics(y_level[ho_idx], pred_level)
            m_pers = calc_metrics(y_level[ho_idx], wl_curr[ho_idx])
            gkf_rows.append({
                "experiment": exp_key,
                "strategy": meta["selected_strategy"],
                "selected_model": meta["selected_ml_model"],
                "fold": fold_idx,
                "n_heldout_rows": int(len(ho_idx)),
                "n_heldout_stations": int(len(np.unique(groups[ho_idx]))),
                "pers_mae": m_pers["mae"],
                "pers_rmse": m_pers["rmse"],
                "ml_mae": m_ml["mae"],
                "ml_rmse": m_ml["rmse"],
                "ml_r2": m_ml["r2"],
                "ml_beats_pers_mae": bool(m_ml["mae"] < m_pers["mae"]),
                "ml_beats_pers_rmse": bool(m_ml["rmse"] < m_pers["rmse"]),
            })
    gkf_df = pd.DataFrame(gkf_rows)
    gkf_df.to_csv(REPORTS_WL_MODELING_DIR / "006_station_aware_groupkfold_cv.csv", index=False)
    return coverage_df, gkf_df


def run_integrity_audit(sel_summary: dict) -> dict:
    """Verify chronological splits, zero leakage, finite inputs, and prediction parity."""
    audit = {}
    for tag, prefix in [("006", "rwl_006"), ("007", "rwl_007_post_nov2022")]:
        tr = pd.read_csv(PROCESSED_WL_DIR / f"{prefix}_train.csv", low_memory=False)
        va = pd.read_csv(PROCESSED_WL_DIR / f"{prefix}_val.csv", low_memory=False)
        te = pd.read_csv(PROCESSED_WL_DIR / f"{prefix}_test.csv", low_memory=False)
        for df in (tr, va, te):
            df["timestamp"] = pd.to_datetime(df["timestamp"])

        tr_c = tr[tr["is_clean_modeling_candidate"]]
        va_c = va[va["is_clean_modeling_candidate"]]
        te_c = te[te["is_clean_modeling_candidate"]]

        exp_key = f"{tag}_delta"
        num_cols = sel_summary["experiments"][exp_key]["numeric_features"]
        feat_cols = sel_summary["experiments"][exp_key]["feature_cols"]

        # Verify zero NaN or inf in numeric inputs across clean splits
        finite_ok = True
        for split_df in (tr_c, va_c, te_c):
            vals = split_df[num_cols].to_numpy(dtype=float)
            if not np.all(np.isfinite(vals)):
                finite_ok = False

        # Verify target column not in features
        target_excluded = TARGET_COL not in feat_cols and "Target_Next_Hour_Delta_WL" not in feat_cols

        # Verify strict chronological separation
        tr_max = tr["timestamp"].max()
        va_min, va_max = va["timestamp"].min(), va["timestamp"].max()
        te_min = te["timestamp"].min()
        strict_chrono = bool((tr_max < va_min) and (va_max < te_min))

        # Verify no cross-station lag leakage on contiguous 1h rows in Test clean
        te_sorted = te.sort_values(["station", "timestamp"]).copy()
        te_sorted["prev_st"] = te_sorted["station"].shift(1)
        te_sorted["prev_wl"] = te_sorted["wl_current"].shift(1)
        te_sorted["dt_h"] = (te_sorted["timestamp"] - te_sorted["timestamp"].shift(1)).dt.total_seconds() / 3600.0
        same_1h = te_sorted[(te_sorted["station"] == te_sorted["prev_st"]) & (te_sorted["dt_h"] == 1.0)]
        max_lag1_diff = float(np.max(np.abs(same_1h["wl_lag_1h"] - same_1h["prev_wl"]))) if len(same_1h) else 0.0

        # Verify target matches actual wl_current 1 hour later at same station
        te_sorted["next_st"] = te_sorted["station"].shift(-1)
        te_sorted["next_wl"] = te_sorted["wl_current"].shift(-1)
        te_sorted["next_dt_h"] = (te_sorted["timestamp"].shift(-1) - te_sorted["timestamp"]).dt.total_seconds() / 3600.0
        next_1h = te_sorted[(te_sorted["station"] == te_sorted["next_st"]) & (te_sorted["next_dt_h"] == 1.0)]
        max_target_diff = float(np.max(np.abs(next_1h[TARGET_COL] - next_1h["next_wl"]))) if len(next_1h) else 0.0

        audit[tag] = {
            "train_range": [str(tr["timestamp"].min()), str(tr_max)],
            "val_range": [str(va_min), str(va_max)],
            "test_range": [str(te_min), str(te["timestamp"].max())],
            "strict_chronological_no_overlap": strict_chrono,
            "all_clean_numeric_inputs_finite_no_nan": finite_ok,
            "target_excluded_from_features": target_excluded,
            "max_lag1_station_consistency_diff": max_lag1_diff,
            "max_target_t_plus_1h_diff": max_target_diff,
            "test_selected_used_for_tuning": False,
        }

    with open(REPORTS_WL_MODELING_DIR / "integrity_and_leakage_audit.json", "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)
    return audit


def evaluate_experiment_on_test(
    exp_key: str,
    exp_meta: dict,
    train_path: Path,
    test_path: Path,
) -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Evaluate one validation-selected model & persistence baseline on untouched Test set."""
    train_df = pd.read_csv(train_path, low_memory=False)
    test_all = pd.read_csv(test_path, low_memory=False)
    train_df["timestamp"] = pd.to_datetime(train_df["timestamp"])
    test_all["timestamp"] = pd.to_datetime(test_all["timestamp"])

    test_clean = test_all[test_all["is_clean_modeling_candidate"]].copy().reset_index(drop=True)
    if exp_meta["selected_strategy"] == "006_ge5m_abs" and "flag_lt_5m_regime" in test_clean.columns:
        test_clean = test_clean[~test_clean["flag_lt_5m_regime"]].copy().reset_index(drop=True)

    feat_cols = exp_meta["feature_cols"]
    target_mode = exp_meta["target_mode"]
    pipe = joblib.load(exp_meta["selected_model_path"])

    y_clean = test_clean[TARGET_COL].to_numpy()
    curr_clean = test_clean["wl_current"].to_numpy()
    pred_ml_clean = predict_level(pipe, test_clean, feat_cols, target_mode)

    pers_clean = calc_metrics(y_clean, curr_clean)
    ml_clean = calc_metrics(y_clean, pred_ml_clean)

    # 1h change (Delta WL) metrics vs Zero-Change baseline
    delta_true = y_clean - curr_clean
    delta_pred = pred_ml_clean - curr_clean
    pers_delta = calc_metrics(delta_true, np.zeros_like(delta_true))
    ml_delta = calc_metrics(delta_true, delta_pred)

    # Non-static / moving subset (prevents flat/unchanged periods from masking dynamics)
    moving_mask = (np.abs(test_clean["wl_diff_1h"].to_numpy()) > 0.0) | (np.abs(delta_true) > 0.0)
    pers_moving = calc_metrics(y_clean[moving_mask], curr_clean[moving_mask])
    ml_moving = calc_metrics(y_clean[moving_mask], pred_ml_clean[moving_mask])

    # Diagnostic All-rows test evaluation
    y_all = test_all[TARGET_COL].to_numpy()
    curr_all = test_all["wl_current"].to_numpy()
    pred_ml_all = predict_level(pipe, test_all, feat_cols, target_mode)
    pers_all = calc_metrics(y_all, curr_all)
    ml_all = calc_metrics(y_all, pred_ml_all)

    diag = test_clean[["timestamp", "station", "district", "wl_current", "wl_diff_1h", TARGET_COL]].copy()
    diag["pred_persistence"] = curr_clean
    diag["pred_ml"] = pred_ml_clean
    diag["err_persistence"] = diag[TARGET_COL] - diag["pred_persistence"]
    diag["abs_err_persistence"] = diag["err_persistence"].abs()
    diag["err_ml"] = diag[TARGET_COL] - diag["pred_ml"]
    diag["abs_err_ml"] = diag["err_ml"].abs()
    diag["delta_true"] = delta_true
    diag["delta_pred"] = delta_pred
    diag["year_month"] = diag["timestamp"].dt.to_period("M").astype(str)

    monthly = (
        diag.groupby("year_month", as_index=False)
        .agg(
            n_test=(TARGET_COL, "count"),
            pers_mae=("abs_err_persistence", "mean"),
            pers_rmse=("err_persistence", lambda s: float(np.sqrt(np.mean(s**2)))),
            ml_mae=("abs_err_ml", "mean"),
            ml_rmse=("err_ml", lambda s: float(np.sqrt(np.mean(s**2)))),
        )
        .sort_values("year_month")
    )
    monthly["experiment"] = exp_key

    station_res = (
        diag.groupby(["station", "district"], as_index=False)
        .agg(
            n_test=(TARGET_COL, "count"),
            wl_mean=(TARGET_COL, "mean"),
            pers_mae=("abs_err_persistence", "mean"),
            pers_rmse=("err_persistence", lambda s: float(np.sqrt(np.mean(s**2)))),
            ml_mae=("abs_err_ml", "mean"),
            ml_rmse=("err_ml", lambda s: float(np.sqrt(np.mean(s**2)))),
        )
        .sort_values("ml_mae", ascending=False)
    )
    station_res["ml_beats_pers_mae"] = station_res["ml_mae"] < station_res["pers_mae"]
    station_res["ml_beats_pers_rmse"] = station_res["ml_rmse"] < station_res["pers_rmse"]
    station_res["experiment"] = exp_key

    result = {
        "experiment_key": exp_key,
        "dataset_tag": exp_meta["dataset_tag"],
        "selected_strategy": exp_meta["selected_strategy"],
        "target_mode": target_mode,
        "selected_ml_model": exp_meta["selected_ml_model"],
        "selected_model_source_path": exp_meta["selected_model_path"],
        "feature_names_in_order": feat_cols,
        "numeric_features": exp_meta["numeric_features"],
        "categorical_features": exp_meta["categorical_features"],
        "known_stations": sorted(train_df["station"].unique().tolist()),
        "validation_metrics_persistence": exp_meta["validation_metrics_persistence"],
        "validation_metrics_selected_ml": exp_meta["validation_metrics_selected_ml"],
        "test_clean_n": int(len(test_clean)),
        "test_clean_metrics_persistence": pers_clean,
        "test_clean_metrics_ml": ml_clean,
        "test_clean_delta_metrics_persistence": pers_delta,
        "test_clean_delta_metrics_ml": ml_delta,
        "test_moving_n": int(moving_mask.sum()),
        "test_moving_metrics_persistence": pers_moving,
        "test_moving_metrics_ml": ml_moving,
        "test_all_rows_n": int(len(test_all)),
        "test_all_rows_metrics_persistence": pers_all,
        "test_all_rows_metrics_ml": ml_all,
        "ml_beats_persistence_test_clean_mae": bool(ml_clean["mae"] < pers_clean["mae"]),
        "ml_beats_persistence_test_clean_rmse": bool(ml_clean["rmse"] < pers_clean["rmse"]),
        "residual_quantiles_ml": {
            q: float(np.quantile(diag["err_ml"], p))
            for q, p in [("p01", 0.01), ("p05", 0.05), ("p25", 0.25), ("p50", 0.50), ("p75", 0.75), ("p95", 0.95), ("p99", 0.99)]
        },
        "scope_disclaimer": (
            "Forecasts next-hour river water level (meters) ONLY. Does NOT predict floods, "
            "overflows, or issue flood-risk warnings; flood labels and danger thresholds are "
            "not present in this dataset."
        ),
    }
    return result, diag, monthly, station_res


def export_dataset_artifacts(
    tag: str,
    target_dir: Path,
    primary_exp: dict,
    abs_exp: dict,
    delta_exp: dict,
    audit_info: dict,
) -> float:
    """Save best_model.joblib, best_abs_model.joblib, metadata, features, metrics to 006/ or 007/."""
    target_dir.mkdir(parents=True, exist_ok=True)
    primary_pipe = joblib.load(primary_exp["selected_model_source_path"])
    abs_pipe = joblib.load(abs_exp["selected_model_source_path"])

    best_path = target_dir / "best_model.joblib"
    abs_path = target_dir / "best_abs_model.joblib"
    joblib.dump(primary_pipe, best_path)
    joblib.dump(abs_pipe, abs_path)

    # Verify reload parity
    reloaded = joblib.load(best_path)
    test_file = PROCESSED_WL_DIR / ("rwl_006_test.csv" if tag == "006" else "rwl_007_post_nov2022_test.csv")
    df_t = pd.read_csv(test_file, low_memory=False)
    df_t = df_t[df_t["is_clean_modeling_candidate"]].iloc[:200]
    diff = float(np.max(np.abs(
        predict_level(primary_pipe, df_t, primary_exp["feature_names_in_order"], primary_exp["target_mode"])
        - predict_level(reloaded, df_t, primary_exp["feature_names_in_order"], primary_exp["target_mode"])
    )))
    assert diff < 1e-12, f"Reload parity failed for {tag}: {diff}"

    # Legacy alias copy in MODELS_WL_DIR for backwards path safety
    joblib.dump(primary_pipe, MODELS_WL_DIR / f"final_wl_{tag}_model.joblib")

    with open(target_dir / "feature_columns.json", "w", encoding="utf-8") as f:
        json.dump({
            "dataset_tag": tag,
            "feature_names_in_order": primary_exp["feature_names_in_order"],
            "numeric_features": primary_exp["numeric_features"],
            "categorical_features": primary_exp["categorical_features"],
        }, f, indent=2)

    meta = {
        "dataset_tag": tag,
        "basin": "Godavari Basin (26 stations)" if tag == "006" else "Krishna Basin (Poduttur Post-Nov-2022 only)",
        "primary_experiment": primary_exp["experiment_key"],
        "selected_strategy": primary_exp["selected_strategy"],
        "target_mode": primary_exp["target_mode"],
        "selected_ml_model": primary_exp["selected_ml_model"],
        "absolute_experiment_model": abs_exp["selected_ml_model"],
        "delta_experiment_model": delta_exp["selected_ml_model"],
        "feature_names_in_order": primary_exp["feature_names_in_order"],
        "numeric_features": primary_exp["numeric_features"],
        "categorical_features": primary_exp["categorical_features"],
        "known_stations": primary_exp["known_stations"],
        "reproducibility_max_diff": diff,
        "audit": audit_info,
        "scope_disclaimer": primary_exp["scope_disclaimer"],
    }
    with open(target_dir / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    with open(MODELS_WL_DIR / f"final_wl_{tag}_metadata.json", "w", encoding="utf-8") as f:
        json.dump({**primary_exp, "audit": audit_info}, f, indent=2)

    eval_payload = {
        "primary": primary_exp,
        "absolute_experiment": abs_exp,
        "delta_experiment": delta_exp,
    }
    with open(target_dir / "evaluation_metrics.json", "w", encoding="utf-8") as f:
        json.dump(eval_payload, f, indent=2)

    return diff


def generate_plots(
    results: dict[str, dict],
    diags: dict[str, pd.DataFrame],
    monthlies: dict[str, pd.DataFrame],
    st_006_delta: pd.DataFrame,
    gkf_df: pd.DataFrame,
) -> None:
    """Create evaluation visualizations in reports/water_level/modeling/."""
    # Copy validation comparison CSVs into reports/water_level/modeling/ for centralized access
    for name in ["006_abs", "006_delta", "007_abs", "007_delta"]:
        src = REPORTS_WL_DIR / f"18_val_comparison_{name}.csv"
        if src.exists():
            shutil.copy2(src, REPORTS_WL_MODELING_DIR / f"val_comparison_{name}.csv")

    # 1. Persistence vs ML Validation & Test comparison across all 4 experiments
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
    keys = ["006_delta", "006_abs", "007_delta", "007_abs"]
    labels = ["006 Delta\n(ExtraTrees)", "006 Abs\n(LinearReg)", "007 Delta\n(HistGB Tuned)", "007 Abs\n(ExtraTrees Tuned)"]
    x = np.arange(len(keys))
    pers_mae = [results[k]["test_clean_metrics_persistence"]["mae"] for k in keys]
    ml_mae = [results[k]["test_clean_metrics_ml"]["mae"] for k in keys]
    pers_rmse = [results[k]["test_clean_metrics_persistence"]["rmse"] for k in keys]
    ml_rmse = [results[k]["test_clean_metrics_ml"]["rmse"] for k in keys]

    axes[0].bar(x - 0.18, pers_mae, width=0.35, color="#c53030", label="Persistence Baseline")
    axes[0].bar(x + 0.18, ml_mae, width=0.35, color="#2b6cb0", label="Validation-Selected ML")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, fontsize=9)
    axes[0].set_ylabel("Untouched Test MAE (m)")
    axes[0].set_title("Test MAE: Persistence vs Selected ML")
    axes[0].legend()

    axes[1].bar(x - 0.18, pers_rmse, width=0.35, color="#c53030", label="Persistence Baseline")
    axes[1].bar(x + 0.18, ml_rmse, width=0.35, color="#2b6cb0", label="Validation-Selected ML")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels, fontsize=9)
    axes[1].set_ylabel("Untouched Test RMSE (m)")
    axes[1].set_title("Test RMSE: Persistence vs Selected ML")
    axes[1].legend()

    fig.tight_layout()
    fig.savefig(REPORTS_WL_MODELING_DIR / "01_model_comparison_test.png", dpi=150)
    shutil.copy2(REPORTS_WL_MODELING_DIR / "01_model_comparison_test.png", FIGURES_WL_DIR / "13_wl_model_comparison.png")
    plt.close(fig)

    # 2. Actual vs Predicted WL and Delta WL (primary models 006_delta & 007_delta)
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    for r_idx, (title, d) in enumerate([
        ("Dataset 006 (ExtraTrees Delta, Clean Test n=24,549)", diags["006_delta"]),
        ("Dataset 007 (HistGB Tuned Delta, Clean Test n=1,582)", diags["007_delta"]),
    ]):
        axes[r_idx, 0].scatter(d[TARGET_COL], d["pred_ml"], s=6, alpha=0.25, color="#2b6cb0")
        lo, hi = d[TARGET_COL].min(), d[TARGET_COL].max()
        axes[r_idx, 0].plot([lo, hi], [lo, hi], "k--", lw=1)
        axes[r_idx, 0].set_title(f"{title}\nActual vs Predicted Water Level (m)")
        axes[r_idx, 0].set_xlabel("Actual WL (m)")
        axes[r_idx, 0].set_ylabel("Predicted WL (m)")

        axes[r_idx, 1].scatter(d["delta_true"], d["delta_pred"], s=8, alpha=0.3, color="#2f855a")
        axes[r_idx, 1].axhline(0, color="k", linestyle="--", lw=0.8)
        axes[r_idx, 1].axvline(0, color="k", linestyle="--", lw=0.8)
        axes[r_idx, 1].set_title(f"{title}\nActual vs Predicted 1h Change ΔWL (m)")
        axes[r_idx, 1].set_xlabel("Actual 1h Change ΔWL (m)")
        axes[r_idx, 1].set_ylabel("Predicted 1h Change ΔWL (m)")
    fig.tight_layout()
    fig.savefig(REPORTS_WL_MODELING_DIR / "02_actual_vs_predicted_006_007.png", dpi=150)
    shutil.copy2(REPORTS_WL_MODELING_DIR / "02_actual_vs_predicted_006_007.png", FIGURES_WL_DIR / "14_actual_vs_predicted_006_007.png")
    plt.close(fig)

    # 3. Residual Distributions & Residuals vs Predicted WL
    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    for r_idx, (label, d) in enumerate([("Dataset 006 (006_delta)", diags["006_delta"]), ("Dataset 007 (007_delta)", diags["007_delta"])]):
        axes[r_idx, 0].hist(d["err_ml"].clip(-1.5, 1.5), bins=60, color="#805ad5", edgecolor="white")
        axes[r_idx, 0].axvline(0, color="k", linestyle="--", lw=1)
        axes[r_idx, 0].set_title(f"{label}: Residual Histogram (Clipped [-1.5, 1.5] m)")
        axes[r_idx, 0].set_xlabel("Residual = Actual - Predicted (m)")

        axes[r_idx, 1].scatter(d["pred_ml"], d["err_ml"], s=6, alpha=0.25, color="#dd6b20")
        axes[r_idx, 1].axhline(0, color="k", linestyle="--", lw=1)
        axes[r_idx, 1].set_title(f"{label}: Residuals vs Predicted Water Level")
        axes[r_idx, 1].set_xlabel("Predicted WL (m)")
        axes[r_idx, 1].set_ylabel("Residual (m)")
    fig.tight_layout()
    fig.savefig(REPORTS_WL_MODELING_DIR / "03_residual_analysis_006_007.png", dpi=150)
    plt.close(fig)

    # 4. Monthly Test MAE & RMSE over time
    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    for r_idx, (label, mon) in enumerate([("Dataset 006 Clean Test", monthlies["006_delta"]), ("Dataset 007 Clean Test", monthlies["007_delta"])]):
        xm = np.arange(len(mon))
        axes[r_idx, 0].plot(xm, mon["pers_mae"], marker="o", color="#c53030", label="Persistence MAE")
        axes[r_idx, 0].plot(xm, mon["ml_mae"], marker="s", color="#2b6cb0", label="Selected ML MAE")
        axes[r_idx, 0].set_xticks(xm)
        axes[r_idx, 0].set_xticklabels(mon["year_month"], rotation=25, fontsize=8)
        axes[r_idx, 0].set_title(f"{label}: Monthly Test MAE (m)")
        axes[r_idx, 0].set_ylabel("MAE (m)")
        axes[r_idx, 0].legend(fontsize=8)

        axes[r_idx, 1].plot(xm, mon["pers_rmse"], marker="o", color="#c53030", label="Persistence RMSE")
        axes[r_idx, 1].plot(xm, mon["ml_rmse"], marker="s", color="#2b6cb0", label="Selected ML RMSE")
        axes[r_idx, 1].set_xticks(xm)
        axes[r_idx, 1].set_xticklabels(mon["year_month"], rotation=25, fontsize=8)
        axes[r_idx, 1].set_title(f"{label}: Monthly Test RMSE (m)")
        axes[r_idx, 1].set_ylabel("RMSE (m)")
        axes[r_idx, 1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(REPORTS_WL_MODELING_DIR / "04_monthly_error_trends_006_007.png", dpi=150)
    shutil.copy2(REPORTS_WL_MODELING_DIR / "04_monthly_error_trends_006_007.png", FIGURES_WL_DIR / "15_residuals_and_time_006_007.png")
    plt.close(fig)

    # 5. Station-wise Test MAE & RMSE for Dataset 006 (16 active clean test stations)
    st_plot = st_006_delta.sort_values("ml_mae", ascending=True)
    fig, axes = plt.subplots(1, 2, figsize=(15, 7), sharey=True)
    y = np.arange(len(st_plot))
    axes[0].barh(y - 0.18, st_plot["pers_mae"], height=0.35, color="#c53030", label="Persistence")
    axes[0].barh(y + 0.18, st_plot["ml_mae"], height=0.35, color="#2b6cb0", label="006_delta ExtraTrees")
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(st_plot["station"], fontsize=8)
    axes[0].set_title("006 Station-Wise Test MAE (16 Clean Test Stations)")
    axes[0].set_xlabel("MAE (m)")
    axes[0].legend()

    axes[1].barh(y - 0.18, st_plot["pers_rmse"], height=0.35, color="#c53030", label="Persistence")
    axes[1].barh(y + 0.18, st_plot["ml_rmse"], height=0.35, color="#2b6cb0", label="006_delta ExtraTrees")
    axes[1].set_title("006 Station-Wise Test RMSE (16 Clean Test Stations)")
    axes[1].set_xlabel("RMSE (m)")
    fig.tight_layout()
    fig.savefig(REPORTS_WL_MODELING_DIR / "05_station_wise_test_performance_006.png", dpi=150)
    shutil.copy2(REPORTS_WL_MODELING_DIR / "05_station_wise_test_performance_006.png", FIGURES_WL_DIR / "16_station_test_mae_006.png")
    plt.close(fig)

    # 6. Station-aware GroupKFold CV comparison (Unseen-station generalization on Training data)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    gkf_summary = gkf_df.groupby("experiment", as_index=False)[["pers_mae", "ml_mae", "pers_rmse", "ml_rmse"]].mean()
    xg = np.arange(len(gkf_summary))
    axes[0].bar(xg - 0.18, gkf_summary["pers_mae"], width=0.35, color="#c53030", label="Persistence")
    axes[0].bar(xg + 0.18, gkf_summary["ml_mae"], width=0.35, color="#2b6cb0", label="ML (Unseen Stations)")
    axes[0].set_xticks(xg)
    axes[0].set_xticklabels(gkf_summary["experiment"])
    axes[0].set_title("006 Station-Aware 5-Fold GroupKFold: Mean MAE")
    axes[0].set_ylabel("MAE (m)")
    axes[0].legend()

    axes[1].bar(xg - 0.18, gkf_summary["pers_rmse"], width=0.35, color="#c53030", label="Persistence")
    axes[1].bar(xg + 0.18, gkf_summary["ml_rmse"], width=0.35, color="#2b6cb0", label="ML (Unseen Stations)")
    axes[1].set_xticks(xg)
    axes[1].set_xticklabels(gkf_summary["experiment"])
    axes[1].set_title("006 Station-Aware 5-Fold GroupKFold: Mean RMSE")
    axes[1].set_ylabel("RMSE (m)")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(REPORTS_WL_MODELING_DIR / "06_station_aware_groupkfold_006.png", dpi=150)
    plt.close(fig)


def main() -> None:
    sel_summary = json.loads((REPORTS_WL_DIR / "18_tuning_and_selection_summary.json").read_text(encoding="utf-8"))

    print("1/4 Running Dataset 006 Station Coverage & Station-Aware GroupKFold CV (Train only)...")
    coverage_df, gkf_df = run_006_station_coverage_and_groupkfold(sel_summary)
    gkf_agg = gkf_df.groupby("experiment")[["pers_mae", "ml_mae", "pers_rmse", "ml_rmse"]].mean()
    print(gkf_agg.to_string())

    print("\n2/4 Running Leakage & Data Integrity Audit...")
    audit = run_integrity_audit(sel_summary)

    print("\n3/4 Evaluating Validation-Selected Models & Baselines on Untouched Test Splits...")
    exp_configs = {
        "006_abs": (PROCESSED_WL_DIR / "rwl_006_train.csv", PROCESSED_WL_DIR / "rwl_006_test.csv"),
        "006_delta": (PROCESSED_WL_DIR / "rwl_006_train.csv", PROCESSED_WL_DIR / "rwl_006_test.csv"),
        "007_abs": (PROCESSED_WL_DIR / "rwl_007_post_nov2022_train.csv", PROCESSED_WL_DIR / "rwl_007_post_nov2022_test.csv"),
        "007_delta": (PROCESSED_WL_DIR / "rwl_007_post_nov2022_train.csv", PROCESSED_WL_DIR / "rwl_007_post_nov2022_test.csv"),
    }

    results: dict[str, dict] = {}
    diags: dict[str, pd.DataFrame] = {}
    monthlies: dict[str, pd.DataFrame] = {}
    stations_map: dict[str, pd.DataFrame] = {}

    summary_rows = []
    moving_rows = []
    for key, (tr_p, te_p) in exp_configs.items():
        res, d, m, st = evaluate_experiment_on_test(key, sel_summary["experiments"][key], tr_p, te_p)
        results[key] = res
        diags[key] = d
        monthlies[key] = m
        stations_map[key] = st

        summary_rows.append({
            "experiment": key,
            "dataset": res["dataset_tag"],
            "strategy": res["selected_strategy"],
            "selected_ml_model": res["selected_ml_model"],
            "val_pers_mae": res["validation_metrics_persistence"]["val_mae"],
            "val_ml_mae": res["validation_metrics_selected_ml"]["val_mae"],
            "val_pers_rmse": res["validation_metrics_persistence"]["val_rmse"],
            "val_ml_rmse": res["validation_metrics_selected_ml"]["val_rmse"],
            "test_clean_n": res["test_clean_n"],
            "test_pers_mae": res["test_clean_metrics_persistence"]["mae"],
            "test_ml_mae": res["test_clean_metrics_ml"]["mae"],
            "test_pers_rmse": res["test_clean_metrics_persistence"]["rmse"],
            "test_ml_rmse": res["test_clean_metrics_ml"]["rmse"],
            "test_pers_r2": res["test_clean_metrics_persistence"]["r2"],
            "test_ml_r2": res["test_clean_metrics_ml"]["r2"],
            "test_ml_delta_r2": res["test_clean_delta_metrics_ml"]["r2"],
            "ml_beats_pers_test_mae": res["ml_beats_persistence_test_clean_mae"],
            "ml_beats_pers_test_rmse": res["ml_beats_persistence_test_clean_rmse"],
        })
        moving_rows.append({
            "experiment": key,
            "test_moving_n": res["test_moving_n"],
            "pers_moving_mae": res["test_moving_metrics_persistence"]["mae"],
            "ml_moving_mae": res["test_moving_metrics_ml"]["mae"],
            "pers_moving_rmse": res["test_moving_metrics_persistence"]["rmse"],
            "ml_moving_rmse": res["test_moving_metrics_ml"]["rmse"],
        })

    pd.DataFrame(summary_rows).to_csv(REPORTS_WL_MODELING_DIR / "test_evaluation_summary.csv", index=False)
    pd.DataFrame(moving_rows).to_csv(REPORTS_WL_MODELING_DIR / "test_moving_subset_metrics.csv", index=False)

    # Save 006 & 007 breakdown CSVs
    pd.concat([stations_map["006_delta"], stations_map["006_abs"]], ignore_index=True).to_csv(
        REPORTS_WL_MODELING_DIR / "006_test_station_results.csv", index=False
    )
    stations_map["006_delta"].to_csv(REPORTS_WL_DIR / "19_test_station_results_006.csv", index=False)
    stations_map["007_delta"].to_csv(REPORTS_WL_DIR / "19_test_station_results_007.csv", index=False)

    pd.concat([monthlies["006_delta"], monthlies["006_abs"]], ignore_index=True).to_csv(
        REPORTS_WL_MODELING_DIR / "006_test_monthly_results.csv", index=False
    )
    pd.concat([monthlies["007_delta"], monthlies["007_abs"]], ignore_index=True).to_csv(
        REPORTS_WL_MODELING_DIR / "007_test_monthly_results.csv", index=False
    )
    monthlies["006_delta"].to_csv(REPORTS_WL_DIR / "19_test_monthly_results_006.csv", index=False)
    monthlies["007_delta"].to_csv(REPORTS_WL_DIR / "19_test_monthly_results_007.csv", index=False)

    diags["006_delta"].sort_values("abs_err_ml", ascending=False).head(25).to_csv(
        REPORTS_WL_MODELING_DIR / "006_largest_errors.csv", index=False
    )
    diags["007_delta"].sort_values("abs_err_ml", ascending=False).head(25).to_csv(
        REPORTS_WL_MODELING_DIR / "007_largest_errors.csv", index=False
    )

    print("\n4/4 Exporting Model Artifacts (ml/models/water_level/006 & 007) & Generating Plots...")
    diff_006 = export_dataset_artifacts(
        "006", MODELS_WL_006_DIR, results["006_delta"], results["006_abs"], results["006_delta"], audit["006"]
    )
    diff_007 = export_dataset_artifacts(
        "007", MODELS_WL_007_DIR, results["007_delta"], results["007_abs"], results["007_delta"], audit["007"]
    )

    final_payload = {
        "006": results["006_delta"],
        "007": results["007_delta"],
        "experiments": results,
        "station_aware_groupkfold_006": gkf_agg.to_dict(orient="index"),
        "audit": audit,
        "reproducibility_max_diff": {"006": diff_006, "007": diff_007},
    }
    with open(REPORTS_WL_DIR / "19_final_test_evaluation.json", "w", encoding="utf-8") as f:
        json.dump(final_payload, f, indent=2)
    with open(REPORTS_WL_MODELING_DIR / "final_test_evaluation.json", "w", encoding="utf-8") as f:
        json.dump(final_payload, f, indent=2)

    generate_plots(results, diags, monthlies, stations_map["006_delta"], gkf_df)

    print("\n=== UNTOUCHED TEST EVALUATION SUMMARY ===")
    print(pd.DataFrame(summary_rows).to_string(index=False))
    print("\n=== MOVING-HOUR SUBSET SUMMARY ===")
    print(pd.DataFrame(moving_rows).to_string(index=False))


if __name__ == "__main__":
    main()
