"""Free, keyless weather data provider using the Open-Meteo Forecast API.

Fetches hourly precipitation covering past 7 days (reanalysis/NWP estimate, NOT an
official IMD ground gauge) and next 3 days (forecast) for a given WGS84 coordinate.
Never fabricates rainfall values when the upstream service is unreachable or incomplete.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import httpx

logger = logging.getLogger(__name__)

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
DEFAULT_TIMEOUT_SECONDS = 8.0


def _parse_iso_utc(raw: str) -> datetime | None:
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (ValueError, TypeError):
        return None


def _sum_valid(values: list[float | int | None]) -> float | None:
    nums = [float(v) for v in values if v is not None and not isinstance(v, bool)]
    if not nums:
        return None
    return round(sum(nums), 2)


def fetch_open_meteo_precipitation(
    latitude: float,
    longitude: float,
    now_utc: datetime | None = None,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Fetch past 7-day & next 72-hour precipitation from Open-Meteo (free, no API key).

    Returns a normalized dictionary with explicit availability, provenance, and
    freshness timestamps. On network/API failure returns available=False with no
    fabricated numbers.
    """
    ref_now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    params = {
        "latitude": round(float(latitude), 5),
        "longitude": round(float(longitude), 5),
        "hourly": "precipitation",
        "past_days": 7,
        "forecast_days": 3,
        "timezone": "GMT",
    }

    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.get(OPEN_METEO_FORECAST_URL, params=params)
            resp.raise_for_status()
            payload = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Open-Meteo weather fetch unavailable (%s)", type(exc).__name__)
        return {
            "available": False,
            "source_name": "Open-Meteo Forecast API",
            "source_url": OPEN_METEO_FORECAST_URL,
            "provenance": "unavailable",
            "error": "Live weather feed could not be reached.",
        }

    hourly = payload.get("hourly") if isinstance(payload, dict) else None
    times = hourly.get("time") if isinstance(hourly, dict) else None
    precip = hourly.get("precipitation") if isinstance(hourly, dict) else None
    if not isinstance(times, list) or not isinstance(precip, list) or len(times) != len(precip) or not times:
        return {
            "available": False,
            "source_name": "Open-Meteo Forecast API",
            "source_url": OPEN_METEO_FORECAST_URL,
            "provenance": "unavailable",
            "error": "Weather API returned incomplete hourly precipitation data.",
        }

    past_24h: list[float | None] = []
    past_3d: list[float | None] = []
    past_7d: list[float | None] = []
    next_24h: list[float | None] = []
    next_72h: list[float | None] = []
    latest_past_dt: datetime | None = None

    for raw_t, raw_v in zip(times, precip):
        dt = _parse_iso_utc(str(raw_t))
        if dt is None:
            continue
        val: float | None = None
        if raw_v is not None and not isinstance(raw_v, bool):
            try:
                fval = float(raw_v)
                if fval >= 0.0:
                    val = fval
            except (TypeError, ValueError):
                val = None

        delta_hours = (ref_now - dt).total_seconds() / 3600.0
        if 0.0 <= delta_hours <= 168.0:
            past_7d.append(val)
            if delta_hours <= 72.0:
                past_3d.append(val)
            if delta_hours <= 24.0:
                past_24h.append(val)
            if val is not None and (latest_past_dt is None or dt > latest_past_dt):
                latest_past_dt = dt
        elif -72.0 <= delta_hours < 0.0:
            next_72h.append(val)
            if delta_hours >= -24.0:
                next_24h.append(val)

    obs_24h = _sum_valid(past_24h)
    obs_3d = _sum_valid(past_3d)
    obs_7d = _sum_valid(past_7d)
    fc_24h = _sum_valid(next_24h)
    fc_72h = _sum_valid(next_72h)
    fc_24h_vals = [float(v) for v in next_24h if v is not None]
    fc_max_hourly = round(max(fc_24h_vals), 2) if fc_24h_vals else None

    return {
        "available": True,
        "source_name": "Open-Meteo Forecast API",
        "source_url": OPEN_METEO_FORECAST_URL,
        "provenance": "live_nwp_estimate",
        "provenance_note": (
            "Hourly precipitation past/forecast series from Open-Meteo NWP assimilation "
            "(not an official IMD ground-gauge observation)."
        ),
        "latest_observation_time": latest_past_dt.isoformat() if latest_past_dt else None,
        "observed_24h_mm": obs_24h,
        "observed_3d_mm": obs_3d,
        "observed_7d_mm": obs_7d,
        "forecast_24h_mm": fc_24h,
        "forecast_72h_mm": fc_72h,
        "forecast_max_hourly_mm": fc_max_hourly,
        "observed_24h_valid_hours": sum(1 for v in past_24h if v is not None),
        "forecast_24h_valid_hours": sum(1 for v in next_24h if v is not None),
    }
