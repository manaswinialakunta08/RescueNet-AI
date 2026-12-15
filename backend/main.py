"""FastAPI HTTP Server exposing RescueNet-AI verified location & ML readiness endpoints."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.ml_services.location_summary_service import (
    MissingExternalDatasetsError,
    get_telangana_location_ml_summary,
)
from backend.ml_services.schemas import LocationQueryRequest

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
