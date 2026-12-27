"""Tests for Phase 4 transparent rule-based weather flood-risk assessment (all weather mocked)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import sys
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import backend.main as backend_main
import backend.ml_services.weather_flood_risk_service as risk_service
import backend.ml_services.weather_provider as weather_provider

client = TestClient(backend_main.app)

REF_NOW = datetime(2025, 8, 15, 12, 0, tzinfo=timezone.utc)


def _mock_weather(
    *,
    available: bool = True,
    obs_24h: float | None = 5.0,
    obs_3d: float | None = 12.0,
    obs_7d: float | None = 25.0,
    fc_24h: float | None = 4.0,
    fc_72h: float | None = 10.0,
    obs_age_hours: float = 0.5,
) -> dict:
    if not available:
        return {
            "available": False,
            "source_name": "Open-Meteo Forecast API",
            "provenance": "unavailable",
            "error": "Live weather feed could not be reached.",
        }
    return {
        "available": True,
        "source_name": "Open-Meteo Forecast API",
        "provenance": "live_nwp_estimate",
        "latest_observation_time": (REF_NOW - timedelta(hours=obs_age_hours)).isoformat(),
        "observed_24h_mm": obs_24h,
        "observed_3d_mm": obs_3d,
        "observed_7d_mm": obs_7d,
        "forecast_24h_mm": fc_24h,
        "forecast_72h_mm": fc_72h,
        "forecast_max_hourly_mm": round((fc_24h or 0.0) / 6.0, 2) if fc_24h is not None else None,
        "observed_24h_valid_hours": 24,
        "forecast_24h_valid_hours": 24,
    }


def _mock_ndem_hit(inside: bool = False, nearby: int = 0) -> dict:
    return {
        "point_inside_ndem_polygon": inside,
        "nearby_polygon_count": nearby,
        "nearby_total_area_km2": 1.5 if nearby else 0.0,
    }


def test_low_rainfall_and_full_response_contract(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(risk_service, "fetch_open_meteo_precipitation", lambda *a, **k: _mock_weather(obs_24h=3.2, fc_24h=2.0))
    monkeypatch.setattr(risk_service, "lookup_flood_inundation_history", lambda *a, **k: _mock_ndem_hit())
    monkeypatch.setattr(risk_service, "lookup_district_for_point", lambda *a, **k: {"district": "Mulugu"})

    res = risk_service.assess_weather_flood_risk(
        {"latitude": 18.2, "longitude": 80.1, "place_name": "Test Town"},
        now_utc=REF_NOW,
    )
    required_keys = {
        "risk_level",
        "risk_score",
        "scoring_method",
        "assessment_timestamp",
        "assessment_type",
        "is_official_warning",
        "location",
        "rainfall_observation",
        "forecast_rainfall",
        "river_water_level",
        "historical_context",
        "official_imd_warnings",
        "thresholds_used",
        "contributing_factors",
        "data_sources",
        "data_freshness",
        "warnings",
        "explanation",
    }
    assert required_keys.issubset(res.keys())
    assert res["risk_level"] == "LOW"
    assert isinstance(res["risk_score"], int)
    assert res["is_official_warning"] is False
    assert res["river_water_level"]["status"] == "UNAVAILABLE"
    assert res["official_imd_warnings"]["available"] is False


def test_heavy_very_heavy_and_extreme_rainfall(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(risk_service, "lookup_flood_inundation_history", lambda *a, **k: _mock_ndem_hit())
    monkeypatch.setattr(risk_service, "lookup_district_for_point", lambda *a, **k: {"district": "Khammam"})

    # Heavy (64.5–115.5 mm) -> MODERATE
    monkeypatch.setattr(risk_service, "fetch_open_meteo_precipitation", lambda *a, **k: _mock_weather(obs_24h=80.0, obs_3d=90.0, fc_24h=10.0))
    heavy = risk_service.assess_weather_flood_risk({"latitude": 17.25, "longitude": 80.15}, now_utc=REF_NOW)
    assert heavy["risk_level"] == "MODERATE"
    assert heavy["rainfall_observation"]["imd_24h_category"] == "Heavy Rainfall"

    # Very Heavy (115.6–204.4 mm) -> HIGH
    monkeypatch.setattr(risk_service, "fetch_open_meteo_precipitation", lambda *a, **k: _mock_weather(obs_24h=140.0, fc_24h=20.0))
    vheavy = risk_service.assess_weather_flood_risk({"latitude": 17.25, "longitude": 80.15}, now_utc=REF_NOW)
    assert vheavy["risk_level"] == "HIGH"
    assert vheavy["rainfall_observation"]["imd_24h_category"] == "Very Heavy Rainfall"

    # Extreme (>= 204.5 mm) -> CRITICAL
    monkeypatch.setattr(risk_service, "fetch_open_meteo_precipitation", lambda *a, **k: _mock_weather(obs_24h=220.0, fc_24h=30.0))
    extreme = risk_service.assess_weather_flood_risk({"latitude": 17.25, "longitude": 80.15}, now_utc=REF_NOW)
    assert extreme["risk_level"] == "CRITICAL"
    assert extreme["rainfall_observation"]["imd_24h_category"] == "Extremely Heavy Rainfall"


def test_rising_river_warning_and_danger_thresholds(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(risk_service, "fetch_open_meteo_precipitation", lambda *a, **k: _mock_weather(obs_24h=4.0, fc_24h=2.0))
    monkeypatch.setattr(risk_service, "lookup_flood_inundation_history", lambda *a, **k: _mock_ndem_hit())
    monkeypatch.setattr(risk_service, "lookup_district_for_point", lambda *a, **k: {"district": "Bhadradri Kothagudem"})
    fresh_ts = (REF_NOW - timedelta(minutes=30)).isoformat()

    # Rising river below warning level (Bhadrachalam warning=45.72, danger=48.77) -> MODERATE
    rising = risk_service.assess_weather_flood_risk(
        {
            "latitude": 17.67,
            "longitude": 80.89,
            "river_observation": {
                "station_name": "Bhadrachalam",
                "water_level_m": 42.0,
                "observed_at": fresh_ts,
                "trend_m_per_hr": 0.4,
            },
        },
        now_utc=REF_NOW,
    )
    assert rising["risk_level"] == "MODERATE"
    assert rising["river_water_level"]["threshold_matched"] is True
    assert any(f["factor"] == "river_level_rising_trend" for f in rising["contributing_factors"])

    # Crossing warning level (46.2 >= 45.72, < 48.77) -> HIGH
    warn = risk_service.assess_weather_flood_risk(
        {
            "latitude": 17.67,
            "longitude": 80.89,
            "river_observation": {
                "station_name": "Bhadrachalam",
                "water_level_m": 46.2,
                "observed_at": fresh_ts,
            },
        },
        now_utc=REF_NOW,
    )
    assert warn["risk_level"] == "HIGH"
    assert warn["river_water_level"]["status"] == "ABOVE_NORMAL_WARNING_EXCEEDED"

    # Crossing danger level (49.5 >= 48.77) -> CRITICAL
    danger = risk_service.assess_weather_flood_risk(
        {
            "latitude": 17.67,
            "longitude": 80.89,
            "river_observation": {
                "station_name": "Bhadrachalam",
                "water_level_m": 49.5,
                "observed_at": fresh_ts,
            },
        },
        now_utc=REF_NOW,
    )
    assert danger["risk_level"] == "CRITICAL"
    assert danger["river_water_level"]["status"] == "SEVERE_FLOOD_DANGER_EXCEEDED"


def test_missing_weather_historical_only_and_stale_observations(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(risk_service, "lookup_district_for_point", lambda *a, **k: {"district": "Bhadradri Kothagudem"})
    # Historical footprint present, NO current weather -> MUST be INSUFFICIENT_DATA (never LOW or CRITICAL)
    monkeypatch.setattr(risk_service, "lookup_flood_inundation_history", lambda *a, **k: _mock_ndem_hit(inside=True, nearby=8))
    monkeypatch.setattr(risk_service, "fetch_open_meteo_precipitation", lambda *a, **k: _mock_weather(available=False))

    missing = risk_service.assess_weather_flood_risk({"latitude": 17.876, "longitude": 80.876}, now_utc=REF_NOW)
    assert missing["risk_level"] == "INSUFFICIENT_DATA"
    assert missing["risk_score"] is None
    assert missing["historical_context"]["point_inside_ndem_polygon"] is True

    # Stale weather (>6h old) -> INSUFFICIENT_DATA
    monkeypatch.setattr(risk_service, "fetch_open_meteo_precipitation", lambda *a, **k: _mock_weather(obs_24h=150.0, obs_age_hours=12.0))
    stale_w = risk_service.assess_weather_flood_risk({"latitude": 17.876, "longitude": 80.876}, now_utc=REF_NOW)
    assert stale_w["risk_level"] == "INSUFFICIENT_DATA"
    assert stale_w["risk_score"] is None
    assert stale_w["data_freshness"]["weather_is_stale"] is True

    # Fresh low weather + stale river observation above danger -> skips stale river escalation!
    monkeypatch.setattr(risk_service, "fetch_open_meteo_precipitation", lambda *a, **k: _mock_weather(obs_24h=2.0, fc_24h=1.0))
    stale_r = risk_service.assess_weather_flood_risk(
        {
            "latitude": 17.67,
            "longitude": 80.89,
            "river_observation": {
                "station_name": "Bhadrachalam",
                "water_level_m": 52.0,
                "observed_at": (REF_NOW - timedelta(hours=18)).isoformat(),
            },
        },
        now_utc=REF_NOW,
    )
    assert stale_r["risk_level"] == "LOW"
    assert stale_r["river_water_level"]["status"] == "STALE"
    assert any("stale" in w.lower() for w in stale_r["warnings"])


def test_missing_official_thresholds_for_unmapped_gauge(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(risk_service, "fetch_open_meteo_precipitation", lambda *a, **k: _mock_weather(obs_24h=2.0, fc_24h=2.0))
    monkeypatch.setattr(risk_service, "lookup_flood_inundation_history", lambda *a, **k: _mock_ndem_hit())
    monkeypatch.setattr(risk_service, "lookup_district_for_point", lambda *a, **k: {"district": "Kumuram Bheem Asifabad"})

    res = risk_service.assess_weather_flood_risk(
        {
            "latitude": 19.36,
            "longitude": 79.29,
            "river_observation": {
                "station_name": "Asifabad",
                "water_level_m": 180.0,
                "observed_at": (REF_NOW - timedelta(minutes=20)).isoformat(),
            },
        },
        now_utc=REF_NOW,
    )
    assert res["river_water_level"]["threshold_matched"] is False
    assert res["river_water_level"]["status"] == "THRESHOLDS_UNAVAILABLE"
    assert res["risk_level"] == "LOW"
    assert any("never transferred" in w.lower() for w in res["warnings"])


def test_api_endpoint_valid_and_invalid_location(monkeypatch: pytest.MonkeyPatch):
    fresh_weather = _mock_weather(obs_24h=10.0, fc_24h=5.0)
    fresh_weather["latest_observation_time"] = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    monkeypatch.setattr(risk_service, "fetch_open_meteo_precipitation", lambda *a, **k: fresh_weather)
    monkeypatch.setattr(risk_service, "lookup_flood_inundation_history", lambda *a, **k: _mock_ndem_hit())
    monkeypatch.setattr(risk_service, "lookup_district_for_point", lambda *a, **k: {"district": "Hyderabad"})

    resp = client.post("/api/risk/weather-assessment", json={"latitude": 17.385, "longitude": 78.4867})
    assert resp.status_code == 200
    body = resp.json()
    assert body["risk_level"] == "LOW"
    assert body["is_official_warning"] is False

    # Invalid coordinates rejected by Pydantic validation (422)
    assert client.post("/api/risk/weather-assessment", json={"latitude": 999, "longitude": 78.4}).status_code == 422
    assert client.post("/api/risk/weather-assessment", json={"latitude": 17.3}).status_code == 422


def test_open_meteo_provider_parsing_with_mocked_http(monkeypatch: pytest.MonkeyPatch):
    times = [(REF_NOW + timedelta(hours=h)).strftime("%Y-%m-%dT%H:00") for h in range(-168, 73)]
    precip = [1.0 if -24 <= h <= 0 else (2.0 if 1 <= h <= 24 else 0.0) for h in range(-168, 73)]

    class _FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"hourly": {"time": times, "precipitation": precip}}

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, params=None):
            return _FakeResponse()

    monkeypatch.setattr(weather_provider.httpx, "Client", _FakeClient)
    out = weather_provider.fetch_open_meteo_precipitation(17.385, 78.4867, now_utc=REF_NOW)
    assert out["available"] is True
    assert out["observed_24h_mm"] == 25.0
    assert out["forecast_24h_mm"] == 48.0
    assert out["provenance"] == "live_nwp_estimate"
