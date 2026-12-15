"""Phase 10: Reproducible Next-Hour Rainfall Prediction Script.

Accepts station metadata, timestamp, current rainfall, and optional recent
exact-hour rainfall lags; validates all inputs; constructs the exact feature
vector expected by the saved pipeline; and outputs the ML forecast alongside
the persistence baseline and model scope limitations.

IMPORTANT: Forecasts next-hour telemetry rainfall (mm) ONLY. Does NOT predict
flood risk (which requires river water levels, discharge, catchment traits, and
verified flood-event labels).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import MODELS_DIR, PROCESSED_DIR


def load_artifacts() -> tuple[object, dict]:
    """Load serialized model pipeline and metadata."""
    model_path = MODELS_DIR / "final_rainfall_model.joblib"
    meta_path = MODELS_DIR / "final_model_metadata.json"
    if not model_path.exists() or not meta_path.exists():
        raise FileNotFoundError(
            "Model artifacts not found. Run 06_model_training.py and 07_model_evaluation.py first."
        )
    model = joblib.load(model_path)
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    return model, metadata


def validate_and_build_features(
    station: str,
    district: str,
    latitude: float,
    longitude: float,
    timestamp_str: str,
    rainfall_current: float,
    rainfall_lag_1h: float | None = None,
    rainfall_lag_2h: float | None = None,
    rainfall_lag_3h: float | None = None,
    rainfall_lag_4h: float | None = None,
    rainfall_lag_5h: float | None = None,
    metadata: dict | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    """Validate inputs and construct an ordered single-row feature DataFrame."""
    warnings: list[str] = []

    if not station or not str(station).strip():
        raise ValueError("`station` must be a non-empty string.")
    if not district or not str(district).strip():
        raise ValueError("`district` must be a non-empty string.")

    if metadata:
        if station not in metadata.get("known_stations", []):
            warnings.append(
                f"Station '{station}' was not seen during training; encoder will treat it as unknown."
            )
        if district not in metadata.get("known_districts", []):
            warnings.append(
                f"District '{district}' was not seen during training; encoder will treat it as unknown."
            )

    for coord_name, coord_val, lo, hi in [
        ("latitude", latitude, 15.0, 20.5),
        ("longitude", longitude, 77.0, 82.0),
    ]:
        if not np.isfinite(coord_val):
            raise ValueError(f"`{coord_name}` must be a finite number.")
        if not (lo <= coord_val <= hi):
            warnings.append(
                f"{coord_name}={coord_val} falls outside typical Telangana bounds [{lo}, {hi}]."
            )

    ts = pd.to_datetime(timestamp_str, errors="coerce")
    if pd.isna(ts):
        raise ValueError(f"Could not parse timestamp '{timestamp_str}'. Use 'YYYY-MM-DD HH:MM'.")

    lag_map = {
        "rainfall_current": rainfall_current,
        "rainfall_lag_1h": rainfall_lag_1h,
        "rainfall_lag_2h": rainfall_lag_2h,
        "rainfall_lag_3h": rainfall_lag_3h,
        "rainfall_lag_4h": rainfall_lag_4h,
        "rainfall_lag_5h": rainfall_lag_5h,
    }
    for name, val in lag_map.items():
        if val is not None:
            if not np.isfinite(val) or val < 0:
                raise ValueError(f"`{name}` must be a non-negative finite number (got {val}).")
            if val > 50.0:
                warnings.append(
                    f"`{name}`={val:.2f} mm exceeds 50 mm; historical >50 mm telemetry values "
                    "were heavily affected by an unverified 2023-2025 regime shift."
                )

    has_lag_1h = int(rainfall_lag_1h is not None)
    has_lag_2h = int(rainfall_lag_2h is not None)
    has_lag_3h = int(rainfall_lag_3h is not None)

    l1 = float(rainfall_lag_1h) if rainfall_lag_1h is not None else np.nan
    l2 = float(rainfall_lag_2h) if rainfall_lag_2h is not None else np.nan
    l3 = float(rainfall_lag_3h) if rainfall_lag_3h is not None else np.nan
    l4 = float(rainfall_lag_4h) if rainfall_lag_4h is not None else np.nan
    l5 = float(rainfall_lag_5h) if rainfall_lag_5h is not None else np.nan

    diff_1h = (rainfall_current - l1) if has_lag_1h else np.nan

    win3 = [v for v in (rainfall_current, l1, l2) if not math.isnan(v)]
    win6 = [v for v in (rainfall_current, l1, l2, l3, l4, l5) if not math.isnan(v)]

    rolling_mean_3h = float(np.mean(win3))
    rolling_max_3h = float(np.max(win3))
    rolling_std_3h = float(np.std(win3, ddof=1)) if len(win3) >= 2 else 0.0
    rolling_obs_count_3h = len(win3)
    rolling_mean_6h = float(np.mean(win6))
    rolling_obs_count_6h = len(win6)

    hour = int(ts.hour)
    day = int(ts.day)
    month = int(ts.month)
    dayofweek = int(ts.dayofweek)

    row = {
        "rainfall_current": float(rainfall_current),
        "rainfall_lag_1h": l1,
        "rainfall_lag_2h": l2,
        "rainfall_lag_3h": l3,
        "has_lag_1h": has_lag_1h,
        "has_lag_2h": has_lag_2h,
        "has_lag_3h": has_lag_3h,
        "diff_1h": diff_1h,
        "hour": hour,
        "day": day,
        "month": month,
        "dayofweek": dayofweek,
        "hour_sin": float(np.sin(2.0 * np.pi * hour / 24.0)),
        "hour_cos": float(np.cos(2.0 * np.pi * hour / 24.0)),
        "month_sin": float(np.sin(2.0 * np.pi * (month - 1) / 12.0)),
        "month_cos": float(np.cos(2.0 * np.pi * (month - 1) / 12.0)),
        "latitude": float(latitude),
        "longitude": float(longitude),
        "rolling_mean_3h": rolling_mean_3h,
        "rolling_max_3h": rolling_max_3h,
        "rolling_std_3h": rolling_std_3h,
        "rolling_obs_count_3h": rolling_obs_count_3h,
        "rolling_mean_6h": rolling_mean_6h,
        "rolling_obs_count_6h": rolling_obs_count_6h,
        "station": str(station),
        "district": str(district),
    }

    ordered_cols = metadata["feature_names_in_order"] if metadata else list(row.keys())
    X_row = pd.DataFrame([{col: row[col] for col in ordered_cols}])
    return X_row, warnings


def predict_next_hour_rainfall(
    station: str,
    district: str,
    latitude: float,
    longitude: float,
    timestamp_str: str,
    rainfall_current: float,
    rainfall_lag_1h: float | None = None,
    rainfall_lag_2h: float | None = None,
    rainfall_lag_3h: float | None = None,
    rainfall_lag_4h: float | None = None,
    rainfall_lag_5h: float | None = None,
) -> dict:
    """Validate input, run the saved ML pipeline, and return structured forecast."""
    model, metadata = load_artifacts()
    X_row, warnings = validate_and_build_features(
        station=station,
        district=district,
        latitude=latitude,
        longitude=longitude,
        timestamp_str=timestamp_str,
        rainfall_current=rainfall_current,
        rainfall_lag_1h=rainfall_lag_1h,
        rainfall_lag_2h=rainfall_lag_2h,
        rainfall_lag_3h=rainfall_lag_3h,
        rainfall_lag_4h=rainfall_lag_4h,
        rainfall_lag_5h=rainfall_lag_5h,
        metadata=metadata,
    )

    raw_ml_pred = float(model.predict(X_row)[0])
    clipped_ml_pred = max(0.0, raw_ml_pred)
    if raw_ml_pred < 0:
        warnings.append(
            f"Raw ML prediction ({raw_ml_pred:.3f} mm) was negative and clipped to 0.0 mm."
        )

    pers_mae = metadata.get("persistence_test_metrics", {}).get("mae")
    ml_mae = metadata.get("best_ml_test_metrics", {}).get("mae")
    model_name = metadata["best_ml_model_name"]
    return {
        "station": station,
        "district": district,
        "timestamp": timestamp_str,
        "ml_model_name": model_name,
        "predicted_next_hour_rainfall_mm": round(clipped_ml_pred, 3),
        "raw_ml_prediction_mm": round(raw_ml_pred, 3),
        "persistence_baseline_mm": round(float(rainfall_current), 3),
        "ml_outperforms_persistence_on_test_rmse": metadata["ml_outperforms_persistence_rmse"],
        "ml_outperforms_persistence_on_test_mae": metadata["ml_outperforms_persistence_mae"],
        "baseline_note": (
            f"Persistence Baseline outperformed {model_name} on Test MAE "
            f"({pers_mae:.2f} mm vs {ml_mae:.2f} mm); ML output should be interpreted alongside persistence."
            if not metadata["ml_outperforms_persistence_mae"] and pers_mae is not None and ml_mae is not None
            else f"{model_name} outperformed persistence on both Test MAE and Test RMSE."
        ),
        "warnings": warnings,
        "limitations": [
            metadata["scope_disclaimer"],
            "Training data had zero 0.0 mm records (telemetry records non-zero/event pulses or anomalous >50 mm streams).",
            "Missing historical lags degrade prediction context; do not interpret missing hours as 0 mm.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Predict next-hour station rainfall (mm).")
    parser.add_argument("--demo", action="store_true", help="Run a sample prediction from test.csv.")
    parser.add_argument("--station", type=str, help="Monitoring station name")
    parser.add_argument("--district", type=str, help="District name")
    parser.add_argument("--lat", type=float, help="Station latitude")
    parser.add_argument("--lon", type=float, help="Station longitude")
    parser.add_argument("--timestamp", type=str, help="Current timestamp (YYYY-MM-DD HH:MM)")
    parser.add_argument("--current", type=float, help="Current hour rainfall (mm)")
    parser.add_argument("--lag1", type=float, default=None, help="t-1h rainfall (mm)")
    parser.add_argument("--lag2", type=float, default=None, help="t-2h rainfall (mm)")
    parser.add_argument("--lag3", type=float, default=None, help="t-3h rainfall (mm)")
    parser.add_argument("--lag4", type=float, default=None, help="t-4h rainfall (mm)")
    parser.add_argument("--lag5", type=float, default=None, help="t-5h rainfall (mm)")
    args = parser.parse_args()

    if args.demo:
        test_df = pd.read_csv(PROCESSED_DIR / "test.csv", low_memory=False)
        sample = test_df.loc[test_df["has_lag_1h"] == 1].iloc[0]
        res = predict_next_hour_rainfall(
            station=str(sample["station"]),
            district=str(sample["district"]),
            latitude=float(sample["latitude"]),
            longitude=float(sample["longitude"]),
            timestamp_str=str(sample["timestamp"]),
            rainfall_current=float(sample["rainfall_current"]),
            rainfall_lag_1h=None if pd.isna(sample["rainfall_lag_1h"]) else float(sample["rainfall_lag_1h"]),
            rainfall_lag_2h=None if pd.isna(sample["rainfall_lag_2h"]) else float(sample["rainfall_lag_2h"]),
            rainfall_lag_3h=None if pd.isna(sample["rainfall_lag_3h"]) else float(sample["rainfall_lag_3h"]),
        )
        res["actual_next_hour_rainfall_mm"] = float(sample["Target_Next_Hour_Rainfall"])
        print(json.dumps(res, indent=2))
        return

    required = [args.station, args.district, args.lat, args.lon, args.timestamp, args.current]
    if any(v is None for v in required):
        parser.error("Provide --demo or all of --station, --district, --lat, --lon, --timestamp, --current.")

    res = predict_next_hour_rainfall(
        station=args.station,
        district=args.district,
        latitude=args.lat,
        longitude=args.lon,
        timestamp_str=args.timestamp,
        rainfall_current=args.current,
        rainfall_lag_1h=args.lag1,
        rainfall_lag_2h=args.lag2,
        rainfall_lag_3h=args.lag3,
        rainfall_lag_4h=args.lag4,
        rainfall_lag_5h=args.lag5,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
