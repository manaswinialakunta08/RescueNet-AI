"""FastAPI-ready Historical Flood Inundation GIS Spatial Lookup Service (Dataset 4)."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from backend.ml_services.schemas import FloodInundationLookupRequest
from ml.flood_inundation.spatial_lookup import lookup_historical_inundation


def lookup_flood_inundation_history(payload: FloodInundationLookupRequest | dict) -> dict:
    """Return historical NDEM 1998-2022 flood footprint intersection & proximity summary."""
    req = payload if isinstance(payload, FloodInundationLookupRequest) else FloodInundationLookupRequest(**payload)
    res = lookup_historical_inundation(
        latitude=req.latitude,
        longitude=req.longitude,
        radius_km=req.radius_km,
    )
    return {
        "component_name": "historical_flood_inundation_lookup",
        "readiness_status": "PARTIALLY READY",
        "approved_for_application": True,
        **res,
    }
