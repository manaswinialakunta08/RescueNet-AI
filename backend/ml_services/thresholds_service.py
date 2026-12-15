"""FastAPI-ready Official IMD Rainfall & CWC River Thresholds Service."""

from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from ml.integration.registry import get_component_info

THRESHOLDS_PATH = PROJECT_ROOT / "ml" / "models" / "thresholds_registry.json"


@lru_cache(maxsize=1)
def _load_thresholds_registry() -> dict:
    if not THRESHOLDS_PATH.exists():
        raise FileNotFoundError(f"Thresholds registry missing at {THRESHOLDS_PATH}")
    return json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))


def get_official_thresholds_summary(district: str | None = None) -> dict:
    """Return verified IMD 24h rainfall categories and Telangana CWC station thresholds.

    Never cross-applies CWC station warning/danger marks onto unmapped telemetry stations.
    """
    reg_data = _load_thresholds_registry()
    comp = get_component_info("official_thresholds_registry")
    all_cwc = reg_data["cwc_telangana_river_thresholds"]["stations"]

    if district:
        norm = district.strip().lower()
        matched = [s for s in all_cwc if norm in str(s.get("district", "")).lower()]
    else:
        matched = all_cwc

    return {
        "component_name": "official_thresholds_registry",
        "readiness_status": comp["status"],
        "approved_for_application": comp["approved_for_application"],
        "imd_daily_rainfall_categories": reg_data["imd_daily_rainfall_categories"],
        "cwc_situation_definitions": reg_data["cwc_telangana_river_thresholds"]["situation_definitions"],
        "cwc_stations_count": len(matched),
        "cwc_stations": matched,
        "telemetry_overlap_warning": reg_data["cwc_telangana_river_thresholds"]["telemetry_station_overlap_note"],
    }
