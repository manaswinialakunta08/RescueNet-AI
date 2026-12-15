"""FastAPI-ready Next-Hour River Water-Level Prediction Services (Datasets 006 & 007)."""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from backend.ml_services.schemas import WaterLevel006PredictRequest, WaterLevel007PredictRequest
from ml.common.validation import load_module_from_path


@lru_cache(maxsize=1)
def _mod_006():
    return load_module_from_path("wl_pred_006", PROJECT_ROOT / "ml" / "water_level" / "20_prediction_006.py")


@lru_cache(maxsize=1)
def _mod_007():
    return load_module_from_path("wl_pred_007", PROJECT_ROOT / "ml" / "water_level" / "21_prediction_007.py")


def predict_next_hour_water_level_006(payload: WaterLevel006PredictRequest | dict, use_abs_model: bool = False) -> dict:
    """Validate 25h hourly history and forecast next-hour water level (m) for Dataset 006."""
    req = payload if isinstance(payload, WaterLevel006PredictRequest) else WaterLevel006PredictRequest(**payload)
    mod = _mod_006()
    res = mod.predict_006(
        station=req.station,
        latitude=req.latitude,
        longitude=req.longitude,
        mean_sea_level=req.mean_sea_level,
        timestamp_str=req.timestamp,
        hourly_history_25h=req.hourly_history_25h,
        use_abs_model=use_abs_model,
    )
    return {
        "component_name": "water_level_006_next_hour",
        "readiness_status": "PARTIALLY READY",
        "approved_for_application": True,
        "unit": "meter",
        **res,
    }


def predict_next_hour_water_level_007(payload: WaterLevel007PredictRequest | dict) -> dict:
    """Validate 25h Post-Nov-2022 history and forecast next-hour water level (m) for Poduttur (delta only)."""
    req = payload if isinstance(payload, WaterLevel007PredictRequest) else WaterLevel007PredictRequest(**payload)
    mod = _mod_007()
    # Explicitly force delta mode; 007_abs is rejected for production serving (Test R2 = 0.0868)
    res = mod.predict_007(
        timestamp_str=req.timestamp,
        hourly_history_25h=req.hourly_history_25h,
        station=req.station,
        use_abs_model=False,
    )
    return {
        "component_name": "water_level_007_next_hour",
        "readiness_status": "PARTIALLY READY",
        "approved_for_application": True,
        "unit": "meter",
        **res,
    }
