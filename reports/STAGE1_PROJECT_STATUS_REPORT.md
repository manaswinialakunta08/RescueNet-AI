# RescueNet-AI — Stage 1 & 2 Complete Project Inspection & Status Report

This audit inspects all five intended data sources, existing Python scripts, serialized models, metrics, and blockers across `C:\Users\ASUS\RescueNet-AI`.

---

## 1. Completed & Verified Work

1. **Dataset 1 — Rainfall Telemetry ([`ml/rainfall/`](file:///c:/Users/ASUS/RescueNet-AI/ml/rainfall/), [`ml/models/rainfall/`](file:///c:/Users/ASUS/RescueNet-AI/ml/models/rainfall/)):**
   - Verified scripts `01`–`08`, leakage-free chronological splitting (`train.max < val.min < test.min`), Training-only `TimeSeriesSplit` CV, Validation-only selection (`HistGradientBoosting_Tuned` selected on Val RMSE `28.56 mm`), and `08_prediction.py --demo` reproducibility (`5.146 mm` vs persistence `4.0 mm`).
   - Verified honest benchmark status: Persistence MAE (`9.53 mm`) beats `HistGradientBoosting_Tuned` MAE (`15.09 mm`) on untouched Test due to an unresolved `2023–2025` `~300–340 mm` bimodal telemetry regime shift (`0` zero readings in raw CSV). Metadata explicitly recommends `Persistence_Baseline` alongside ML.
2. **Dataset 2 — River Water-Level Telemetry ([`ml/water_level/`](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/), [`ml/models/water_level/`](file:///c:/Users/ASUS/RescueNet-AI/ml/models/water_level/)):**
   - Verified `01`–`21` scripts and split artifacts for `rwl_006` (Godavari, 26 stations) and `rwl_007` (Poduttur, Krishna Post-Nov-2022 only).
   - Verified `20_prediction_006.py --demo` (`0.0` feature parity diff) and `21_prediction_007.py --demo` (`0.0` feature parity diff).
   - Verified honest results: `006_delta` (`ExtraTrees`) and `007_delta` (`HistGradientBoosting_Tuned`) beat Persistence Test RMSE (`0.8497` vs `0.9430 m` and `0.8551` vs `0.9727 m`), while Persistence beats ML MAE across all experiments (`0.1572` vs `0.2009 m` on `006`, `0.2408` vs `0.2949 m` on `007`). `007_abs` (`ExtraTrees_Tuned`) degrades on Test (`R² = 0.0868` vs Persistence `0.4160`) due to dry-season test drawdown (`536.63 m`) falling below Training minimum (`537.09 m`).
3. **Dataset 3 — River Discharge ([`ml/river_discharge/`](file:///c:/Users/ASUS/RescueNet-AI/ml/river_discharge/), [`ml/models/river_discharge/`](file:///c:/Users/ASUS/RescueNet-AI/ml/models/river_discharge/)):**
   - Verified `01`–`09` scripts and `09_prediction.py --demo` (`0.0` parity diff).
   - Verified actual span is **`2003-01-01` to `2008-03-31`** (NOT `2001–2025`), `97.64%` (`2,070 / 2,120`) zero values, 4 sparse monthly stations (`0` consecutive 1-day pairs), 1 all-zero daily station (`VARDHAMANKOT`), and only `BAYYARAM` usable (`937` pairs, `24` positive targets). Validation-selected `GradientBoosting_Tuned (ABS)` trails Persistence on untouched Test (`MAE 16.91` vs `13.95 m3/s`, `R² 0.2345` vs `0.4955`).

---

## 2. Incomplete Work & Blockers Requiring External Official Data

1. **Dataset 4 — Historical Flood Inundation (`data/raw/flood_inundation/NDEM_All_India_Flood_Innundation_1998_to_2022.shp`):**
   - **What exists:** All-India NDEM WGS84 polygon shapefile (`122,388` polygons, fields `id`, `gridcode`, `xmin`, `ymin`, `xmax`, `ymax` only; `gridcode = 1`; NO event dates, depths, or district attributes).
   - **Incomplete / Blocker:** No authoritative **Telangana district boundary shapefile/GeoJSON** exists in the workspace to perform a legally accurate administrative spatial clip/join, and `geopandas`/`shapely`/`pyogrio` are not installed (pure-Python binary parsing is used instead). No dated flood event logs exist, so Dataset 4 **cannot** train supervised flood classifiers and must serve strictly as a historical GIS footprint layer.
2. **Dataset 5 — IMD Historical Gridded Rainfall:**
   - **Blocker:** **Zero raw IMD gridded rainfall files** (`.nc`, `.grd`, `.ctl`, or CSV extracts) exist anywhere inside `C:\Users\ASUS\RescueNet-AI`, and `xarray`/`netCDF4` are not installed. Dataset 5 modeling is blocked until raw IMD data is supplied.
3. **Genuine Flood-Risk Prediction & Application Readiness Layer:**
   - No dataset contains verified flood-event occurrence labels or official CWC/State danger/warning thresholds.
   - Unified `ml/common/`, `ml/integration/`, `backend/ml_services/`, central registry JSON, and `pytest` backend integration tests have not yet been built (completed in Stages 5–7).

---

## 3. Scientifically Unsuitable / Restricted Uses (Do Not Deploy As-Is)

- **Dataset 3 (`River Discharge`) for live/modern prediction:** Unsuitable (historical `2003–2008` benchmark only; zero `2021–2025` overlap; `97.64%` zeros; Test peak `274.91 m3/s` far above `54.05 m3/s` train cap).
- **Water-Level `007_abs` (`ExtraTrees_Tuned`):** Unsuitable for extrapolation outside `[537.09, 544.79] m`; `007_delta` must be used if `007` is served, and only for Post-Nov-2022 Poduttur.
- **Rainfall ML alone without Persistence Baseline:** Must display Persistence alongside ML (`Test MAE 9.53 vs 15.09 mm`) and regime warning (`~300+ mm` anomaly).
- **Combined Cross-Dataset Flood Classifier:** Unsuitable without dated historical flood labels, verified danger thresholds, and modern discharge data.
