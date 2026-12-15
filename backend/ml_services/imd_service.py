"""FastAPI-ready Service for Dataset 5 (IMD 0.25-deg Gridded Daily Rainfall)."""

from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from backend.ml_services.schemas import IMDNextDayPredictRequest
from ml.common.validation import load_module_from_path
from ml.integration.registry import get_component_info


@lru_cache(maxsize=1)
def _get_imd_pred_module():
    return load_module_from_path(
        "imd_pred_05",
        PROJECT_ROOT / "ml" / "imd_rainfall" / "05_prediction_imd.py",
    )


@lru_cache(maxsize=1)
def _get_district_summary_map() -> dict[str, dict]:
    p = PROJECT_ROOT / "reports" / "imd_rainfall" / "03_imd_district_overall_summary.csv"
    if not p.exists():
        return {}
    df = pd.read_csv(p)
    return {str(r["district"]): r for r in df.to_dict(orient="records")}


def get_imd_rainfall_status(district: str | None = None) -> dict:
    """Return Dataset 5 IMD processing & modeling readiness, metrics, and optional district summary."""
    reg = get_component_info("imd_gridded_rainfall")
    audit_path = PROJECT_ROOT / "reports" / "imd_rainfall" / "02_imd_processing_audit.json"
    eda_path = PROJECT_ROOT / "reports" / "imd_rainfall" / "03_imd_eda_summary.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else {}
    eda = json.loads(eda_path.read_text(encoding="utf-8")) if eda_path.exists() else {}

    out = {
        "component_name": "imd_gridded_rainfall",
        "readiness_status": reg["status"],
        "approved_for_application": reg["approved_for_application"],
        "years_covered": audit.get("years_covered", []),
        "districts_covered": audit.get("districts_covered", 0),
        "observation_window": audit.get("unit"),
        "model_name": reg.get("model_name"),
        "evaluation_results": reg.get("evaluation_results", {}),
        "overall_grid_stats": eda.get("overall_grid_stats", {}),
        "provisional_status_note": "2005-2006 & 2018-2024 are historical annual files; 2025 is latest annual RF25 update (verify final status).",
    }
    if district:
        dist_map = _get_district_summary_map()
        if district in dist_map:
            out["district_climatology_summary"] = dist_map[district]
    return out


def predict_next_day_imd_rainfall(payload: IMDNextDayPredictRequest | dict) -> dict:
    """Validate 30-day district history and return next-day IMD district rainfall prediction."""
    req = payload if isinstance(payload, IMDNextDayPredictRequest) else IMDNextDayPredictRequest(**payload)
    mod = _get_imd_pred_module()
    return mod.predict_next_day_imd(
        district=req.district,
        daily_history_30d=[pt.model_dump() for pt in req.daily_history_30d],
        state_context=req.state_context,
    )
