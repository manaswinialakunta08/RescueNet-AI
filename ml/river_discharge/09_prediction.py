"""Phase 9: Reproducible Next-Day River Discharge Prediction Script.

Loads model artifacts from `ml/models/river_discharge/`, strictly validates station
identity ('BAYYARAM' only — rejects unsupported sparse monthly stations and warns/rejects
'VARDHAMANKOT' all-zero series), checks required date continuity [t-1d, t], non-negative
finite discharge (m3/sec), constructs exact training-schema causal features, and returns:
  - next_day_prediction_date (t + 1 day)
  - predicted next-day discharge (m3/sec)
  - persistence baseline (m3/sec)
  - station metadata, unit, regime warnings, and non-flood scope disclaimer.

Supports both the validation-selected primary model (ABS GradientBoosting_Tuned) and
optional `--delta-model` (DELTA DecisionTree_Tuned).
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
from config import DISCHARGE_UNIT, MODELS_RD_DIR, PROCESSED_RD_DIR

SUPPORTED_STATION = "BAYYARAM"
SPARSE_MONTHLY_STATIONS = {"BUTARAM", "MANDALAPADU", "MANGAPET", "PRODDATUR"}
ALL_ZERO_STATIONS = {"VARDHAMANKOT", "BUTARAM", "PRODDATUR"}


def load_discharge_artifacts(use_delta_model: bool = False) -> tuple[object, dict, list[str], dict]:
    model_file = "best_delta_model.joblib" if use_delta_model else "best_model.joblib"
    model_path = MODELS_RD_DIR / model_file
    meta_path = MODELS_RD_DIR / "model_metadata.json"
    feat_path = MODELS_RD_DIR / "feature_columns.json"
    st_path = MODELS_RD_DIR / "station_info.json"
    for p in (model_path, meta_path, feat_path, st_path):
        if not p.exists():
            raise FileNotFoundError(f"Required artifact missing: {p}. Run 08_model_evaluation.py first.")

    pipe = joblib.load(model_path)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    feats = json.loads(feat_path.read_text(encoding="utf-8"))["feature_columns_in_order"]
    st_info = json.loads(st_path.read_text(encoding="utf-8"))
    return pipe, meta, feats, st_info


def build_features_from_history(
    station: str,
    daily_records: list[dict],
    ordered_cols: list[str],
    meta: dict,
) -> tuple[pd.DataFrame, dict, list[str]]:
    """Validate station & ordered daily records, returning exact 1-row DataFrame."""
    warnings: list[str] = []
    st_norm = str(station).strip().upper()
    if not st_norm:
        raise ValueError("`station` must be a non-empty string.")
    if st_norm in SPARSE_MONTHLY_STATIONS:
        raise ValueError(
            f"Station '{st_norm}' is an irregular/monthly station with 0 consecutive daily "
            f"pairs; next-day forecasting is unsupported."
        )
    if st_norm in ALL_ZERO_STATIONS:
        raise ValueError(
            f"Station '{st_norm}' recorded 0.0 m3/sec across 100% of historical observations; "
            f"statistical discharge forecasting is unsupported."
        )
    if st_norm != SUPPORTED_STATION:
        raise ValueError(
            f"Unsupported/unknown station '{st_norm}'. Only '{SUPPORTED_STATION}' is supported."
        )

    if not isinstance(daily_records, list) or len(daily_records) < 2:
        raise ValueError(
            "Insufficient history: at least 2 consecutive daily observations [t-1d, t] are required."
        )

    hist = pd.DataFrame(daily_records)
    if "date" not in hist.columns or "discharge_m3_s" not in hist.columns:
        raise ValueError("Each history record must contain `'date'` and `'discharge_m3_s'` keys.")

    hist["obs_date"] = pd.to_datetime(hist["date"], errors="coerce")
    if hist["obs_date"].isna().any():
        raise ValueError("Invalid date format found in `daily_records`; expected YYYY-MM-DD.")
    hist["obs_date"] = hist["obs_date"].dt.normalize()

    if hist["obs_date"].duplicated().any():
        raise ValueError("Duplicate dates detected in `daily_records`. Provide at most 1 value per date.")

    hist["discharge_m3_s"] = pd.to_numeric(hist["discharge_m3_s"], errors="coerce")
    vals = hist["discharge_m3_s"].to_numpy(dtype=float)
    if not np.all(np.isfinite(vals)):
        raise ValueError("Discharge values contain NaN or infinite entries.")
    if np.any(vals < 0.0):
        raise ValueError("Negative discharge is physically invalid (< 0 m3/sec).")
    if np.any(vals > 10000.0):
        raise ValueError("Discharge > 10,000 m3/sec exceeds plausible Munneru tributary bounds.")

    hist = hist.sort_values("obs_date").reset_index(drop=True)
    target_origin = hist["obs_date"].iloc[-1]
    prev_day = target_origin - pd.Timedelta(days=1)
    if prev_day not in set(hist["obs_date"]):
        raise ValueError(
            f"Missing consecutive previous day {prev_day.date()} required for lag-1 feature before {target_origin.date()}."
        )

    q_by_date = dict(zip(hist["obs_date"], hist["discharge_m3_s"]))
    q_current = float(q_by_date[target_origin])
    q_lag_1d = float(q_by_date[prev_day])

    if q_current > float(meta["train_max_target_m3_s"]):
        warnings.append(
            f"Input q_current ({q_current:.2f} m3/sec) exceeds Training maximum ({meta['train_max_target_m3_s']:.2f} m3/sec); "
            f"tree-based absolute models cannot extrapolate above training range."
        )
    if len(hist) < 14:
        warnings.append(
            f"History contains {len(hist)} observations (<14 days recommended); rolling 14-day stats use observed subset only."
        )

    # Compute strictly causal observed calendar-window rolling statistics ending at target_origin
    def win_stats(days: int) -> tuple[float, float, float, float, int]:
        start_d = target_origin - pd.Timedelta(days=days - 1)
        sub = hist[(hist["obs_date"] >= start_d) & (hist["obs_date"] <= target_origin)]["discharge_m3_s"]
        n_obs = int(len(sub))
        std_val = float(sub.std(ddof=1)) if n_obs >= 2 else 0.0
        return float(sub.mean()), std_val, float(sub.min()), float(sub.max()), n_obs

    m3, s3, min3, max3, c3 = win_stats(3)
    m7, s7, min7, max7, c7 = win_stats(7)
    m14, s14, min14, max14, c14 = win_stats(14)

    pct = ((q_current - q_lag_1d) / q_lag_1d) if q_lag_1d > 0.0 else 0.0
    pct_safe = float(np.clip(pct, -1.0, 10.0))
    ratio7 = float(q_current / m7) if m7 > 0.0 else 0.0

    day = int(target_origin.day)
    month = int(target_origin.month)
    doy = int(target_origin.dayofyear)

    row = {
        "q_current": q_current,
        "q_lag_1d": q_lag_1d,
        "q_diff_1d": q_current - q_lag_1d,
        "q_pct_change_1d_safe": pct_safe,
        "has_positive_current": int(q_current > 0.0),
        "has_positive_lag1": int(q_lag_1d > 0.0),
        "q_win3d_mean_obs": m3,
        "q_win3d_std_obs": s3,
        "q_win3d_min_obs": min3,
        "q_win3d_max_obs": max3,
        "obs_count_win3d": c3,
        "q_win7d_mean_obs": m7,
        "q_win7d_std_obs": s7,
        "q_win7d_min_obs": min7,
        "q_win7d_max_obs": max7,
        "obs_count_win7d": c7,
        "q_win14d_mean_obs": m14,
        "q_win14d_std_obs": s14,
        "q_win14d_min_obs": min14,
        "q_win14d_max_obs": max14,
        "obs_count_win14d": c14,
        "q_ratio_to_win7d_mean": ratio7,
        "day": day,
        "month": month,
        "dayofyear": doy,
        "doy_sin": float(np.sin(2.0 * np.pi * doy / 365.25)),
        "doy_cos": float(np.cos(2.0 * np.pi * doy / 365.25)),
        "month_sin": float(np.sin(2.0 * np.pi * (month - 1) / 12.0)),
        "month_cos": float(np.cos(2.0 * np.pi * (month - 1) / 12.0)),
        "is_sw_monsoon_jun_sep": int(month in (6, 7, 8, 9)),
        "is_ne_monsoon_oct_dec": int(month in (10, 11, 12)),
    }

    missing_cols = [c for c in ordered_cols if c not in row]
    if missing_cols:
        raise ValueError(f"Constructed row missing columns: {missing_cols}")

    context = {
        "origin_date": str(target_origin.date()),
        "prediction_date": str((target_origin + pd.Timedelta(days=1)).date()),
        "q_current": q_current,
    }
    return pd.DataFrame([{c: row[c] for c in ordered_cols}]), context, warnings


def predict_next_day_discharge(
    station: str,
    daily_records: list[dict],
    use_delta_model: bool = False,
) -> dict:
    """Validate inputs, build features, and forecast next-day discharge (m3/sec)."""
    pipe, meta, ordered_cols, st_info = load_discharge_artifacts(use_delta_model=use_delta_model)
    X, ctx, warnings = build_features_from_history(station, daily_records, ordered_cols, meta)

    mode = "delta" if use_delta_model else meta["primary_target_mode"]
    model_name = meta["secondary_delta_model"] if use_delta_model else meta["selected_primary_model"]

    raw_pred = float(pipe.predict(X)[0])
    q_curr = float(ctx["q_current"])
    pred_q = max(0.0, (q_curr + raw_pred) if mode == "delta" else raw_pred)

    bay_meta = next((r for r in st_info["stations_detail"] if r["station"] == SUPPORTED_STATION), {})
    return {
        "station": SUPPORTED_STATION,
        "district": bay_meta.get("district", "MAHABUBABAD"),
        "basin": bay_meta.get("basin", "Krishna"),
        "tributary": bay_meta.get("tributary", "Munneru"),
        "origin_date": ctx["origin_date"],
        "prediction_date": ctx["prediction_date"],
        "model": model_name,
        "target_mode": mode,
        "unit": DISCHARGE_UNIT,
        "current_discharge_m3_s": round(q_curr, 4),
        "predicted_next_day_discharge_m3_s": round(pred_q, 4),
        "persistence_baseline_m3_s": round(q_curr, 4),
        "warnings": warnings,
        "scope_disclaimer": meta["scope_disclaimer"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="BAYYARAM Next-Day Manual River Discharge Predictor.")
    parser.add_argument("--demo", action="store_true", help="Run verified demo + feature-row parity check.")
    parser.add_argument("--delta-model", action="store_true", help="Use secondary delta DecisionTree_Tuned model.")
    args = parser.parse_args()

    if not args.demo:
        parser.error("Use --demo or import predict_next_day_discharge() in Python.")

    pipe, meta, ordered_cols, _ = load_discharge_artifacts(use_delta_model=args.delta_model)
    test_df = pd.read_csv(PROCESSED_RD_DIR / "bayyaram_test.csv", low_memory=False)
    sample = test_df.iloc[[2]]  # Sept 2006 active monsoon flow day
    origin_ts = pd.to_datetime(sample["obs_date"].iloc[0])

    # Load cleaned BAYYARAM history up to origin_ts for 14-day causal history reconstruction
    clean_bay = pd.read_csv(PROCESSED_RD_DIR / "river_discharge_bayyaram_cleaned.csv", low_memory=False)
    clean_bay["obs_date"] = pd.to_datetime(clean_bay["obs_date"])
    hist_sub = clean_bay[
        (clean_bay["obs_date"] >= origin_ts - pd.Timedelta(days=13))
        & (clean_bay["obs_date"] <= origin_ts)
    ].sort_values("obs_date")
    records = [{"date": str(r["obs_date"].date()), "discharge_m3_s": float(r["discharge_m3_s"])} for _, r in hist_sub.iterrows()]

    res = predict_next_day_discharge("BAYYARAM", records, use_delta_model=args.delta_model)

    mode = "delta" if args.delta_model else meta["primary_target_mode"]
    raw_row_pred = float(pipe.predict(sample[ordered_cols])[0])
    row_pred = max(0.0, (float(sample["q_current"].iloc[0]) + raw_row_pred) if mode == "delta" else raw_row_pred)
    res["actual_next_day_discharge_m3_s"] = round(float(sample["Target_Next_Day_Discharge_m3_s"].iloc[0]), 4)
    res["parity_diff_vs_feature_row"] = round(abs(res["predicted_next_day_discharge_m3_s"] - round(row_pred, 4)), 6)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
