"""API tests for Phase 1 RescueNet-AI FastAPI prediction endpoints."""

from __future__ import annotations

from datetime import date, timedelta
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import backend.main as backend_main
from backend.ml_services.location_summary_service import (
    MissingExternalDatasetsError,
    get_missing_runtime_datasets,
)

client = TestClient(backend_main.app)


def _valid_rainfall_payload() -> dict:
    return {
        "station": "Lanka sagar",
        "district": "KHAMMAM",
        "latitude": 17.206,
        "longitude": 80.657,
        "timestamp": "2025-07-21 16:00:00",
        "rainfall_current": 4.0,
        "rainfall_lag_1h": 2.0,
    }


def _valid_wl_006_payload() -> dict:
    return {
        "station": "Asifabad",
        "latitude": 19.36,
        "longitude": 79.29,
        "mean_sea_level": 185.0,
        "timestamp": "2025-07-21 16:00:00",
        "hourly_history_25h": [12.40 + 0.01 * i for i in range(25)],
    }


def _valid_wl_007_payload() -> dict:
    return {
        "station": "Poduttur",
        "timestamp": "2025-07-21 16:00:00",
        "hourly_history_25h": [539.10 + 0.01 * i for i in range(25)],
    }


def _valid_imd_payload(district: str = "Mulugu") -> dict:
    start = date(2025, 7, 1)
    return {
        "district": district,
        "daily_history_30d": [
            {
                "date": (start + timedelta(days=i)).isoformat(),
                "rainfall_mean_mm": 8.0 + (i % 5),
                "rainfall_max_mm": 15.0,
            }
            for i in range(30)
        ],
    }


def test_predict_rainfall_valid_and_structure():
    resp = client.post("/api/predict/rainfall", json=_valid_rainfall_payload())
    assert resp.status_code == 200
    body = resp.json()
    expected_keys = {
        "component_name",
        "readiness_status",
        "approved_for_application",
        "station",
        "district",
        "timestamp",
        "unit",
        "model_name",
        "predicted_next_hour_rainfall_mm",
        "raw_ml_prediction_mm",
        "persistence_baseline_mm",
        "recommended_operational_approach",
        "baseline_note",
        "warnings",
        "scope_disclaimer",
    }
    assert expected_keys.issubset(body.keys())
    assert body["component_name"] == "rainfall_next_hour"
    assert body["readiness_status"] == "PARTIALLY READY"
    assert body["approved_for_application"] is True
    assert body["unit"] == "mm"
    assert body["persistence_baseline_mm"] == 4.0
    assert body["predicted_next_hour_rainfall_mm"] >= 0.0
    assert isinstance(body["warnings"], list)


def test_predict_rainfall_invalid_inputs():
    # Negative rainfall rejected by Pydantic schema (422)
    resp_neg = client.post(
        "/api/predict/rainfall",
        json={**_valid_rainfall_payload(), "rainfall_current": -1.5},
    )
    assert resp_neg.status_code == 422

    # Invalid timestamp rejected by domain validator (400)
    resp_ts = client.post(
        "/api/predict/rainfall",
        json={**_valid_rainfall_payload(), "timestamp": "not-a-date"},
    )
    assert resp_ts.status_code == 400
    assert "detail" in resp_ts.json()


def test_predict_water_level_006_valid_delta_default_and_invalid():
    resp = client.post("/api/predict/water-level/006", json=_valid_wl_006_payload())
    assert resp.status_code == 200
    body = resp.json()
    expected_keys = {
        "component_name",
        "readiness_status",
        "approved_for_application",
        "unit",
        "dataset",
        "model",
        "target_mode",
        "station",
        "applicable_regime",
        "timestamp",
        "current_water_level_m",
        "predicted_next_hour_water_level_m",
        "predicted_1h_change_m",
        "persistence_baseline_m",
        "warnings",
        "scope_disclaimer",
    }
    assert expected_keys.issubset(body.keys())
    assert body["component_name"] == "water_level_006_next_hour"
    assert body["target_mode"] == "delta"
    assert body["unit"] == "meter"
    assert body["approved_for_application"] is True

    # Fewer than 25 hourly values rejected (422)
    resp_short = client.post(
        "/api/predict/water-level/006",
        json={**_valid_wl_006_payload(), "hourly_history_25h": [12.4] * 10},
    )
    assert resp_short.status_code == 422

    # Non-positive readings rejected by domain validator (400)
    resp_zero = client.post(
        "/api/predict/water-level/006",
        json={**_valid_wl_006_payload(), "hourly_history_25h": [0.0] * 25},
    )
    assert resp_zero.status_code == 400


def test_predict_water_level_007_delta_only_and_invalid():
    payload = _valid_wl_007_payload()
    # Passing use_abs_model=True must NOT switch away from delta-only prediction
    resp = client.post("/api/predict/water-level/007", json={**payload, "use_abs_model": True})
    assert resp.status_code == 200
    body = resp.json()
    assert body["component_name"] == "water_level_007_next_hour"
    assert body["target_mode"] == "delta"
    assert body["station"] == "Poduttur"
    assert body["unit"] == "meter"
    assert body["approved_for_application"] is True

    # Pre-Nov-2022 low readings (<100m) rejected (400)
    resp_low = client.post(
        "/api/predict/water-level/007",
        json={**payload, "hourly_history_25h": [0.9] * 25},
    )
    assert resp_low.status_code == 400

    # Wrong station rejected (400)
    resp_station = client.post(
        "/api/predict/water-level/007",
        json={**payload, "station": "Asifabad"},
    )
    assert resp_station.status_code == 400

    # Pre-shift timestamp rejected (400)
    resp_ts = client.post(
        "/api/predict/water-level/007",
        json={**payload, "timestamp": "2022-01-01 00:00:00"},
    )
    assert resp_ts.status_code == 400

    # Wrong history length rejected (422)
    resp_short = client.post(
        "/api/predict/water-level/007",
        json={**payload, "hourly_history_25h": [539.1] * 24},
    )
    assert resp_short.status_code == 422


