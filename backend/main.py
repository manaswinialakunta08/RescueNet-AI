"""FastAPI HTTP Server exposing RescueNet-AI verified location & ML readiness endpoints."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.ml_services.chat_service import ChatServiceError, generate_chat_reply
from backend.ml_services.imd_service import predict_next_day_imd_rainfall
from backend.ml_services.location_summary_service import (
    MissingExternalDatasetsError,
    get_telangana_location_ml_summary,
)
from backend.ml_services.rainfall_service import predict_next_hour_rainfall
from backend.ml_services.schemas import (
    ChatRequest,
    ChatResponse,
    IMDNextDayPredictRequest,
    IMDPredictResponse,
    LocationQueryRequest,
    RainfallPredictRequest,
    RainfallPredictResponse,
    WaterLevel006PredictRequest,
    WaterLevel007PredictRequest,
    WaterLevelPredictResponse,
    WeatherFloodRiskRequest,
    WeatherFloodRiskResponse,
)
from backend.ml_services.water_level_service import (
    predict_next_hour_water_level_006,
    predict_next_hour_water_level_007,
)
from backend.ml_services.weather_flood_risk_service import assess_weather_flood_risk

logger = logging.getLogger(__name__)

app = FastAPI(
    title="RescueNet-AI Backend API",
    version="1.0.0",
    description="Verified Telangana location analysis, historical GIS flood lookup, and honest ML readiness API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Liveness check confirming the FastAPI backend is reachable."""
    return {"status": "ok", "service": "RescueNet-AI Backend"}


@app.post("/api/location/analyze", response_model=None)
def analyze_location_endpoint(payload: LocationQueryRequest) -> dict | JSONResponse:
    """Return verified district, nearest stations, NDEM proximity, IMD context, CWC thresholds, and flood-risk readiness."""
    try:
        return get_telangana_location_ml_summary(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except MissingExternalDatasetsError as exc:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unavailable",
                "error_code": "EXTERNAL_DATASETS_MISSING",
                "detail": "Required external datasets are not installed locally in this environment.",
                "missing_datasets": exc.missing_datasets,
                "available_without_datasets": [
                    "GET /api/health",
                    "ml/models/ml_registry.json",
                    "ml/models/thresholds_registry.json",
                    "Direct prediction helpers in backend/ml_services",
                ],
                "instructions": (
                    "Obtain source datasets per DATA_SOURCES.md and run the listed preprocessing "
                    "scripts (see README.md)."
                ),
            },
        )
    except FileNotFoundError:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unavailable",
                "error_code": "EXTERNAL_DATASETS_MISSING",
                "detail": "One or more required external datasets could not be found locally.",
                "instructions": "See README.md and DATA_SOURCES.md for required external datasets.",
            },
        )


def _run_prediction_service(
    service_fn: Callable[[Any], dict[str, Any]],
    payload: Any,
    component_name: str,
) -> dict[str, Any] | JSONResponse:
    """Invoke an existing ML prediction service with safe, consistent HTTP error mapping."""
    try:
        return service_fn(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except MissingExternalDatasetsError as exc:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unavailable",
                "error_code": "EXTERNAL_DATASETS_MISSING",
                "detail": f"Required external datasets for '{component_name}' are not installed locally.",
                "missing_datasets": exc.missing_datasets,
                "instructions": "See README.md and DATA_SOURCES.md for required external datasets.",
            },
        )
    except FileNotFoundError:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unavailable",
                "error_code": "MODEL_OR_DATASET_MISSING",
                "detail": f"Required trained model artifacts or datasets for '{component_name}' are unavailable locally.",
                "instructions": "See README.md and DATA_SOURCES.md for required model artifacts and datasets.",
            },
        )
    except Exception:
        logger.exception("Unexpected error in prediction endpoint for component '%s'", component_name)
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "error_code": "INTERNAL_SERVER_ERROR",
                "detail": "An unexpected internal error occurred while processing the prediction request.",
            },
        )


@app.post("/api/predict/rainfall", response_model=RainfallPredictResponse)
def predict_rainfall_endpoint(payload: RainfallPredictRequest) -> dict[str, Any] | JSONResponse:
    """Predict next-hour station rainfall (mm); does not represent a verified flood-risk prediction."""
    return _run_prediction_service(predict_next_hour_rainfall, payload, "rainfall_next_hour")


@app.post("/api/predict/water-level/006", response_model=WaterLevelPredictResponse)
def predict_water_level_006_endpoint(payload: WaterLevel006PredictRequest) -> dict[str, Any] | JSONResponse:
    """Predict next-hour water level (m) for Dataset 006 using the default delta model."""
    return _run_prediction_service(predict_next_hour_water_level_006, payload, "water_level_006_next_hour")


@app.post("/api/predict/water-level/007", response_model=WaterLevelPredictResponse)
def predict_water_level_007_endpoint(payload: WaterLevel007PredictRequest) -> dict[str, Any] | JSONResponse:
    """Predict next-hour water level (m) for Dataset 007 (Poduttur, delta-only mode)."""
    return _run_prediction_service(predict_next_hour_water_level_007, payload, "water_level_007_next_hour")


@app.post("/api/predict/imd", response_model=IMDPredictResponse)
def predict_imd_endpoint(payload: IMDNextDayPredictRequest) -> dict[str, Any] | JSONResponse:
    """Predict next-day district gridded rainfall (mm/day) from 30 consecutive daily IMD records."""
    return _run_prediction_service(predict_next_day_imd_rainfall, payload, "imd_gridded_rainfall")


@app.post("/api/chat", response_model=ChatResponse)
def chat_endpoint(payload: ChatRequest) -> dict[str, Any] | JSONResponse:
    """Answer RescueNet-AI questions via Gemini grounded with verified backend context."""
    try:
        return generate_chat_reply(payload)
    except ChatServiceError as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "status": "error",
                "error_code": exc.error_code,
                "detail": exc.detail,
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Unexpected error in /api/chat endpoint")
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "error_code": "INTERNAL_SERVER_ERROR",
                "detail": "An unexpected internal error occurred while processing the chat request.",
            },
        )


@app.post("/api/risk/weather-assessment", response_model=WeatherFloodRiskResponse)
def weather_flood_risk_endpoint(payload: WeatherFloodRiskRequest) -> dict[str, Any] | JSONResponse:
    """Return a transparent, rule-based weather flood-risk assessment (not an official alert)."""
    try:
        return assess_weather_flood_risk(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Unexpected error in /api/risk/weather-assessment endpoint")
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "error_code": "INTERNAL_SERVER_ERROR",
                "detail": "An unexpected internal error occurred while computing the weather flood-risk assessment.",
            },
        )
