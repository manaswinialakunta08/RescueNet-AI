"""FastAPI-ready Next-Hour Rainfall Prediction Service (Dataset 1)."""

from __future__ import annotations

import math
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


def _finite_metric(metrics: object, key: str) -> float | None:
    if not isinstance(metrics, dict):
        return None
    val = metrics.get(key)
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    fval = float(val)
    return fval if math.isfinite(fval) else None


def _build_baseline_note(metadata: dict | None) -> tuple[str, list[str]]:
    """Build baseline-vs-ML comparison note dynamically from saved model metadata."""
    meta = metadata if isinstance(metadata, dict) else {}
    model_name = str(meta.get("best_ml_model_name") or "ML model")
    pers_mae = _finite_metric(meta.get("persistence_test_metrics"), "mae")
    ml_mae = _finite_metric(meta.get("best_ml_test_metrics"), "mae")

    if pers_mae is None or ml_mae is None:
        return (
            "Evaluation metrics comparing ML against Persistence Baseline are unavailable in model metadata; "
            "display persistence alongside ML prediction.",
            [
                "Rainfall model evaluation metadata (persistence_test_metrics / best_ml_test_metrics MAE) "
                "is unavailable; baseline comparison could not be computed."
            ],
        )

    ml_beats_mae = meta.get("ml_outperforms_persistence_mae")
    if ml_beats_mae is None:
        ml_beats_mae = ml_mae <= pers_mae

    if not ml_beats_mae:
        return (
            f"Persistence Baseline outperformed {model_name} on Test MAE "
            f"({pers_mae:.2f} vs {ml_mae:.2f} mm); display persistence alongside ML prediction.",
            [],
        )
    return (
        f"{model_name} matched or outperformed Persistence Baseline on Test MAE "
        f"({ml_mae:.2f} vs {pers_mae:.2f} mm); display persistence alongside ML prediction.",
        [],
    )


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
    baseline_note, meta_warnings = _build_baseline_note(metadata)
    all_warnings = [*warnings, *meta_warnings]

    raw_pred = float(model.predict(features_df)[0])
    pred_mm = max(0.0, raw_pred)
    meta = metadata if isinstance(metadata, dict) else {}
    return {
        "component_name": "rainfall_next_hour",
        "readiness_status": "PARTIALLY READY",
        "approved_for_application": True,
        "station": req.station,
        "district": req.district,
        "timestamp": req.timestamp,
        "unit": "mm",
        "model_name": str(meta.get("best_ml_model_name") or "Unknown"),
        "predicted_next_hour_rainfall_mm": round(pred_mm, 3),
        "raw_ml_prediction_mm": round(raw_pred, 3),
        "persistence_baseline_mm": round(float(req.rainfall_current), 3),
        "recommended_operational_approach": str(
            meta.get("recommended_operational_approach") or "Persistence_Baseline"
        ),
        "baseline_note": baseline_note,
        "warnings": all_warnings,
        "scope_disclaimer": str(
            meta.get("scope_disclaimer")
            or "Forecasts next-hour station telemetry rainfall only; does NOT predict flood risk."
        ),
    }