def test_predict_imd_valid_and_invalid():
    resp = client.post("/api/predict/imd", json=_valid_imd_payload())
    assert resp.status_code == 200
    body = resp.json()
    expected_keys = {
        "component_name",
        "readiness_status",
        "approved_for_application",
        "district",
        "base_date",
        "target_date",
        "observation_window",
        "unit",
        "model_name",
        "predicted_next_day_rainfall_mm",
        "predicted_imd_category",
        "persistence_baseline_mm",
        "warnings",
        "scope_disclaimer",
    }
    assert expected_keys.issubset(body.keys())
    assert body["component_name"] == "imd_gridded_rainfall"
    assert body["district"] == "Mulugu"
    assert body["unit"] == "mm/day"
    assert body["predicted_next_day_rainfall_mm"] >= 0.0
    assert body["approved_for_application"] is True

    # Unknown district rejected (400)
    resp_dist = client.post("/api/predict/imd", json=_valid_imd_payload("NotADistrict"))
    assert resp_dist.status_code == 400

    # Fewer than 30 days rejected (422)
    short = _valid_imd_payload()
    short["daily_history_30d"] = short["daily_history_30d"][:15]
    resp_short = client.post("/api/predict/imd", json=short)
    assert resp_short.status_code == 422

    # Non-consecutive date gap rejected (400)
    gapped = _valid_imd_payload()
    gapped["daily_history_30d"][10]["date"] = "2020-01-01"
    resp_gap = client.post("/api/predict/imd", json=gapped)
    assert resp_gap.status_code == 400


@pytest.mark.parametrize(
    ("route", "attr_name", "payload_fn"),
    [
        ("/api/predict/rainfall", "predict_next_hour_rainfall", _valid_rainfall_payload),
        ("/api/predict/water-level/006", "predict_next_hour_water_level_006", _valid_wl_006_payload),
        ("/api/predict/water-level/007", "predict_next_hour_water_level_007", _valid_wl_007_payload),
        ("/api/predict/imd", "predict_next_day_imd_rainfall", _valid_imd_payload),
    ],
)
def test_prediction_endpoints_missing_files_and_internal_errors(
    monkeypatch: pytest.MonkeyPatch,
    route: str,
    attr_name: str,
    payload_fn,
):
    # Missing model artifact / file -> 503 without leaking local paths
    def _raise_file_not_found(*_args, **_kwargs):
        raise FileNotFoundError(r"C:\Users\secret\ml\models\missing.joblib")

    monkeypatch.setattr(backend_main, attr_name, _raise_file_not_found)
    resp_503 = client.post(route, json=payload_fn())
    assert resp_503.status_code == 503
    body_503 = resp_503.json()
    assert body_503["status"] == "unavailable"
    assert body_503["error_code"] == "MODEL_OR_DATASET_MISSING"
    assert "C:\\Users" not in json.dumps(body_503)
    assert "Traceback" not in json.dumps(body_503)

    # MissingExternalDatasetsError -> 503
    def _raise_missing_dataset(*_args, **_kwargs):
        raise MissingExternalDatasetsError([{"path": "data/processed/missing.csv"}])

    monkeypatch.setattr(backend_main, attr_name, _raise_missing_dataset)
    resp_ds_503 = client.post(route, json=payload_fn())
    assert resp_ds_503.status_code == 503
    assert resp_ds_503.json()["error_code"] == "EXTERNAL_DATASETS_MISSING"

    # Unexpected internal error -> 500 without traceback or exception details
    def _raise_runtime(*_args, **_kwargs):
        raise RuntimeError(r"Internal secret failure at C:\Users\secret\file.py")

    monkeypatch.setattr(backend_main, attr_name, _raise_runtime)
    resp_500 = client.post(route, json=payload_fn())
    assert resp_500.status_code == 500
    body_500 = resp_500.json()
    assert body_500["status"] == "error"
    assert body_500["error_code"] == "INTERNAL_SERVER_ERROR"
    assert "C:\\Users" not in json.dumps(body_500)
    assert "secret failure" not in json.dumps(body_500)
    assert "Traceback" not in json.dumps(body_500)


def test_existing_endpoints_and_unexposed_discharge_route():
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "service": "RescueNet-AI Backend"}

    resp = client.post("/api/location/analyze", json={"latitude": 17.876, "longitude": 80.876, "radius_km": 5.0})
    if get_missing_runtime_datasets():
        assert resp.status_code == 503
    else:
        assert resp.status_code == 200
        assert resp.json()["verified_administrative_district"]["district"] == "Bhadradri Kothagudem"

    # River discharge MUST NOT be exposed as a live prediction endpoint
    assert client.post("/api/predict/discharge", json={}).status_code == 404
    assert client.post("/api/predict/river-discharge", json={}).status_code == 404
