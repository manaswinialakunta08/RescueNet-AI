"""Pydantic v2 request & response contracts for RescueNet-AI ML services."""

from __future__ import annotations

import math
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator


class RainfallPredictRequest(BaseModel):
    station: str = Field(..., min_length=1)
    district: str = Field(..., min_length=1)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    timestamp: str = Field(..., description="YYYY-MM-DD HH:MM")
    rainfall_current: float = Field(..., ge=0.0)
    rainfall_lag_1h: float | None = Field(default=None, ge=0.0)
    rainfall_lag_2h: float | None = Field(default=None, ge=0.0)
    rainfall_lag_3h: float | None = Field(default=None, ge=0.0)
    rainfall_lag_4h: float | None = Field(default=None, ge=0.0)
    rainfall_lag_5h: float | None = Field(default=None, ge=0.0)


class WaterLevel006PredictRequest(BaseModel):
    station: str = Field(..., min_length=1)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    mean_sea_level: float
    timestamp: str = Field(..., description="YYYY-MM-DD HH:MM")
    hourly_history_25h: list[float] = Field(..., min_length=25, max_length=25)


class WaterLevel007PredictRequest(BaseModel):
    station: str = Field(default="Poduttur")
    timestamp: str = Field(..., description="YYYY-MM-DD HH:MM (>= 2022-11-12 17:00)")
    hourly_history_25h: list[float] = Field(..., min_length=25, max_length=25)


class DailyDischargePoint(BaseModel):
    date: str = Field(..., description="YYYY-MM-DD")
    discharge_m3_s: float = Field(..., ge=0.0)


class RiverDischargeHistoricalRequest(BaseModel):
    station: str = Field(default="BAYYARAM")
    daily_records: list[DailyDischargePoint] = Field(..., min_length=2)
    use_delta_model: bool = Field(default=False)


class FloodInundationLookupRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    radius_km: float = Field(default=5.0, gt=0.0, le=100.0)


class LocationQueryRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    radius_km: float = Field(default=5.0, gt=0.0, le=100.0)
    district: str | None = Field(default=None)
    mandal: str | None = Field(default=None)
    place_name: str | None = Field(default=None)


class IMDDailyPoint(BaseModel):
    date: str = Field(..., description="YYYY-MM-DD")
    rainfall_mean_mm: float = Field(..., ge=0.0)
    rainfall_max_mm: float | None = Field(default=None, ge=0.0)


class IMDNextDayPredictRequest(BaseModel):
    district: str = Field(..., min_length=1)
    daily_history_30d: list[IMDDailyPoint] = Field(..., min_length=30)
    state_context: dict[str, float | int] | None = Field(default=None)


class MLServiceEnvelope(BaseModel):
    component_name: str
    status: str
    approved_for_application: bool
    data: dict[str, Any]


class RainfallPredictResponse(BaseModel):
    component_name: str
    readiness_status: str
    approved_for_application: bool
    station: str
    district: str
    timestamp: str
    unit: str
    model_name: str
    predicted_next_hour_rainfall_mm: float
    raw_ml_prediction_mm: float
    persistence_baseline_mm: float
    recommended_operational_approach: str
    baseline_note: str
    warnings: list[str]
    scope_disclaimer: str


class WaterLevelPredictResponse(BaseModel):
    component_name: str
    readiness_status: str
    approved_for_application: bool
    unit: str
    dataset: str
    model: str
    target_mode: str
    station: str
    applicable_regime: str
    timestamp: str
    current_water_level_m: float
    predicted_next_hour_water_level_m: float
    predicted_1h_change_m: float
    persistence_baseline_m: float
    warnings: list[str]
    scope_disclaimer: str


class IMDPredictResponse(BaseModel):
    component_name: str
    readiness_status: str
    approved_for_application: bool
    district: str
    base_date: str
    target_date: str
    observation_window: str
    unit: str
    model_name: str
    predicted_next_day_rainfall_mm: float
    predicted_imd_category: str
    persistence_baseline_mm: float
    warnings: list[str]
    scope_disclaimer: str


class ChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def _reject_blank_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("History message content must not be empty.")
        return cleaned


class ChatSessionContext(BaseModel):
    district: str | None = Field(default=None, max_length=120)
    place_name: str | None = Field(default=None, max_length=200)
    coordinates: tuple[float, float] | None = Field(default=None)

    @field_validator("coordinates")
    @classmethod
    def _validate_coordinates(
        cls, value: tuple[float, float] | None
    ) -> tuple[float, float] | None:
        if value is None:
            return None
        lat, lon = value
        if not (math.isfinite(lat) and math.isfinite(lon)):
            raise ValueError("coordinates must contain finite latitude and longitude values.")
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise ValueError("coordinates must be valid WGS84 [latitude, longitude] bounds.")
        return (float(lat), float(lon))


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    history: list[ChatHistoryMessage] = Field(default_factory=list, max_length=20)
    session_context: ChatSessionContext | None = Field(default=None)

    @field_validator("message")
    @classmethod
    def _reject_blank_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message must not be empty or whitespace.")
        return cleaned


class ChatResponse(BaseModel):
    reply: str
    citations: list[str] = Field(default_factory=list)
    mode: str = "llm_grounded"


class RiverObservationInput(BaseModel):
    station_name: str = Field(..., min_length=1, max_length=120)
    water_level_m: float = Field(..., gt=0.0, le=10000.0)
    observed_at: str = Field(..., description="ISO-8601 observation timestamp")
    trend_m_per_hr: float | None = Field(
        default=None,
        description="Observed hourly rate of water-level change (m/hr); positive means rising.",
    )


class WeatherFloodRiskRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    district: str | None = Field(default=None, max_length=120)
    mandal: str | None = Field(default=None, max_length=120)
    place_name: str | None = Field(default=None, max_length=200)
    river_observation: RiverObservationInput | None = Field(default=None)
    include_historical_context: bool = Field(default=True)


class WeatherFloodRiskResponse(BaseModel):
    risk_level: Literal["LOW", "MODERATE", "HIGH", "CRITICAL", "INSUFFICIENT_DATA"]
    risk_score: int | None
    scoring_method: str
    assessment_timestamp: str
    assessment_type: str
    is_official_warning: bool
    location: dict[str, Any]
    rainfall_observation: dict[str, Any]
    forecast_rainfall: dict[str, Any]
    river_water_level: dict[str, Any]
    historical_context: dict[str, Any]
    official_imd_warnings: dict[str, Any]
    thresholds_used: dict[str, Any]
    contributing_factors: list[dict[str, Any]]
    data_sources: list[dict[str, Any]]
    data_freshness: dict[str, Any]
    warnings: list[str]
    explanation: str
