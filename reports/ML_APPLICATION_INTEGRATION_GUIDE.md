# RescueNet-AI — Backend ML Application Integration Guide

This guide explains how the **FastAPI** backend imports and calls every verified ML, GIS, and official threshold component in [`backend/ml_services/`](file:///c:/Users/ASUS/RescueNet-AI/backend/ml_services/).

---

## 1. Architecture Overview

```text
FastAPI Route / Controller
   └── imports from `backend.ml_services`
         ├── predict_next_hour_rainfall(...)         [PARTIALLY READY — Experimental + Persistence]
         ├── predict_next_hour_water_level_006(...)  [PARTIALLY READY — >=5m Delta + Persistence]
         ├── predict_next_hour_water_level_007(...)  [PARTIALLY READY — Poduttur Post-Nov-2022 Delta]
         ├── predict_next_day_imd_rainfall(...)      [PARTIALLY READY — 33-District IMD ExtraTrees]
         ├── get_imd_rainfall_status(...)            [PARTIALLY READY — 10-Yr Climatology & Status]
         ├── lookup_flood_inundation_history(...)    [PARTIALLY READY — 33-District Verified NDEM GIS]
         ├── get_official_thresholds_summary(...)    [PARTIALLY READY — 7 IMD Tiers + 9 CWC Sites]
         ├── get_telangana_location_ml_summary(...)  [READY — Unified Location, District, GIS & Status]
         ├── predict_next_day_discharge_historical() [NOT READY — 2003-2008 Historical Benchmark Only]
         ├── get_flood_risk_status(...)              [NOT READY — UNAVAILABLE Safety Response]
         └── load_ml_registry()                      [Reads ml/models/ml_registry.json]
```

**Important Engineering Note:** Underlying domain scripts (`ml/rainfall/08_prediction.py`, `ml/water_level/20_prediction_006.py`, `ml/river_discharge/09_prediction.py`, `ml/imd_rainfall/05_prediction_imd.py`) share module conventions inside their respective directories. Always call via [`backend.ml_services`](file:///c:/Users/ASUS/RescueNet-AI/backend/ml_services/__init__.py) or [`ml.common.validation.load_module_from_path`](file:///c:/Users/ASUS/RescueNet-AI/ml/common/validation.py) so each domain's imports remain isolated inside the shared FastAPI worker process.

---

## 2. Python Integration Examples (Tested & Importable)

### A. Next-Hour Rainfall Forecast (`PARTIALLY READY`)
```python
from backend.ml_services import predict_next_hour_rainfall

result = predict_next_hour_rainfall({
    "station": "Lanka sagar",
    "district": "KHAMMAM",
    "latitude": 17.206,
    "longitude": 80.657,
    "timestamp": "2025-07-21 16:00:00",
    "rainfall_current": 4.0,
    "rainfall_lag_1h": 2.0,
})
```
**Key Output Fields:** `predicted_next_hour_rainfall_mm`, `persistence_baseline_mm`, `baseline_note`, `warnings`, `scope_disclaimer`. **Always render `persistence_baseline_mm` alongside the ML forecast in the UI.**

### B. Next-Hour Water-Level Forecast — Dataset `006` (`PARTIALLY READY`)
```python
from backend.ml_services import predict_next_hour_water_level_006

result = predict_next_hour_water_level_006({
    "station": "Asifabad",
    "latitude": 19.359175,
    "longitude": 79.306053,
    "mean_sea_level": 185.0,
    "timestamp": "2025-04-06 16:00:00",
    "hourly_history_25h": [187.92] * 25,  # exact consecutive [t-24h .. t]
})
```
**Validation Rules Enforced:** Rejects `len(hourly_history_25h) != 25`, `NaN/inf`, or values `<= 0` or `> 10000` with `ValidationError` / `ValueError`. Emits regime warnings if any reading is `< 5.0 m` (`flag_lt_5m_regime`).

### C. Next-Hour Water-Level Forecast — Dataset `007` Poduttur (`PARTIALLY READY`)
```python
from backend.ml_services import predict_next_hour_water_level_007

result = predict_next_hour_water_level_007({
    "station": "Poduttur",
    "timestamp": "2024-12-20 15:00:00",
    "hourly_history_25h": [539.21] * 25,
})
```
**Validation Rules Enforced:** Accepts ONLY `station="Poduttur"`, `timestamp >= 2022-11-12 17:00`, and post-shift elevation readings (`>= 100.0 m`). Forces `007_post_delta` (`007_abs` is disabled due to poor extrapolation).

### D. Next-Day District IMD Rainfall Forecast & Climatology (`PARTIALLY READY`)
```python
from backend.ml_services import get_imd_rainfall_status, predict_next_day_imd_rainfall

status = get_imd_rainfall_status("Bhadradri Kothagudem")

pred = predict_next_day_imd_rainfall({
    "district": "Bhadradri Kothagudem",
    "daily_history_30d": [
        {"date": "2024-06-13", "rainfall_mean_mm": 0.0},
        # ... strictly 30 consecutive YYYY-MM-DD entries through base date ...
    ],
})
```
**Validation Rules Enforced:** Accepts ONLY the `33` verified Telangana districts, requires `>= 30` strictly consecutive dates (rejects missing calendar gaps and negative values), classifies predictions using official IMD 24h tiers (`08:30 IST`), and flags `2025` inputs as provisional-verification pending.

### E. Official IMD & CWC Threshold Reference (`PARTIALLY READY`)
```python
from backend.ml_services import get_official_thresholds_summary

thresholds = get_official_thresholds_summary("Bhadradri Kothagudem")
```
Returns the `7` official IMD 24h rainfall categories (`Heavy 64.5–115.5`, `Very Heavy 115.6–204.4`, `Extremely Heavy >= 204.5 mm`) and matching CWC Telangana stations (`Bhadrachalam`, `Dummagudem`). **Strict Guardrail:** Never transfer these `9` CWC river gauge thresholds onto unmapped `rwl_006`/`rwl_007` tributary stations (`0` overlap).

### F. Unified Telangana Location, 33-District & NDEM GIS Summary (`READY`)
```python
from backend.ml_services import get_telangana_location_ml_summary

summary = get_telangana_location_ml_summary({
    "latitude": 17.876,
    "longitude": 80.876,
    "radius_km": 5.0,
})
```
Returns verified 33-district resolution (`verified_administrative_district`), nearest Rainfall/Water-Level/Discharge stations, **`VERIFIED_33_TELANGANA_DISTRICTS_WGS84`** `1998–2022` NDEM historical flood footprint hits (`point_inside_ndem_polygon`, `nearby_polygon_count`, `nearby_total_area_km2`), district IMD climatology/readiness, official district CWC thresholds, and explicit `UNAVAILABLE` payload for genuine Flood Risk.

### G. Explicitly Unavailable / Historical-Only Components
- `get_flood_risk_status()` -> Always returns `{"status": "UNAVAILABLE", "approved_for_application": false, "resolved_prerequisites": [...], "missing_requirements": [...]}`. Do **not** fabricate flood alerts from IMD heavy rainfall or uncalibrated water levels alone.
- `predict_next_day_discharge_historical(...)` -> Returns `readiness_status="NOT READY"`, `approved_for_application=false` (`2003–2008 BAYYARAM` historical research benchmark only). Rejects `VARDHAMANKOT` and sparse stations (`MANDALAPADU`, `MANGAPET`, `PRODDATUR`, `BUTARAM`).

---

## 3. FastAPI Endpoint Error Handling Pattern

- Catch `pydantic.ValidationError` and `ValueError` in FastAPI route handlers and map them to **HTTP `422 Unprocessable Entity`** with descriptive validation details (`{"detail": str(exc)}`).
- Never return HTTP 200 with placeholder predictions when a component is `NOT READY` or inputs violate regime constraints.
- Read [`ml/models/ml_registry.json`](file:///c:/Users/ASUS/RescueNet-AI/ml/models/ml_registry.json) via `load_ml_registry()` at FastAPI `/api/ml/registry` so the frontend displays honest model accuracy, baselines, and disclaimers directly.

---

## 4. Running Automated Verification

Run the automated ML & backend service test suite from repository root:
```bash
pytest -v tests/test_ml_services_and_pipelines.py
```
Last verified run: **`8 passed in 11.66s`**.
