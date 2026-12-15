"""FastAPI-ready Next-Hour Rainfall Prediction Service (Dataset 1)."""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from backend.ml_services.schemas import RainfallPredictRequest
from ml.common.validation import load_module_from_path


@lru_cache(maxsize=1)
def _get_rainfall_module():
    return load_module_from_path(
        "rainfall_pred_08",
        PROJECT_ROOT / "ml" / "rainfall" / "08_prediction.py",
    )


@lru_cache(maxsize=1)
def _get_rainfall_artifacts():
    mod = _get_rainfall_module()
    return mod.load_artifacts()


def predict_next_hour_rainfall(payload: RainfallPredictRequest | dict) -> dict:
    """Validate payload, prepare ordered features, and return next-hour rainfall forecast."""
    req = payload if isinstance(payload, RainfallPredictRequest) else RainfallPredictRequest(**payload)
    mod = _get_rainfall_module()
    model, metadata = _get_rainfall_artifacts()

    features_df, warnings = mod.validate_and_build_features(
        station=req.station,
        district=req.district,
        latitude=req.latitude,
        longitude=req.longitude,
        timestamp_str=req.timestamp,
        rainfall_current=req.rainfall_current,
        rainfall_lag_1h=req.rainfall_lag_1h,
        rainfall_lag_2h=req.rainfall_lag_2h,
        rainfall_lag_3h=req.rainfall_lag_3h,
        rainfall_lag_4h=req.rainfall_lag_4h,
        rainfall_lag_5h=req.rainfall_lag_5h,
        metadata=metadata,
    )
    raw_pred = float(model.predict(features_df)[0])
    pred_mm = max(0.0, raw_pred)
    return {
        "component_name": "rainfall_next_hour",
        "readiness_status": "PARTIALLY READY",
        "approved_for_application": True,
        "station": req.station,
        "district": req.district,
        "timestamp": req.timestamp,
        "unit": "mm",
        "model_name": metadata["best_ml_model_name"],
        "predicted_next_hour_rainfall_mm": round(pred_mm, 3),
        "raw_ml_prediction_mm": round(raw_pred, 3),
        "persistence_baseline_mm": round(float(req.rainfall_current), 3),
        "recommended_operational_approach": metadata["recommended_operational_approach"],
        "baseline_note": (
            "Persistence Baseline outperformed ML on Test MAE (9.53 vs 15.09 mm); "
            "display persistence alongside ML prediction."
        ),
        "warnings": warnings,
        "scope_disclaimer": metadata["scope_disclaimer"],
    }
