"""Transparent, rule-based weather-based flood risk assessment for RescueNet-AI.

IMPORTANT:
- This is NOT an officially validated flood-forecasting or warning system.
- Preserves genuine_flood_risk (ML flood-occurrence classifier) as UNAVAILABLE.
- Never classifies missing/stale weather data as LOW.
- Never issues CRITICAL from historical flood records alone.
- Uses official IMD 24h rainfall categories and official CWC station thresholds
  strictly when matched by exact normalized station name.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.ml_services.flood_inundation_service import lookup_flood_inundation_history
from backend.ml_services.schemas import RiverObservationInput, WeatherFloodRiskRequest
from backend.ml_services.thresholds_service import _load_thresholds_registry
from backend.ml_services.weather_provider import fetch_open_meteo_precipitation
from ml.common.validation import validate_lat_lon
from ml.flood_inundation.spatial_lookup import lookup_district_for_point

STALE_AFTER_HOURS = 6.0
MIN_VALID_HOURS_24H = 12

_TIER_RANK = {"LOW": 0, "MODERATE": 1, "HIGH": 2, "CRITICAL": 3}

# Transparent heuristic modifiers (explicitly documented as non-official thresholds)
OBS_3D_SATURATION_MM = 150.0
OBS_7D_SATURATION_MM = 250.0
FC_72H_SUSTAINED_MM = 150.0
RISING_TREND_M_PER_HR = 0.25


def _normalize_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (ValueError, TypeError):
        return None


def _classify_imd_24h(mm: float) -> str:
    """Official IMD SOP Table 1.5 / 12.12 24-hour rainfall classification."""
    if mm <= 0.0:
        return "No Rain"
    if mm < 2.5:
        return "Very Light Rainfall"
    if mm < 15.6:
        return "Light Rainfall"
    if mm < 64.5:
        return "Moderate Rainfall"
    if mm < 115.6:
        return "Heavy Rainfall"
    if mm < 204.5:
        return "Very Heavy Rainfall"
    return "Extremely Heavy Rainfall"


def _rainfall_tier_and_points(mm_24h: float) -> tuple[str, int]:
    if mm_24h >= 204.5:
        return "CRITICAL", 55
    if mm_24h >= 115.6:
        return "HIGH", 42
    if mm_24h >= 64.5:
        return "MODERATE", 28
    if mm_24h >= 15.6:
        return "LOW", 14
    if mm_24h > 0.0:
        return "LOW", 5
    return "LOW", 0


def _match_cwc_station_exact(station_name: str) -> dict[str, Any] | None:
    """Exact normalized match against verified CWC Telangana threshold stations only."""
    try:
        reg = _load_thresholds_registry()
        stations = reg["cwc_telangana_river_thresholds"]["stations"]
    except (FileNotFoundError, KeyError):
        return None

    target = _normalize_name(station_name)
    for st in stations:
        raw_name = str(st.get("station_name", ""))
        base_name = raw_name.split("(")[0]
        if target in {_normalize_name(raw_name), _normalize_name(base_name)}:
            return st
        # Check explicit alternate spelling inside parentheses if any
        if "(" in raw_name and ")" in raw_name:
            alias = raw_name[raw_name.find("(") + 1 : raw_name.find(")")]
            if target == _normalize_name(alias):
                return st
    return None


def _max_tier(a: str, b: str) -> str:
    return a if _TIER_RANK[a] >= _TIER_RANK[b] else b


def _evaluate_river_observation(
    river_obs: RiverObservationInput | None,
    ref_now: datetime,
    warnings: list[str],
    contributing_factors: list[dict[str, Any]],
) -> tuple[dict[str, Any], str | None, int]:
    if river_obs is None:
        warnings.append(
            "Live river water-level gauge data is unavailable; river threshold checks were not performed."
        )
        return (
            {
                "available": False,
                "status": "UNAVAILABLE",
                "provenance": "unavailable",
                "note": "No live CWC/station river observation supplied. Archived telemetry is not treated as live.",
            },
            None,
            0,
        )

    obs_dt = _parse_iso_utc(river_obs.observed_at)
    age_hours = round((ref_now - obs_dt).total_seconds() / 3600.0, 2) if obs_dt else None
    is_stale = age_hours is None or age_hours > STALE_AFTER_HOURS or age_hours < -1.0
    if is_stale:
        warnings.append(
            f"River observation timestamp ({river_obs.observed_at}) is stale or invalid "
            f"(max age {STALE_AFTER_HOURS:.0f}h); river threshold escalation was skipped."
        )
        return (
            {
                "available": True,
                "status": "STALE",
                "station_name": river_obs.station_name,
                "water_level_m": round(river_obs.water_level_m, 3),
                "observed_at": river_obs.observed_at,
                "trend_m_per_hr": river_obs.trend_m_per_hr,
                "age_hours": age_hours,
                "is_stale": True,
                "threshold_matched": False,
                "provenance": "live_gauge_observation_stale",
            },
            None,
            0,
        )

    cwc = _match_cwc_station_exact(river_obs.station_name)
    trend = river_obs.trend_m_per_hr
    river_info: dict[str, Any] = {
        "available": True,
        "station_name": river_obs.station_name,
        "water_level_m": round(river_obs.water_level_m, 3),
        "observed_at": river_obs.observed_at,
        "trend_m_per_hr": trend,
        "age_hours": age_hours,
        "is_stale": False,
        "provenance": "live_gauge_observation",
    }

    points = 0
    tier: str | None = None

    if cwc is None:
        river_info.update(
            {
                "status": "THRESHOLDS_UNAVAILABLE",
                "threshold_matched": False,
                "warning_level": None,
                "danger_level": None,
                "hfl": None,
            }
        )
        warnings.append(
            f"No verified official CWC warning/danger threshold exists for station '{river_obs.station_name}'. "
            "CWC thresholds from other stations are never transferred."
        )
    else:
        wl = river_obs.water_level_m
        warn_lvl = cwc.get("warning_level")
        danger_lvl = cwc.get("danger_level")
        hfl = cwc.get("hfl")
        river_info.update(
            {
                "threshold_matched": True,
                "matched_cwc_station": cwc.get("station_name"),
                "river": cwc.get("river"),
                "warning_level": warn_lvl,
                "danger_level": danger_lvl,
                "hfl": hfl,
                "threshold_source": cwc.get("official_source"),
            }
        )
        if hfl is not None and wl >= float(hfl):
            river_info["status"] = "EXTREME_FLOOD_HFL_EXCEEDED"
            tier, points = "CRITICAL", 45
            contributing_factors.append(
                {
                    "factor": "river_level_hfl_exceeded",
                    "category": "CWC Extreme Flood",
                    "value": f"{wl:.2f} m >= HFL {float(hfl):.2f} m",
                    "provenance": "live_gauge_observation_vs_official_cwc_threshold",
                    "impact": "critical",
                    "points": 45,
                }
            )
        elif danger_lvl is not None and wl >= float(danger_lvl):
            river_info["status"] = "SEVERE_FLOOD_DANGER_EXCEEDED"
            tier, points = "CRITICAL", 40
            contributing_factors.append(
                {
                    "factor": "river_level_danger_exceeded",
                    "category": "CWC Severe Flood",
                    "value": f"{wl:.2f} m >= Danger {float(danger_lvl):.2f} m",
                    "provenance": "live_gauge_observation_vs_official_cwc_threshold",
                    "impact": "critical",
                    "points": 40,
                }
            )
        elif warn_lvl is not None and wl >= float(warn_lvl):
            river_info["status"] = "ABOVE_NORMAL_WARNING_EXCEEDED"
            tier, points = "HIGH", 28
            contributing_factors.append(
                {
                    "factor": "river_level_warning_exceeded",
                    "category": "CWC Above Normal Flood",
                    "value": f"{wl:.2f} m >= Warning {float(warn_lvl):.2f} m",
                    "provenance": "live_gauge_observation_vs_official_cwc_threshold",
                    "impact": "high",
                    "points": 28,
                }
            )
        else:
            river_info["status"] = "NORMAL_BELOW_WARNING"
            contributing_factors.append(
                {
                    "factor": "river_level_below_threshold",
                    "category": "CWC Normal",
                    "value": f"{wl:.2f} m (below official warning/danger threshold)",
                    "provenance": "live_gauge_observation_vs_official_cwc_threshold",
                    "impact": "low",
                    "points": 0,
                }
            )

    if trend is not None and trend >= RISING_TREND_M_PER_HR:
        points += 10
        if tier is None or tier == "LOW":
            tier = "MODERATE"
        contributing_factors.append(
            {
                "factor": "river_level_rising_trend",
                "category": "Rapid Rise",
                "value": f"+{trend:.2f} m/hr (>= {RISING_TREND_M_PER_HR:.2f} m/hr heuristic)",
                "provenance": "live_gauge_observation",
                "impact": "moderate",
                "points": 10,
            }
        )

    return river_info, tier, points


def _evaluate_historical_context(
    latitude: float,
    longitude: float,
    include_historical: bool,
    warnings: list[str],
) -> tuple[dict[str, Any], int, dict[str, Any] | None]:
    if not include_historical:
        return (
            {
                "available": False,
                "provenance": "historical_archive_1998_2022",
                "note": "Historical flood context lookup skipped by request.",
            },
            0,
            None,
        )
    try:
        hit = lookup_flood_inundation_history(
            {"latitude": latitude, "longitude": longitude, "radius_km": 5.0}
        )
    except FileNotFoundError:
        warnings.append("Historical NDEM flood inundation dataset (1998–2022) is unavailable locally.")
        return (
            {
                "available": False,
                "provenance": "historical_archive_1998_2022",
                "note": "NDEM flood footprint files are not installed locally.",
            },
            0,
            None,
        )

    inside = bool(hit.get("point_inside_ndem_polygon"))
    nearby = int(hit.get("nearby_polygon_count") or 0)
    hist_info = {
        "available": True,
        "provenance": "historical_archive_1998_2022",
        "point_inside_ndem_polygon": inside,
        "nearby_polygon_count": nearby,
        "nearby_total_area_km2": hit.get("nearby_total_area_km2", 0.0),
        "limitation": "Historical satellite footprints (1998–2022) do not contain exact flood dates or depths and cannot trigger HIGH/CRITICAL risk alone.",
    }
    if inside:
        return (
            hist_info,
            5,
            {
                "factor": "historical_flood_footprint_inside",
                "category": "Susceptibility Context Only",
                "value": f"Inside NDEM 1998–2022 polygon ({nearby} mapped areas within 5 km)",
                "provenance": "historical_archive_1998_2022",
                "impact": "context_only",
                "points": 5,
            },
        )
    if nearby > 0:
        return (
            hist_info,
            2,
            {
                "factor": "historical_flood_footprint_nearby",
                "category": "Susceptibility Context Only",
                "value": f"{nearby} NDEM 1998–2022 polygons within 5 km",
                "provenance": "historical_archive_1998_2022",
                "impact": "context_only",
                "points": 2,
            },
        )
    return hist_info, 0, None


def assess_weather_flood_risk(
    payload: WeatherFloodRiskRequest | dict[str, Any],
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Compute a transparent, rule-based weather flood-risk assessment for a location."""
    req = payload if isinstance(payload, WeatherFloodRiskRequest) else WeatherFloodRiskRequest(**payload)
    inside_telangana, coord_warnings = validate_lat_lon(req.latitude, req.longitude)

    ref_now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    warnings: list[str] = list(coord_warnings)
    contributing_factors: list[dict[str, Any]] = []

    resolved_district = req.district
    if not resolved_district:
        try:
            dist_info = lookup_district_for_point(req.latitude, req.longitude)
            if dist_info:
                resolved_district = dist_info.get("district")
        except FileNotFoundError:
            pass

    weather = fetch_open_meteo_precipitation(req.latitude, req.longitude, now_utc=ref_now)
    hist_info, hist_points, hist_factor = _evaluate_historical_context(
        req.latitude, req.longitude, req.include_historical_context, warnings
    )
    if hist_factor is not None:
        contributing_factors.append(hist_factor)

    river_info, river_tier, river_points = _evaluate_river_observation(
        req.river_observation, ref_now, warnings, contributing_factors
    )

    official_imd_warnings = {
        "available": False,
        "source": "IMD Mausam / API Portal (https://api.imd.gov.in)",
        "note": (
            "Automated official IMD district severe-weather warning feeds require portal registration/"
            "whitelisting and are not connected. Always verify active alerts on mausam.imd.gov.in or IMD Hyderabad."
        ),
    }
    warnings.append(
        "Official IMD severe-weather warning alerts are not connected; this is a rule-based weather assessment, not an official alert."
    )

    try:
        reg = _load_thresholds_registry()
        imd_categories = reg["imd_daily_rainfall_categories"]["categories"]
    except (FileNotFoundError, KeyError):
        imd_categories = []

    thresholds_used = {
        "official_imd_24h_categories": imd_categories,
        "matched_cwc_station": (
            {
                "station_name": river_info.get("matched_cwc_station"),
                "river": river_info.get("river"),
                "warning_level": river_info.get("warning_level"),
                "danger_level": river_info.get("danger_level"),
                "hfl": river_info.get("hfl"),
                "source": river_info.get("threshold_source"),
            }
            if river_info.get("threshold_matched")
            else None
        ),
        "heuristic_modifiers_non_official": {
            "observed_3d_saturation_mm": OBS_3D_SATURATION_MM,
            "observed_7d_saturation_mm": OBS_7D_SATURATION_MM,
            "forecast_72h_sustained_mm": FC_72H_SUSTAINED_MM,
            "river_rising_trend_m_per_hr": RISING_TREND_M_PER_HR,
            "historical_inside_points": 5,
            "historical_nearby_points": 2,
            "stale_after_hours": STALE_AFTER_HOURS,
        },
    }

    data_sources = [
        {
            "name": "Open-Meteo Forecast API",
            "type": "weather_precipitation_past_and_forecast",
            "provenance": weather.get("provenance", "unavailable"),
            "status": "AVAILABLE" if weather.get("available") else "UNAVAILABLE",
        },
        {
            "name": "Official IMD/CWC Thresholds Registry (SOP PDFs)",
            "type": "official_reference_thresholds",
            "provenance": "official_reference",
            "status": "AVAILABLE" if imd_categories else "UNAVAILABLE",
        },
        {
            "name": "NDEM Flood Inundation Archive (1998–2022)",
            "type": "historical_flood_footprints",
            "provenance": "historical_archive_1998_2022",
            "status": "AVAILABLE" if hist_info.get("available") else "UNAVAILABLE",
        },
        {
            "name": "Live River Gauge Observation",
            "type": "river_water_level",
            "provenance": river_info.get("provenance", "unavailable"),
            "status": "AVAILABLE" if (river_info.get("available") and not river_info.get("is_stale")) else river_info.get("status", "UNAVAILABLE"),
        },
        {
            "name": "Official IMD Severe-Weather Warnings",
            "type": "official_weather_warnings",
            "provenance": "unavailable",
            "status": "UNAVAILABLE",
        },
    ]

    latest_weather_dt = _parse_iso_utc(weather.get("latest_observation_time"))
    weather_age_hours = (
        round((ref_now - latest_weather_dt).total_seconds() / 3600.0, 2)
        if latest_weather_dt is not None
        else None
    )
    weather_is_stale = (
        weather_age_hours is None or weather_age_hours > STALE_AFTER_HOURS or weather_age_hours < -1.0
    )

    obs_24h = weather.get("observed_24h_mm")
    fc_24h = weather.get("forecast_24h_mm")
    obs_3d = weather.get("observed_3d_mm")
    obs_7d = weather.get("observed_7d_mm")
    fc_72h = weather.get("forecast_72h_mm")

    data_freshness = {
        "weather_observation_time": weather.get("latest_observation_time"),
        "weather_age_hours": weather_age_hours,
        "weather_is_stale": weather_is_stale if weather.get("available") else None,
        "stale_threshold_hours": STALE_AFTER_HOURS,
        "river_observation_time": river_info.get("observed_at"),
        "river_age_hours": river_info.get("age_hours"),
        "river_is_stale": river_info.get("is_stale"),
    }

    rainfall_observation = {
        "available": bool(weather.get("available") and obs_24h is not None),
        "observed_24h_mm": obs_24h,
        "observed_3d_mm": obs_3d,
        "observed_7d_mm": obs_7d,
        "imd_24h_category": _classify_imd_24h(obs_24h) if obs_24h is not None else None,
        "valid_hours_24h": weather.get("observed_24h_valid_hours", 0),
        "provenance": weather.get("provenance", "unavailable"),
    }
    forecast_rainfall = {
        "available": bool(weather.get("available") and fc_24h is not None),
        "forecast_24h_mm": fc_24h,
        "forecast_72h_mm": fc_72h,
        "forecast_max_hourly_mm": weather.get("forecast_max_hourly_mm"),
        "imd_next_24h_category": _classify_imd_24h(fc_24h) if fc_24h is not None else None,
        "valid_hours_24h": weather.get("forecast_24h_valid_hours", 0),
        "provenance": "forecast_nwp" if weather.get("available") else "unavailable",
    }

    location_out = {
        "latitude": req.latitude,
        "longitude": req.longitude,
        "district": resolved_district,
        "mandal": req.mandal,
        "place_name": req.place_name,
        "inside_telangana_bounds": inside_telangana,
    }

    scoring_method = (
        "Additive heuristic risk index (0–100, NOT a probability) combining official IMD 24h rainfall bands, "
        "official CWC river thresholds (when matched by exact station name), multi-day saturation modifiers, "
        "and minor historical susceptibility context. Returns INSUFFICIENT_DATA when recent or forecast weather "
        "data is missing or stale (>6h)."
    )

    # Strict insufficient-data gate: never classify missing/stale weather as LOW or CRITICAL
    if not weather.get("available"):
        warnings.append(weather.get("error") or "Current weather observation and forecast data are unavailable.")
        return {
            "risk_level": "INSUFFICIENT_DATA",
            "risk_score": None,
            "scoring_method": scoring_method,
            "assessment_timestamp": ref_now.isoformat(),
            "assessment_type": "rule_based_weather_flood_risk",
            "is_official_warning": False,
            "location": location_out,
            "rainfall_observation": rainfall_observation,
            "forecast_rainfall": forecast_rainfall,
            "river_water_level": river_info,
            "historical_context": hist_info,
            "official_imd_warnings": official_imd_warnings,
            "thresholds_used": thresholds_used,
            "contributing_factors": contributing_factors,
            "data_sources": data_sources,
            "data_freshness": data_freshness,
            "warnings": warnings,
            "explanation": (
                "Insufficient live weather data to assess current flood risk. Historical records or missing feeds "
                "cannot be used to classify a location as LOW or CRITICAL."
            ),
        }

    if obs_24h is None or fc_24h is None:
        warnings.append("Essential 24h precipitation observation or 24h forecast is missing.")
        return {
            "risk_level": "INSUFFICIENT_DATA",
            "risk_score": None,
            "scoring_method": scoring_method,
            "assessment_timestamp": ref_now.isoformat(),
            "assessment_type": "rule_based_weather_flood_risk",
            "is_official_warning": False,
            "location": location_out,
            "rainfall_observation": rainfall_observation,
            "forecast_rainfall": forecast_rainfall,
            "river_water_level": river_info,
            "historical_context": hist_info,
            "official_imd_warnings": official_imd_warnings,
            "thresholds_used": thresholds_used,
            "contributing_factors": contributing_factors,
            "data_sources": data_sources,
            "data_freshness": data_freshness,
            "warnings": warnings,
            "explanation": (
                "Essential recent 24-hour or next-24-hour precipitation data is missing. "
                "Risk level is reported as INSUFFICIENT_DATA rather than assuming LOW risk."
            ),
        }

    if weather_is_stale:
        warnings.append(
            f"Weather observation data is stale (age={weather_age_hours}h; max allowed={STALE_AFTER_HOURS:.0f}h)."
        )
        return {
            "risk_level": "INSUFFICIENT_DATA",
            "risk_score": None,
            "scoring_method": scoring_method,
            "assessment_timestamp": ref_now.isoformat(),
            "assessment_type": "rule_based_weather_flood_risk",
            "is_official_warning": False,
            "location": location_out,
            "rainfall_observation": rainfall_observation,
            "forecast_rainfall": forecast_rainfall,
            "river_water_level": river_info,
            "historical_context": hist_info,
            "official_imd_warnings": official_imd_warnings,
            "thresholds_used": thresholds_used,
            "contributing_factors": contributing_factors,
            "data_sources": data_sources,
            "data_freshness": data_freshness,
            "warnings": warnings,
            "explanation": (
                f"Latest weather data is stale (>{STALE_AFTER_HOURS:.0f} hours old) and cannot represent current conditions. "
                "Risk level is reported as INSUFFICIENT_DATA."
            ),
        }

    # --- Compute transparent rule-based risk score and level ---
    obs_tier, obs_pts = _rainfall_tier_and_points(obs_24h)
    fc_tier_raw, fc_pts_raw = _rainfall_tier_and_points(fc_24h)
    # Unverified forecast alone is capped at HIGH (cannot independently emit CRITICAL)
    fc_tier = "HIGH" if fc_tier_raw == "CRITICAL" else fc_tier_raw
    fc_pts = min(fc_pts_raw, 30)

    contributing_factors.append(
        {
            "factor": "observed_24h_rainfall",
            "category": _classify_imd_24h(obs_24h),
            "value": f"{obs_24h:.1f} mm (past 24h NWP estimate)",
            "provenance": weather.get("provenance", "live_nwp_estimate"),
            "impact": obs_tier.lower(),
            "points": obs_pts,
        }
    )
    contributing_factors.append(
        {
            "factor": "forecast_24h_rainfall",
            "category": _classify_imd_24h(fc_24h),
            "value": f"{fc_24h:.1f} mm (next 24h forecast)",
            "provenance": "forecast_nwp",
            "impact": fc_tier.lower(),
            "points": fc_pts,
        }
    )

    total_points = obs_pts + fc_pts + river_points + hist_points

    if obs_3d is not None and obs_3d >= OBS_3D_SATURATION_MM:
        total_points += 10
        contributing_factors.append(
            {
                "factor": "observed_3d_accumulation",
                "category": "Multi-day Saturation (Heuristic)",
                "value": f"{obs_3d:.1f} mm (past 3 days >= {OBS_3D_SATURATION_MM:.0f} mm)",
                "provenance": weather.get("provenance", "live_nwp_estimate"),
                "impact": "moderate",
                "points": 10,
            }
        )
    if obs_7d is not None and obs_7d >= OBS_7D_SATURATION_MM:
        total_points += 10
        contributing_factors.append(
            {
                "factor": "observed_7d_accumulation",
                "category": "Weekly Saturation (Heuristic)",
                "value": f"{obs_7d:.1f} mm (past 7 days >= {OBS_7D_SATURATION_MM:.0f} mm)",
                "provenance": weather.get("provenance", "live_nwp_estimate"),
                "impact": "moderate",
                "points": 10,
            }
        )
    if fc_72h is not None and fc_72h >= FC_72H_SUSTAINED_MM:
        total_points += 8
        contributing_factors.append(
            {
                "factor": "forecast_72h_accumulation",
                "category": "Sustained Upcoming Rain (Heuristic)",
                "value": f"{fc_72h:.1f} mm (next 72h >= {FC_72H_SUSTAINED_MM:.0f} mm)",
                "provenance": "forecast_nwp",
                "impact": "moderate",
                "points": 8,
            }
        )

    risk_level = _max_tier(obs_tier, fc_tier)
    if river_tier is not None:
        risk_level = _max_tier(risk_level, river_tier)

    # Documented escalation rules for sustained severe rainfall
    if risk_level == "MODERATE" and obs_24h >= 64.5 and obs_3d is not None and obs_3d >= OBS_3D_SATURATION_MM:
        risk_level = "HIGH"
    if obs_24h >= 115.6 and fc_24h >= 115.6:
        risk_level = "CRITICAL"

    risk_score = min(100, total_points)

    area_label = req.place_name or resolved_district or f"({req.latitude:.3f}, {req.longitude:.3f})"
    parts = [
        f"Weather-based flood risk assessment for {area_label}: {risk_level} (heuristic score {risk_score}/100).",
        f"Past 24h precipitation: {obs_24h:.1f} mm ({_classify_imd_24h(obs_24h)}).",
        f"Next 24h forecast: {fc_24h:.1f} mm ({_classify_imd_24h(fc_24h)}).",
    ]
    if river_info.get("available") and not river_info.get("is_stale"):
        parts.append(
            f"River gauge {river_info.get('station_name')}: {river_info.get('water_level_m')} m ({river_info.get('status')})."
        )
    parts.append(
        "This is a rule-based weather risk assessment, not an official IMD/CWC flood alert."
    )

    return {
        "risk_level": risk_level,
        "risk_score": risk_score,
        "scoring_method": scoring_method,
        "assessment_timestamp": ref_now.isoformat(),
        "assessment_type": "rule_based_weather_flood_risk",
        "is_official_warning": False,
        "location": location_out,
        "rainfall_observation": rainfall_observation,
        "forecast_rainfall": forecast_rainfall,
        "river_water_level": river_info,
        "historical_context": hist_info,
        "official_imd_warnings": official_imd_warnings,
        "thresholds_used": thresholds_used,
        "contributing_factors": contributing_factors,
        "data_sources": data_sources,
        "data_freshness": data_freshness,
        "warnings": warnings,
        "explanation": " ".join(parts),
    }
