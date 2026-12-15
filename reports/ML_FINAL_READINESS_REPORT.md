# RescueNet-AI — Complete ML Readiness Report

> **Project:** RescueNet-AI (Telangana Flood Monitoring & Risk Information Platform)
> **Central ML Registry:** [`ml_registry.json`](file:///c:/Users/ASUS/RescueNet-AI/ml/models/ml_registry.json)
> **Cross-Dataset Assessment:** [`cross_dataset_integration_assessment.json`](file:///c:/Users/ASUS/RescueNet-AI/reports/integration/cross_dataset_integration_assessment.json)
> **Official Threshold Registry:** [`thresholds_registry.json`](file:///c:/Users/ASUS/RescueNet-AI/ml/models/thresholds_registry.json)
> **Automated Test Suite:** [`test_ml_services_and_pipelines.py`](file:///c:/Users/ASUS/RescueNet-AI/tests/test_ml_services_and_pipelines.py) (**`8 passed in 11.66s`**)

---

## Executive Readiness Summary

| Component / Dataset | Status | Approved for App? | Key Reason |
|---|---|---|---|
| **Dataset 1: Rainfall Telemetry** | **PARTIALLY READY** | Yes (Experimental + Baseline) | Clean leakage-free pipeline, but unresolved `0.0 mm` omission & `~300+ mm` anomaly (`r = -0.145` vs IMD RF25) causes Persistence MAE (`9.53 mm`) to beat ML MAE (`15.09 mm`) on Test. |
| **Dataset 2: Water Level (`_006` & `_007`)** | **PARTIALLY READY** | Yes (Delta modes + Baseline) | Clean delta models (`006_delta`, `007_delta`) improve Test RMSE (`0.8497 m` vs `0.9430 m`; `0.8551 m` vs `0.9727 m`), while Persistence wins MAE (`0.1572 m` & `0.2408 m`). `007_abs` is rejected (`Test R² = 0.0868`). Zero station overlap with CWC thresholds. |
| **Dataset 3: River Discharge** | **NOT READY** | **No** (Historical Benchmark Only) | Ends March 2008 (`0` overlap with 2021–2025), 97.64% zeros, only `BAYYARAM` viable (`24` positive targets), and ML loses Test MAE (`16.91` vs `13.95 m³/s`). Correlates `+0.387` with IMD RF25 in `2005–2006` (`432` days). |
| **Dataset 4: Historical Flood Inundation + 33-District Boundaries** | **PARTIALLY READY** | Yes (GIS Lookup Layer Only) | Authoritative 33-district WGS84 boundaries verified (`0` ring errors, `70/71` stations inside); `122,388` national polygons exactly clipped to **`1,949` verified Telangana polygons** (`1,025.61 km²` across `17/33` districts). Still lacks dates, depths, and non-flood controls. |
| **Dataset 5: IMD Gridded Rainfall (`0.25°`)** | **PARTIALLY READY** | Yes (Experimental Forecasting + Climatology) | `10` annual NetCDF files (`2005–2006`, `2018–2025`) clipped to `153` cells & `33/33` districts (`558,756` grid-daily rows). **`ExtraTrees_Tuned`** beats Persistence & Climatology on untouched Test (`RMSE 10.244 vs 13.245 & 10.851 mm`, `MAE 4.321 vs 4.907 & 4.618 mm`, `R² = 0.2131`). |
| **Official CWC & IMD Threshold Registry** | **PARTIALLY READY** | Yes (Reference Lookup Only) | `7` IMD 24h rainfall categories + `9` CWC Telangana river gauges extracted verbatim from official SOP PDFs. Strictly NOT cross-applied to uncalibrated `_006`/`_007` tributary gauges. |
| **Genuine Flood-Risk Prediction** | **NOT READY** | **No** (Withheld Intentionally) | Zero verified dated historical flood occurrence & non-flood labels exist, and `0 / 27` telemetry water-level stations overlap the `9` CWC Warning/Danger sites. |
| **Backend ML Integration Layer** | **READY** | Yes | Modular [`backend/ml_services/`](file:///c:/Users/ASUS/RescueNet-AI/backend/ml_services/) package, Pydantic v2 schemas, unified registry, threshold lookup, error handling, and **`8/8`** passing pytest tests are ready for FastAPI import. |

---

## Source Classification Matrix (Downloaded vs Blocked vs Suitability)

| Data Source | Acquisition Status | Suitable For Mapping? | Suitable For Forecasting? | Suitable For Flood-Risk ML? |
|---|---|---|---|---|
| **Dataset 1: Telemetry Hourly Rainfall (`2023–2025`)** | Already in repo (`72,223` rows, `38` stations) | Station point map | Experimental (`PARTIALLY READY`, Persistence wins MAE) | **No** (`0.0 mm` absent; `~300 mm` anomaly) |
| **Dataset 2: Water Level `_006` (`26` sites) & `_007` (`Poduttur`)** | Already in repo (`615,006` + `29,728` clean rows) | Station point map | Experimental (`PARTIALLY READY`, Delta RMSE wins; Persistence wins MAE) | **No** (unverified datums; `0` CWC threshold match) |
| **Dataset 3: River Discharge (`2003–2008`)** | Already in repo (`2,120` rows, `6` sites) | Station point map | **No** (`NOT READY`, ends Mar 2008) | **No** (no overlap with `2021–2025` telemetry) |
| **Dataset 4: NDEM Flood Inundation (`1998–2022`)** | Already in repo (`122,388` polygons) + Clipped (`1,949`) | **Yes** (`VERIFIED_33_TELANGANA_DISTRICTS_WGS84`) | **No** (static binary `gridcode=1`) | **No** (zero event dates / depths / negative controls) |
| **Telangana 33-District Boundaries (`telangana_districts.geojson`)** | **Downloaded & Verified** (GitHub `gpavanb1` LGD-coded GeoJSON, 5.99 MB) | **Yes** (`33/33` LGD districts, `0` ring errors) | N/A | Required spatial backbone |
| **TGRAC ArcGIS MapServer & `tracgis.telangana.gov.in`** | **Inspected — Unavailable** (`Application Error` / DNS failure) | No | N/A | No |
| **DataMeet & `gggodhwani` GitHub District Repos** | **Inspected — Rejected as Outdated** (`10` pre-2016 districts only) | No | N/A | No |
| **AIKosh Government Portal** | **Inspected Note — Registration Required** (no form/account created) | Unknown | Unknown | Blocked pending user approval |
| **Dataset 5: IMD `0.25°` Daily Gridded Rainfall (`RF25`)** | **Downloaded & Processed** (`10` NetCDF years: `2005–2006, 2018–2025`, `imdpune.gov.in`) | **Yes** (`153` grid cells, `33/33` districts) | **Yes** (`PARTIALLY READY`: `ExtraTrees_Tuned` beats Persistence & Climatology; `2025` marked provisional-verify) | **Supporting driver only** (not flood labels alone) |
| **IMD Forecasting SOP (`forecasting_sop.pdf`) & CWC SOP (`sopapril2025.pdf`)** | **Downloaded & Verified** (`22.5 MB` + `4.5 MB` PDFs) | District/CWC site context | Threshold classification (`Heavy >= 64.5 mm`, `9` CWC sites) | Partial — `0` match with `rwl_006`/`_007` telemetry sites |
| **Dartmouth Flood Observatory (`FloodArchive.txt`)** | **Probed — HTTP 404 Not Found** (`2026-12-14`) | Unavailable at probed URL | N/A | Unavailable |
| **Telangana SDMA / NDMA SitReps / SACHET / India-WRIS Bulletins** | **Reviewed — Unstructured / Portal-gated PDFs** (requires manual curation or portal access) | Reference only | N/A | Needed for dated flood labels |

---

## Detailed Pipeline Audit & Results

### 1. What Each Dataset Contains (Including Newly Acquired Datasets)
1. **Rainfall Telemetry ([`rainfall_tel_hr_telangana_sw_ts_2021_2025.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/raw/rainfall/rainfall_tel_hr_telangana_sw_ts_2021_2025.csv)):** `72,223` raw hourly records across `38` stations and `22` districts (`2023-05-30` to `2025-12-31`, lacking `0.0 mm` records).
2. **River Water-Level Telemetry:** `_006` (`26` Godavari basin stations, `615,006` processed rows, `2021–2025`) and `_007` (`Poduttur`, Krishna basin, `29,728` processed rows with unresolved Nov 2022 shift `0.618 m -> 539.03 m`).
3. **River Discharge ([`river_discharge_manual_daily_telangana_sw_ts_2001_2025.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/raw/river_discharge/river_discharge_manual_daily_telangana_sw_ts_2001_2025.csv)):** `2,120` manual daily/monthly discharge readings (`m³/sec`) across `6` stations spanning **`2003-01-01` to `2008-03-31`** (`97.64%` equal `0.0 m³/s`).
4. **Historical Flood Inundation + Telangana 33-District Boundaries:**
   - Boundaries ([`telangana_districts.geojson`](file:///c:/Users/ASUS/RescueNet-AI/data/raw/boundaries/telangana_districts.geojson)): `33` LGD-coded Telangana districts (`Warangal Rural -> Warangal`, `Warangal Urban -> Hanumakonda`), `0` ring closure errors, calculated WGS84 area `114,939.13 km²` (`+2.55%` vs `112,077.0 km²` State Portal reference), enclosing `70 / 71` telemetry stations (`Nagarjuna Sagar_1` sits on the Krishna/AP border).
   - NDEM Inundation (`1998–2022`): Out of `122,388` national polygons and `6,519` bbox candidates, exact 33-district intersection yielded **`1,949` verified Telangana polygons** (`4,570` non-Telangana excluded), **`1,025.61 km²`** total footprint across `17/33` districts (`13` multi-district crossing polygons tracked cleanly via both centroid-primary assignment and split-area intersection).
5. **IMD `0.25°` Gridded Daily Rainfall ([`imd_telangana_district_daily.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/imd_rainfall/imd_telangana_district_daily.csv)):** `10` annual NetCDF-3 files (`2005, 2006, 2018–2025`, `~25.4–25.5 MB` each), measuring `24h` accumulated rainfall ending `0300 UTC (08:30 IST)` in `mm/day`. Across Telangana's `153` interior grid cells (`558,756` rows), `0` sentinel missing values (`-999.0`) occurred, **`71.05%`** of cell-days recorded `0.0 mm`, and peak cell-day reached `456.86 mm`.
6. **Official Thresholds (`thresholds_registry.json`):** `7` IMD 24h rainfall tiers (`Heavy 64.5–115.5`, `Very Heavy 115.6–204.4`, `Extremely Heavy >= 204.5 mm`) and `9` CWC Telangana stations (`Kaleswaram`, `Eturunagaram`, `Dummagudem`, `Bhadrachalam`, `Sirpur Town`, `Perur`, `Mancherial`, `K. Agraharam`, `Dameracherla`).

### 2. Cross-Dataset Integration Findings (Updated Assessment)
- **IMD RF25 vs Raw Telemetry Rainfall (`5,922` matched district-days, `2023–2025`):** `Pearson r = -0.145` (`IMD mean = 6.14 mm/day` vs raw telemetry daily sum `mean = 1,458.95 mm/day`), rigorously confirming the telemetry dataset's missing `0.0 mm` values and `~300 mm/hr` anomalies.
- **IMD RF25 vs BAYYARAM Discharge (`432` matched days, `2005–2006`):** Positive physical signal (`Pearson r = +0.3869` same-day, `+0.3877` 1-day lag) in `Mahabubabad`.
- **CWC Thresholds vs Water-Level Telemetry:** **`0 / 27`** stations in `rwl_006` / `rwl_007` match the `9` CWC SOP stations.
- **Can all datasets be merged into a flood classifier?** **`False`** — genuine flood-risk ML still lacks dated historical flood occurrence labels (`flood_occurrence_label = 1 / 0`) and calibrated thresholds on telemetry gauges.

### 3. Complete Baseline & ML Model Results Across All Domains

| Domain | Validation-Selected Best ML | Test Persistence MAE -> ML MAE | Test Persistence RMSE -> ML RMSE | Did ML Beat Persistence on Test? |
|---|---|---|---|---|
| **Dataset 1: Rainfall (`5,665` Test)** | `HistGradientBoosting_Tuned` | **9.53 mm** -> 15.09 mm | 85.69 mm -> **85.22 mm** | **No on MAE** (`37/38` stations); marginal on RMSE |
| **Dataset 2A: Water Level `_006` (`24,549` Clean Test)** | `ExtraTrees` (`006_delta`) | **0.1572 m** -> 0.2009 m | 0.9430 m -> **0.8497 m** | **No on MAE** (`16/16` stations); **Yes on RMSE** (jump damping) |
| **Dataset 2B: Water Level `_007` (`1,582` Clean Test)** | `HistGradientBoosting_Tuned` (`007_delta`) | **0.2408 m** -> 0.2949 m | 0.9727 m -> **0.8551 m** | **No on MAE**; **Yes on RMSE** (`R² 0.549 vs 0.416`) |
| **Dataset 3: River Discharge (`60` Test)** | `GradientBoosting_Tuned` (`ABS`) | **13.95 m³/s** -> 16.91 m³/s | **40.72 m³/s** -> 50.16 m³/s | **No** (`ABS` capped below `54 m³/s` Train max on `275 m³/s` peaks) |
| **Dataset 5: IMD Gridded Rainfall (`17,754` Test)** | **`ExtraTrees_Tuned`** | 4.907 mm -> **4.321 mm** *(Clim: 4.618; Zero: 4.170)* | 13.245 mm -> **10.244 mm** *(Clim: 10.851)* | **Yes on BOTH MAE & RMSE vs Persistence & Climatology** (`R² = 0.2131`; `Zero_Baseline` MAE `4.170 mm` trivially lower due to `71%` dry days) |

### 4. Remaining Blockers Preventing Genuine Flood-Risk Prediction
1. **Verified Dated Historical Flood Events (`flood_occurrence_label = 1 / 0`):** NDEM provides static `1998–2022` polygons with no dates; DFO `FloodArchive.txt` returned `HTTP 404`; SDMA/NDMA Situation Reports & India-WRIS CWC bulletins require manual extraction or portal access. *(Remember: IMD `>= 64.5 mm` heavy rainfall days must NOT be relabeled as flood events.)*
2. **Zero Overlap Between CWC Thresholds and `_006`/`_007` Gauges:** Cannot convert telemetry water levels (meters) into `Above Normal` / `Severe` / `Extreme` flood alerts until CWC/State Irrigation issues gauge-specific datums and warning marks for those 27 sites.
3. **Sensor Anomalies & Missing Modern Discharge:** Rainfall `0.0 mm` omission / `~300 mm` shift, Poduttur `+538 m` shift, and absence of `2009–2025+` river discharge observations remain external data blockers.
