"""FastAPI-ready Flood-Risk Availability Service (never fabricates flood predictions)."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from ml.integration.flood_risk_status import get_flood_risk_availability


def get_flood_risk_status() -> dict:
    """Explicitly return UNAVAILABLE status until verified flood labels & thresholds exist."""
    return get_flood_risk_availability()
