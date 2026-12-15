"""Next-Hour Water-Level Prediction Script — Dataset 006 (Godavari Basin, 26 Stations).

Loads the validated Dataset 006 forecasting model and metadata from
`ml/models/water_level/006/`, strictly validates inputs (station identity,
measurement regime, 25 consecutive hourly readings [t-24h, ..., t], and exact
training feature schema), and returns:
  - predicted next-hour water level (m)
  - predicted 1-hour change ΔWL (m)
  - persistence baseline (m)
  - station & applicable measurement regime notes

IMPORTANT: Forecasts next-hour water level (m) ONLY. Does NOT predict floods,
overflows, or issue flood-risk warnings.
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
from config import MODELS_WL_006_DIR, PROCESSED_WL_DIR


def load_artifacts_006(use_abs_model: bool = False) -> tuple[object, dict, list[str]]:
    """Load saved pipeline, metadata, and exact training feature column order."""
    model_name = "best_abs_model.joblib" if use_abs_model else "best_model.joblib"
    model_path = MODELS_WL_006_DIR / model_name
    meta_path = MODELS_WL_006_DIR / "model_metadata.json"
    feat_path = MODELS_WL_006_DIR / "feature_columns.json"
    if not model_path.exists() or not meta_path.exists() or not feat_path.exists():
        raise FileNotFoundError(
            f"Dataset 006 artifacts not found in {MODELS_WL_006_DIR}. Run 19_model_evaluation.py first."
        )
    pipe = joblib.load(model_path)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    feats = json.loads(feat_path.read_text(encoding="utf-8"))["feature_names_in_order"]
    return pipe, meta, feats


def build_features_006(
    station: str,
    latitude: float,
    longitude: float,
    mean_sea_level: float,
    timestamp_str: str,
    hourly_history_25h: list[float],
    metadata: dict,
    ordered_cols: list[str],
) -> tuple[pd.DataFrame, list[str]]:
    """Construct exact training-schema feature row from 25 consecutive hourly readings."""
    warnings: list[str] = []

    if not station or not str(station).strip():
        raise ValueError("`station` must be a non-empty station name.")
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
    if not all(np.isfinite([latitude, longitude, mean_sea_level])):
        raise ValueError("`latitude`, `longitude`, and `mean_sea_level` must be finite.")

    ts = pd.to_datetime(timestamp_str, errors="coerce")
    if pd.isna(ts):
        raise ValueError(f"Could not parse timestamp '{timestamp_str}'.")

    if station not in metadata.get("known_stations", []):
        warnings.append(
            f"Station '{station}' was unseen during 006 training; OneHotEncoder treats it as unknown."
        )
    if np.any(vals < 5.0):
        warnings.append(
            "One or more readings are < 5.0 m (`flag_lt_5m_regime`). Confirm gauge-depth vs "
            "elevation datum; absolute-level prediction should NOT mix <5 m and >=5 m regimes."
        )
    if np.max(np.abs(np.diff(vals))) > 10.0:
        warnings.append("24h input contains a 1h jump > 10.0 m (possible telemetry spike/datum jump).")
    if len(np.unique(vals)) == 1:
        warnings.append("All 25 hourly inputs are identical (>=24h flatline; possible sensor freeze).")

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
        "latitude": float(latitude),
        "longitude": float(longitude),
        "mean_sea_level": float(mean_sea_level),
        "station": str(station),
    }

    missing_cols = [c for c in ordered_cols if c not in row]
    if missing_cols:
        raise ValueError(f"Constructed feature row is missing required columns: {missing_cols}")

    return pd.DataFrame([{c: row[c] for c in ordered_cols}]), warnings


def validate_feature_dataframe_006(df: pd.DataFrame, ordered_cols: list[str], num_cols: list[str]) -> None:
    """Validate an externally provided DataFrame matches Dataset 006 training schema."""
    missing = [c for c in ordered_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Input DataFrame missing required feature columns: {missing}")
    if len(df) == 0:
        raise ValueError("Input DataFrame must contain at least 1 row.")
    vals = df[num_cols].to_numpy(dtype=float)
    if not np.all(np.isfinite(vals)):
        raise ValueError("Numeric input columns contain NaN or infinite values.")


def predict_006(
    station: str,
    latitude: float,
    longitude: float,
    mean_sea_level: float,
    timestamp_str: str,
    hourly_history_25h: list[float],
    use_abs_model: bool = False,
) -> dict:
    """Validate inputs and forecast next-hour water level for Dataset 006."""
    pipe, meta, ordered_cols = load_artifacts_006(use_abs_model=use_abs_model)
    X, warnings = build_features_006(
        station, latitude, longitude, mean_sea_level, timestamp_str, hourly_history_25h, meta, ordered_cols
    )
    target_mode = "absolute" if use_abs_model else meta["target_mode"]
    model_label = meta["absolute_experiment_model"] if use_abs_model else meta["selected_ml_model"]

    raw_pred = float(pipe.predict(X)[0])
    wl_curr = float(X["wl_current"].iloc[0])
    pred_wl = (wl_curr + raw_pred) if target_mode == "delta" else raw_pred
    regime = "<5m gauge-depth regime (flagged)" if np.any(np.asarray(hourly_history_25h) < 5.0) else ">=5m compatible regime"

    return {
        "dataset": "006 (Godavari Basin)",
        "model": model_label,
        "target_mode": target_mode,
        "station": station,
        "applicable_regime": regime,
        "timestamp": timestamp_str,
        "current_water_level_m": round(wl_curr, 4),
        "predicted_next_hour_water_level_m": round(pred_wl, 4),
        "predicted_1h_change_m": round(pred_wl - wl_curr, 4),
        "persistence_baseline_m": round(wl_curr, 4),
        "warnings": warnings,
        "scope_disclaimer": meta["scope_disclaimer"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Dataset 006 Next-Hour Water-Level Predictor.")
    parser.add_argument("--demo", action="store_true", help="Run verified demo on clean Test row + history parity check.")
    parser.add_argument("--abs-model", action="store_true", help="Use secondary absolute-level LinearRegression model.")
    args = parser.parse_args()

    if not args.demo:
        parser.error("Use --demo or import predict_006() in Python.")

    pipe, meta, ordered_cols = load_artifacts_006(use_abs_model=args.abs_model)
    test_df = pd.read_csv(PROCESSED_WL_DIR / "rwl_006_test.csv", low_memory=False)
    clean_df = test_df[test_df["is_clean_modeling_candidate"]].copy()
    sample = clean_df.iloc[[0]]

    validate_feature_dataframe_006(sample, ordered_cols, meta["numeric_features"])
    raw_pred = float(pipe.predict(sample[ordered_cols])[0])
    wl_curr = float(sample["wl_current"].iloc[0])
    target_mode = "absolute" if args.abs_model else meta["target_mode"]
    pred_wl = (wl_curr + raw_pred) if target_mode == "delta" else raw_pred

    # Also test history-based prediction on a real 25-hour consecutive sequence
    ts_end = pd.to_datetime(sample["timestamp"].iloc[0])
    st_name = str(sample["station"].iloc[0])
    proc_df = pd.read_csv(PROCESSED_WL_DIR / "rwl_006_processed.csv", low_memory=False)
    proc_df["timestamp"] = pd.to_datetime(proc_df["timestamp"])
    st_hist = proc_df[
        (proc_df["station"] == st_name)
        & (proc_df["timestamp"] >= ts_end - pd.Timedelta(hours=24))
        & (proc_df["timestamp"] <= ts_end)
    ].sort_values("timestamp")

    hist_vals = st_hist["water_level_m"].to_numpy(dtype=float).tolist()
    hist_res = predict_006(
        station=st_name,
        latitude=float(sample["latitude"].iloc[0]),
        longitude=float(sample["longitude"].iloc[0]),
        mean_sea_level=float(sample["mean_sea_level"].iloc[0]),
        timestamp_str=str(ts_end),
        hourly_history_25h=hist_vals,
        use_abs_model=args.abs_model,
    )
    hist_res["actual_next_hour_water_level_m"] = round(float(sample["Target_Next_Hour_Water_Level"].iloc[0]), 4)
    hist_res["parity_diff_vs_feature_row"] = round(abs(hist_res["predicted_next_hour_water_level_m"] - round(pred_wl, 4)), 6)
    print(json.dumps(hist_res, indent=2))


if __name__ == "__main__":
    main()
