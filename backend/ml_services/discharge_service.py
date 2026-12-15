"""FastAPI-ready Historical River Discharge Benchmark Service (Dataset 3 — NOT for live ops)."""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from backend.ml_services.schemas import RiverDischargeHistoricalRequest
from ml.common.validation import load_module_from_path


@lru_cache(maxsize=1)
def _mod_discharge():
    return load_module_from_path("rd_pred_09", PROJECT_ROOT / "ml" / "river_discharge" / "09_prediction.py")


def predict_next_day_discharge_historical(payload: RiverDischargeHistoricalRequest | dict) -> dict:
    """Run historical 2003-2008 BAYYARAM benchmark inference (explicitly NOT operational)."""
    req = payload if isinstance(payload, RiverDischargeHistoricalRequest) else RiverDischargeHistoricalRequest(**payload)
    mod = _mod_discharge()
    records = [{"date": pt.date, "discharge_m3_s": pt.discharge_m3_s} for pt in req.daily_records]
    res = mod.predict_next_day_discharge(
        station=req.station,
        daily_records=records,
        use_delta_model=req.use_delta_model,
    )
    return {
        "component_name": "river_discharge_bayyaram_historical",
        "readiness_status": "NOT READY",
        "approved_for_application": False,
        "operational_note": (
            "HISTORICAL BENCHMARK ONLY (2003-2008 BAYYARAM). Do NOT deploy for live forecasting: "
            "data stops March 2008, 97.64% of raw rows are 0.0 m3/s, and ML does not beat Persistence MAE."
        ),
        **res,
    }
