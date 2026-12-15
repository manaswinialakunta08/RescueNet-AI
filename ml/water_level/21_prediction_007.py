"""Next-Hour Water-Level Prediction Script — Dataset 007 (Poduttur Post-Nov 2022).

Loads the validated Dataset 007 forecasting model and metadata from
`ml/models/water_level/007/`, strictly validates inputs (Poduttur station check,
Post-November-2022 measurement regime check, 25 consecutive hourly readings
[t-24h, ..., t], and exact training feature schema), and returns:
  - predicted next-hour water level (m)
  - predicted 1-hour change ΔWL (m)
  - persistence baseline (m)
  - applicable measurement regime notes

IMPORTANT: Forecasts next-hour water level (m) ONLY for the Poduttur Post-Nov-2022
measurement regime. Does NOT predict floods, overflows, or issue flood-risk warnings.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import MODELS_WL_007_DIR, PROCESSED_WL_DIR

PODUTTUR_SHIFT_START = pd.Timestamp("2022-11-12 17:00:00")


def load_artifacts_007(use_abs_model: bool = False) -> tuple[object, dict, list[str]]:
    """Load saved pipeline, metadata, and exact training feature column order."""
    model_name = "best_abs_model.joblib" if use_abs_model else "best_model.joblib"
    model_path = MODELS_WL_007_DIR / model_name
    meta_path = MODELS_WL_007_DIR / "model_metadata.json"
    feat_path = MODELS_WL_007_DIR / "feature_columns.json"
    if not model_path.exists() or not meta_path.exists() or not feat_path.exists():
        raise FileNotFoundError(
            f"Dataset 007 artifacts not found in {MODELS_WL_007_DIR}. Run 19_model_evaluation.py first."
        )
    pipe = joblib.load(model_path)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    feats = json.loads(feat_path.read_text(encoding="utf-8"))["feature_names_in_order"]
    return pipe, meta, feats


def build_features_007(
    station: str,
    timestamp_str: str,
    hourly_history_25h: list[float],
    ordered_cols: list[str],
) -> tuple[pd.DataFrame, list[str]]:
    """Construct exact training-schema feature row for Poduttur Post-Nov 2022."""
    warnings: list[str] = []

    if str(station).strip() != "Poduttur":
        raise ValueError(
            f"Dataset 007 model is strictly a single-station model for 'Poduttur' (got '{station}')."
        )
    if len(hourly_history_25h) != 25:
        raise ValueError(
            f"`hourly_history_25h` must contain exactly 25 consecutive hourly values "
            f"[t-24h, ..., t] (got {len(hourly_history_25h)})."
        )
    vals = np.asarray(hourly_history_25h, dtype=float)
    if not np.all(np.isfinite(vals)):
        raise ValueError("`hourly_history_25h` contains NaN or infinite values.")
    if np.any(vals <= 0.0) or np.any(vals > 10000.0):
        raise ValueError("Water-level readings must fall in (0, 10000] meters.")

    ts = pd.to_datetime(timestamp_str, errors="coerce")
    if pd.isna(ts):
        raise ValueError(f"Could not parse timestamp '{timestamp_str}'.")

    if ts < PODUTTUR_SHIFT_START:
        raise ValueError(
            f"Timestamp {ts} falls in the pre-November-2022 regime (median ~0.62 m). "
            f"This model applies ONLY to the post-November-2022 regime (>= {PODUTTUR_SHIFT_START})."
        )
    if np.any(vals < 100.0):
        raise ValueError(
            "Input readings < 100.0 m belong to the incompatible pre-November-2022 regime (~0-2 m). "
            "Do NOT pass pre-shift readings or mix measurement regimes."
        )
    if np.any(vals < 535.0) or np.any(vals > 550.0):
        warnings.append(
            "One or more input readings lie outside the clean post-Nov-2022 modeling envelope "
            "(536.63-544.79 m); extrapolation reliability is degraded."
        )
    if np.max(np.abs(np.diff(vals))) > 5.0:
        warnings.append("24h input contains a 1h jump > 5.0 m (possible sensor glitch).")
    if len(np.unique(vals)) == 1:
        warnings.append("All 25 hourly inputs are identical (>=24h flatline; verify sensor status).")

    wl_current = float(vals[24])
    wl_lag_1h = float(vals[23])
    wl_lag_2h = float(vals[22])
    wl_lag_3h = float(vals[21])
    wl_lag_6h = float(vals[18])
    wl_lag_12h = float(vals[12])
    wl_lag_24h = float(vals[0])

    win6 = vals[19:25]
    win24 = vals[1:25]
    hour, day, month, dayofweek = int(ts.hour), int(ts.day), int(ts.month), int(ts.dayofweek)

    row = {
        "wl_current": wl_current,
        "wl_lag_1h": wl_lag_1h,
        "wl_lag_2h": wl_lag_2h,
        "wl_lag_3h": wl_lag_3h,
        "wl_lag_6h": wl_lag_6h,
        "wl_lag_12h": wl_lag_12h,
        "wl_lag_24h": wl_lag_24h,
        "wl_diff_1h": wl_current - wl_lag_1h,
        "wl_diff_3h": wl_current - wl_lag_3h,
        "wl_diff_6h": wl_current - wl_lag_6h,
        "wl_diff_24h": wl_current - wl_lag_24h,
        "rate_of_rise_3h": (wl_current - wl_lag_3h) / 3.0,
        "rate_of_rise_6h": (wl_current - wl_lag_6h) / 6.0,
        "wl_rolling_mean_6h": float(np.mean(win6)),
        "wl_rolling_std_6h": float(np.std(win6, ddof=1)),
        "wl_rolling_min_6h": float(np.min(win6)),
        "wl_rolling_max_6h": float(np.max(win6)),
        "wl_rolling_mean_24h": float(np.mean(win24)),
        "wl_rolling_std_24h": float(np.std(win24, ddof=1)),
        "wl_rolling_min_24h": float(np.min(win24)),
        "wl_rolling_max_24h": float(np.max(win24)),
        "hour": hour,
        "day": day,
        "month": month,
        "dayofweek": dayofweek,
        "hour_sin": float(np.sin(2.0 * np.pi * hour / 24.0)),
        "hour_cos": float(np.cos(2.0 * np.pi * hour / 24.0)),
        "month_sin": float(np.sin(2.0 * np.pi * (month - 1) / 12.0)),
        "month_cos": float(np.cos(2.0 * np.pi * (month - 1) / 12.0)),
        "is_sw_monsoon_jun_sep": int(month in (6, 7, 8, 9)),
    }

    missing_cols = [c for c in ordered_cols if c not in row]
    if missing_cols:
        raise ValueError(f"Constructed feature row is missing required columns: {missing_cols}")

    return pd.DataFrame([{c: row[c] for c in ordered_cols}]), warnings


def validate_feature_dataframe_007(df: pd.DataFrame, ordered_cols: list[str], num_cols: list[str]) -> None:
    """Validate an externally provided DataFrame matches Dataset 007 training schema."""
    missing = [c for c in ordered_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Input DataFrame missing required feature columns: {missing}")
    if len(df) == 0:
        raise ValueError("Input DataFrame must contain at least 1 row.")
    vals = df[num_cols].to_numpy(dtype=float)
    if not np.all(np.isfinite(vals)):
        raise ValueError("Numeric input columns contain NaN or infinite values.")


def predict_007(
    timestamp_str: str,
    hourly_history_25h: list[float],
    station: str = "Poduttur",
    use_abs_model: bool = False,
) -> dict:
    """Validate inputs and forecast next-hour water level for Poduttur Post-Nov 2022."""
    pipe, meta, ordered_cols = load_artifacts_007(use_abs_model=use_abs_model)
    X, warnings = build_features_007(station, timestamp_str, hourly_history_25h, ordered_cols)
    target_mode = "absolute" if use_abs_model else meta["target_mode"]
    model_label = meta["absolute_experiment_model"] if use_abs_model else meta["selected_ml_model"]

    raw_pred = float(pipe.predict(X)[0])
    wl_curr = float(X["wl_current"].iloc[0])
    pred_wl = (wl_curr + raw_pred) if target_mode == "delta" else raw_pred

    return {
        "dataset": "007 (Krishna Basin — Poduttur)",
        "model": model_label,
        "target_mode": target_mode,
        "station": station,
        "applicable_regime": "Post-November-2022 Poduttur regime ONLY (536.6-544.8 m clean envelope; unverified datum)",
        "timestamp": timestamp_str,
        "current_water_level_m": round(wl_curr, 4),
        "predicted_next_hour_water_level_m": round(pred_wl, 4),
        "predicted_1h_change_m": round(pred_wl - wl_curr, 4),
        "persistence_baseline_m": round(wl_curr, 4),
        "warnings": warnings,
        "scope_disclaimer": meta["scope_disclaimer"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Dataset 007 Next-Hour Water-Level Predictor (Poduttur).")
    parser.add_argument("--demo", action="store_true", help="Run verified demo on clean Test row + history parity check.")
    parser.add_argument("--abs-model", action="store_true", help="Use secondary absolute-level ExtraTrees_Tuned model.")
    args = parser.parse_args()

    if not args.demo:
        parser.error("Use --demo or import predict_007() in Python.")

    pipe, meta, ordered_cols = load_artifacts_007(use_abs_model=args.abs_model)
    test_df = pd.read_csv(PROCESSED_WL_DIR / "rwl_007_post_nov2022_test.csv", low_memory=False)
    clean_df = test_df[test_df["is_clean_modeling_candidate"]].copy()
    sample = clean_df.iloc[[0]]

    validate_feature_dataframe_007(sample, ordered_cols, meta["numeric_features"])
    raw_pred = float(pipe.predict(sample[ordered_cols])[0])
    wl_curr = float(sample["wl_current"].iloc[0])
    target_mode = "absolute" if args.abs_model else meta["target_mode"]
    pred_wl = (wl_curr + raw_pred) if target_mode == "delta" else raw_pred

    ts_end = pd.to_datetime(sample["timestamp"].iloc[0])
    proc_df = pd.read_csv(PROCESSED_WL_DIR / "rwl_007_processed.csv", low_memory=False)
    proc_df["timestamp"] = pd.to_datetime(proc_df["timestamp"])
    st_hist = proc_df[
        (proc_df["timestamp"] >= ts_end - pd.Timedelta(hours=24))
        & (proc_df["timestamp"] <= ts_end)
    ].sort_values("timestamp")

    hist_vals = st_hist["water_level_m"].to_numpy(dtype=float).tolist()
    hist_res = predict_007(
        timestamp_str=str(ts_end),
        hourly_history_25h=hist_vals,
        station="Poduttur",
        use_abs_model=args.abs_model,
    )
    hist_res["actual_next_hour_water_level_m"] = round(float(sample["Target_Next_Hour_Water_Level"].iloc[0]), 4)
    hist_res["parity_diff_vs_feature_row"] = round(abs(hist_res["predicted_next_hour_water_level_m"] - round(pred_wl, 4)), 6)
    print(json.dumps(hist_res, indent=2))


if __name__ == "__main__":
    main()
