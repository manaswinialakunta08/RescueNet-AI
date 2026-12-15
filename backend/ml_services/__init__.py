"""Importable, FastAPI-ready ML prediction and geospatial lookup services for RescueNet-AI."""

from backend.ml_services.discharge_service import predict_next_day_discharge_historical
from backend.ml_services.flood_inundation_service import lookup_flood_inundation_history
from backend.ml_services.flood_risk_service import get_flood_risk_status
from backend.ml_services.imd_service import get_imd_rainfall_status, predict_next_day_imd_rainfall
from backend.ml_services.location_summary_service import get_telangana_location_ml_summary
from backend.ml_services.rainfall_service import predict_next_hour_rainfall
from backend.ml_services.thresholds_service import get_official_thresholds_summary
from backend.ml_services.water_level_service import (
    predict_next_hour_water_level_006,
    predict_next_hour_water_level_007,
)
from ml.integration.registry import load_ml_registry

__all__ = [
    "predict_next_hour_rainfall",
    "predict_next_hour_water_level_006",
    "predict_next_hour_water_level_007",
    "predict_next_day_discharge_historical",
    "predict_next_day_imd_rainfall",
    "lookup_flood_inundation_history",
    "get_imd_rainfall_status",
    "get_official_thresholds_summary",
    "get_flood_risk_status",
    "get_telangana_location_ml_summary",
    "load_ml_registry",
]
