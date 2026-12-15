# RescueNet-AI — River Water-Level Datasets Analysis Report (`_006` & `_007`)

> **Scope & Modeling Status:** This report documents Phase 1–6 inspection, data quality auditing, exploratory data analysis, cross-dataset comparison, preprocessing, and feature engineering planning for the Telangana river water-level datasets (`_006` and `_007`). **No models have been trained in this phase**, and no flood-risk labels or danger-level thresholds exist in these files. For full conflict, Poduttur shift, flatline, timestamp validation, and final processed dataset details, see [water_level_preprocessing_report.md](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level_preprocessing_report.md).

---

## 1. Dataset Overview

Both raw CSV files in `data/raw/water_levels/` were inspected read-only and left completely unmodified:

| Property | Dataset `_006` | Dataset `_007` |
|---|---|---|
| **File** | [rwl_tel_hr_telangana_sw_006_2021_2025.csv](file:///c:/Users/ASUS/RescueNet-AI/data/raw/water_levels/rwl_tel_hr_telangana_sw_006_2021_2025.csv) | [rwl_tel_hr_telangana_sw_007_2021_2025.csv](file:///c:/Users/ASUS/RescueNet-AI/data/raw/water_levels/rwl_tel_hr_telangana_sw_007_2021_2025.csv) |
| **File Size** | 148,418,744 bytes (~148.4 MB) | 6,863,694 bytes (~6.86 MB) |
| **Shape** | `897,783` rows × `23` columns | `42,184` rows × `23` columns |
| **Stations / Districts** | `26` stations across `11` districts | `1` station (`Poduttur`) in `1` district (`RANGA REDDY`) |
| **River / Basin** | `Godavari` / `Godavari` (`Tributary = "Wardha"`) | `Krishna` / `Krishna` (`Tributary = "Musi"`, `Local River = "Musi"`) |
| **Actual Date Range** | `2021-01-02 23:00:00` → `2025-12-31 23:00:00` | `2021-01-19 10:00:00` → `2025-12-15 21:00:00` |
| **Years Present** | `2021, 2022, 2023, 2024, 2025` (matches filename) | `2021, 2022, 2023, 2024, 2025` (matches filename) |
| **Unique Timestamps** | `42,984` | `30,288` |
| **Modal Sampling Interval** | `1.0 hour` (`95.56%` of consecutive intervals) | `1.0 hour` (`94.58%` of consecutive intervals) |

### What the Water-Level Measurements Represent (Verified vs. Assumed)
- **Verified from column headers and observed data:** The target numeric column is labeled `River Water Level Telemetry Hourly (meter)`, `RL_of_zeroGauge` equals `0` for every row in both files, and `MeanSeaLevel` stores a constant positive reference elevation per station (`72.0` to `656.0` in `_006`; `294.0` in `_007`).
- **Observed bimodal/datum behavior:** For most `_006` stations, observed medians sit near or slightly below `MeanSeaLevel` (e.g., `Palemvagu` `MeanSeaLevel = 72.0`, median `71.91`; `Nallavagu` `416.0` vs `412.25`; `Wyra` `78.02` vs `68.10`), while `2.7%–34.2%` of readings fall below `5.0 m` (`0.001–4.99 m`, resembling relative gauge depth above bed/zero-gauge rather than elevation above sea level). In `_007`, `Poduttur` (`MeanSeaLevel = 294.0`) switches sharply from `0.20–5.80 m` (`2021-06` to `2022-10`) to `~537.3–543.7 m` (`2022-11` to `2025-10`), and returns to `0.962 m` in `2025-12`.
- **What is NOT assumed:** Without official `Telangana SW` station datum documentation, we do not invent whether `< 5 m` values are relative river depths and `~70–540 m` values are Reduced Levels (elevation above MSL), nor why `Nagulapeta` (`MeanSeaLevel = 583.0`, median `301.14`) and `Yousufnagar` (`656.0` vs `274.14`) sit hundreds of meters below their listed `MeanSeaLevel`.

---

## 2. Data Dictionary (Shared 23-Column Schema)

| Raw Column | Standardized Name | Dtype | Observed Values / Notes |
|---|---|---|---|
| `SlNo` | `sl_no` | `int64` | Sequential row ID (`1..897,783` in `_006`; `1..42,184` in `_007`) |
| `Station` | `station` | `str` | `26` in `_006` (`'Murreduvagu '` has trailing space); `1` in `_007` (`Poduttur`) |
| `Agency`, `State`, `State LGD Code` | `agency`, `state`, `state_lgd_code` | `str`/`int64` | Constant: `'Telangana SW'`, `'Telangana'`, `36` |
| `District`, `District LGD Code` | `district`, `district_lgd_code` | `str`/`int64` | `11` districts in `_006`; `1` (`RANGA REDDY`, `518`) in `_007` |
| `Tehsil` | `tehsil` | `str` | `17` values in `_006` (`'Bichkunda '`, `'Pitlam '` have trailing space); `1` in `_007` |
| `Block`, `Village`, `Subtributary`, `SubSubtributary` | `block`, `village`, `subtributary`, `sub_subtributary` | `str` | **100% `'-'`** in both `_006` and `_007` |
| `River`, `Basin`, `Tributary` | `river`, `basin`, `tributary` | `str` | `_006`: constant `'Godavari'`, `'Godavari'`, `'Wardha'`; `_007`: `'Krishna'`, `'Krishna'`, `'Musi'` |
| `Local River` | `local_river` | `str` | **100% `'-'`** in `_006`; constant `'Musi'` in `_007` |
| `Latitude`, `Longitude` | `latitude`, `longitude` | `float64` | Unique 1-to-1 coordinate pair per station |
| `Is_DischargeDataAvailable` | `is_discharge_data_available` | `str` | Constant `'No'` across 100% of rows in both files |
| `RL_of_zeroGauge` | `rl_of_zero_gauge` | `int64` | Constant `0` across 100% of rows in both files |
| `MeanSeaLevel` | `mean_sea_level` | `float64` | Station elevation metadata (`72.0–656.0` in `_006`; `294.0` in `_007`) |
| `Data Acquisition Time` | `timestamp_raw` | `str` | Timestamp `%d-%m-%Y %H:%M` (`0` unparsed rows) |
| `River Water Level Telemetry Hourly (meter)` | `water_level_m` | `float64` | Telemetry stage reading (`573` NaN in `_006`; `45` NaN in `_007`) |

---

## 3. Data Quality Findings

All quality audits are recorded in [02_quality_006.json](file:///c:/Users/ASUS/RescueNet-AI/reports/metrics/water_level/02_quality_006.json) and [02_quality_007.json](file:///c:/Users/ASUS/RescueNet-AI/reports/metrics/water_level/02_quality_007.json) with full-row flagged interim outputs preserved in `data/interim/water_level/`.

| Quality Metric | Dataset `_006` (897,783 rows) | Dataset `_007` (42,184 rows) |
|---|---:|---:|
| **Exact duplicates (excl. `SlNo`)** | `153,208` extra rows (`17.07%`) | `11,367` extra rows (`26.95%`) |
| **Conflicting `(Station, timestamp)` pairs** | **`64,703` pairs (`129,410` rows, `14.41%`)** | `529` pairs (`1,058` rows, `2.51%`) |
| **Missing `NaN` water levels** | `573` (`0.06%`) | `45` (`0.11%`) |
| **Negative / Zero readings** | `0` negative / `0` zero | `0` negative / `0` zero |
| **Low-regime readings (`< 1 m` / `< 5 m`)** | `83,123` (`9.26%`) / `166,278` (`18.52%`) | `7,189` (`17.04%`) / `8,720` (`20.67%`) |
| **950–1,050 m band (raw)** | `201` (drops to `25` after conflict removal) | `4` (drops to `0` after conflict removal) |
| **Extreme corrupted spikes (`> 10,000 m`)** | **`2` rows (`7,428,462,000.0 m`)** | `0` rows |
| **1-hour jumps `> 10 m` / `> 50 m` (raw)** | `13,152` / `6,367` | `394` / `386` |
| **Flatlines `>= 24h` / `>= 168h` (non-conflict)** | **`202,279` / `178,060` rows** | `2,903` / `2,261` rows |
| **Off-hour timestamps (`minute != 0`)** | `4,910` (`0.55%`) | `366` (`0.87%`) |
| **Unique interval gaps `> 1h` / `> 24h`** | `25,152` / `1,275` (max `8,808h`) | `1,143` / `49` (max `1,575h`) |
| **Naming / whitespace issues** | `'Murreduvagu '`, `'Bichkunda '`, `'Pitlam '`, `'Mathadivagu Projecct'` | None |

### Key Diagnostic Findings
1. **Digit-Corruption & Offset Patterns in Conflicts:** Conflicting `(station, timestamp)` pairs frequently share identical fractional decimals while differing by exact integers—e.g., `Mandalapadu` `[952.329, 0.329]` (`diff = 952.0`), `Mallaruvagu Gourarapuvagu` `[72.335, 1000.335]` (`diff = 928.0`), `Modikuntavagu` `[1006.242, 86.242]` (`diff = 920.0`), and `Poduttur` `[0.702, 1012.702]` (`diff = 1012.0`). Furthermore, removing conflicting pairs eliminates `87.6%` of `950–1,050 m` readings in `_006` and `100%` in `_007`.
2. **Identical 10-Digit Corruption:** Two different stations (`Nagulapeta` on `2025-09-14 09:00` and `Palwai Purushotham Rao Project` on `2023-08-06 10:00`) both recorded the exact corrupted value `7,428,462,000.0`.
3. **Extensive Sensor Flatlines:** In `_006` provisional cleaned data, `32.91%` of rows (`202,412` of `615,006`) belong to flatlines lasting `>= 24` consecutive hours—reaching `75.7%` flatlined at `Mandamarri` and `72.4%` at `Mallaruvagu Gourarapuvagu`, whereas `Wyra` (`99.77%` non-flatline), `Tallapaya Pogallapalli` (`97.11%`), and `Boggulavagu Project` (`97.08%`) are highly dynamic.

---

## 4. Exploratory Data Analysis & Visualizations

Using the non-duplicate, non-conflict, `<= 10,000 m` working view (`_006`: `615,006` rows; `_007`: `29,728` rows):

- **Distributions (`01_wl_distribution_006_007.png`):** `_006` spans `0.001 m` to `1,022.52 m` across stations at elevations `72–656 m`, with a secondary cluster `< 5 m` (`23.4%` of clean rows). `_007` (`Poduttur`) is sharply bimodal (`< 5 m` vs `~539 m`).
- **Station Elevation vs. `MeanSeaLevel` (`02_station_comparison_006.png`):** `22` of `26` stations have observed medians within `~0–54 m` of `MeanSeaLevel`; `4` stations (`Asifabad`, `Palwai Purushotham Rao Project`, `Nagulapeta`, `Yousufnagar`) have medians `95–382 m` below `MeanSeaLevel`.
- **Temporal & Seasonal Patterns (`03_wl_trends_over_time.png`, `04_monthly_and_seasonal_patterns.png`):** In `_006`, the 75th-percentile rise above each station's baseline median peaks during **SW Monsoon (Jun–Sep)** at `+1.029 m` (vs `+0.480 m` in Winter and `+0.487 m` in Pre-Monsoon), confirming genuine physical monsoon response when station baselines are controlled. In `_007`, `Poduttur` shows its discrete datum shift in `Nov 2022` (`0.95 m` → `539.32 m`), peaking at `542.99 m` (`Aug 2024`) and `543.66 m` (`Oct 2025`).

![Water-Level Distribution](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/01_wl_distribution_006_007.png)

![Station Comparison vs MSL](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/02_station_comparison_006.png)

![Water-Level Trends Over Time](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/03_wl_trends_over_time.png)

![Seasonal Patterns](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/04_monthly_and_seasonal_patterns.png)

![Missing and Quality Issues](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/05_missing_and_quality_analysis.png)

![Outlier Analysis](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/06_outlier_analysis.png)

![Station Measurement Frequency](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/07_station_measurement_frequency.png)

---

## 5. Comparison of `_006`, `_007`, and Rainfall Dataset

From [04_dataset_comparison.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/04_dataset_comparison.py) and [04_dataset_comparison.json](file:///c:/Users/ASUS/RescueNet-AI/reports/metrics/water_level/04_dataset_comparison.json):

- **Schema & Units:** `_006` and `_007` have **identical 23 column names, order, dtypes, and `(meter)` unit label**.
- **Station Overlap:** **0 overlapping stations** between `_006` (`26`) and `_007` (`1`), and **0 exact or normalized overlapping station names** with the `38`-station rainfall dataset.
- **Timestamp Overlap:** `_006` and `_007` share **`29,912` unique timestamps** (`2021–2025`); `_006` shares `13,932` timestamps and `_007` shares `11,385` timestamps with the rainfall dataset (`2023-05-30` onward).
- **Spatial Proximity to Rainfall Stations:** Without equating distinct stations, `4` water-level stations lie within `5 km` of a rainfall station (`Palwai Purushotham Rao Project` ↔ `PP Rao project_1` at `0.86 km`; `Wyra` ↔ `Wyra Project_1` at `3.80 km`; `Lingapalle` ↔ `Gollavagu_1` at `4.14 km`; `Boggulavagu Project` ↔ `Boggulawagu` at `4.30 km`), and `12` lie within `15 km` ([04_wl_to_rainfall_spatial_proximity.csv](file:///c:/Users/ASUS/RescueNet-AI/reports/metrics/water_level/04_wl_to_rainfall_spatial_proximity.csv)).
- **Combination Verdict:** `_006` (Godavari) and `_007` (Krishna) are structurally compatible and can be concatenated **only after** cleaning exact duplicates, excluding conflicting timestamps and `7.428e9` corruptions, resolving per-station datum shifts (`< 5 m` vs MSL-stage), and adding explicit `source_dataset` (`"006"`/`"007"`) and `basin` identifiers. **Raw concatenation is unsafe.**

---

## 6. Preprocessing & Final Validation Summary

Executed via [11_preprocessing.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/11_preprocessing.py) and validated via [12_preprocessing_validation.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/12_preprocessing_validation.py) (full details in [water_level_preprocessing_report.md](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level_preprocessing_report.md)):

1. **Preserve Raw Files & Build Traceable Stages:**
   - Quality-checked: [rwl_006_quality_checked.csv](file:///c:/Users/ASUS/RescueNet-AI/data/interim/water_level/rwl_006_quality_checked.csv) (`897,783` rows), [rwl_007_quality_checked.csv](file:///c:/Users/ASUS/RescueNet-AI/data/interim/water_level/rwl_007_quality_checked.csv) (`42,184` rows).
   - Separate final processed datasets: [rwl_006_processed.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_006_processed.csv) (`615,006` rows = `68.50%`, `408,510` `is_clean_regime_candidate`), [rwl_007_processed.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_007_processed.csv) (`29,728` rows = `70.47%`, `26,714` `is_clean_regime_candidate`), with excluded conflicts, missing NaNs, and `> 10,000 m` corruptions archived in `data/interim/water_level/audit/`.
2. **Completed Cleaning & Confirmed Findings:** Whitespace stripping (`'Murreduvagu '`, `'Bichkunda '`, `'Pitlam '`), dropping 100%-`'-'` columns, removing exact duplicates, excluding `NaN` water levels (never zero-imputing), excluding conflicting `(station, timestamp)` pairs (which have `0` metadata differences and `99.99%` adjacent `SlNo`), and excluding `2` rows at `7,428,462,000.0 m`. Poduttur's sustained shift is pinpointed to `2022-11-12 17:00` alongside a 3-to-2 decimal precision shift, and `_006`'s longest sensor flatline runs `5,111.0 hours` (`4,935` obs at `Mandamarri`).
3. **Required Modeling Rules:** Reconcile `< 5 m` vs MSL-stage datum regimes per station (segment Poduttur pre/post `2022-11-12 17:00`), mask `flag_flatline_ge_24h` before creating targets, and use strict chronological splits with training-only baselines/scalers.

---

## 7. Feature Engineering Plan (Data-Supported, No Training Yet)

Verified via [06_feature_engineering_plan.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/06_feature_engineering_plan.py) ([06_feature_engineering_plan.json](file:///c:/Users/ASUS/RescueNet-AI/reports/metrics/water_level/06_feature_engineering_plan.json)):

- **Empirical Temporal Continuity:** In `_006` provisional cleaned data, `94.02%` of rows have an exact `t-1h` lag and `t+1h` target (`92.02%` for `3h`, `90.52%` for `6h`, `88.90%` for `24h`). In `_007`, `95.13%` have exact `t-1h` / `t+1h` (`93.71%` `3h`, `92.59%` `6h`, `90.42%` `24h`).
- **Recommended Feature Families:**
  1. **Exact-Timestamp Lags:** `wl_current`, `wl_lag_1h`, `wl_lag_2h`, `wl_lag_3h`, `wl_lag_6h`, `wl_lag_12h`, `wl_lag_24h` + `has_lag_*` indicators.
  2. **Stage Change & Rate of Rise (same-datum only):** `wl_diff_1h`, `wl_diff_3h`, `rate_of_rise_3h = wl_diff_3h / 3.0`, `wl_acceleration_1h`.
  3. **Rolling Statistics (`<= t`):** `wl_rolling_mean_6h`, `wl_rolling_max_6h`, `wl_rolling_min_6h`, `wl_rolling_std_6h`, `wl_rolling_mean_24h`, `wl_rolling_max_24h`, `wl_rolling_obs_count_24h`.
  4. **Station-Normalized & Temporal Context:** `wl_deviation_from_train_station_median` (Train-fit only), cyclical `hour_sin/cos`, `month_sin/cos`, `is_sw_monsoon_jun_sep`, `station`, `district`, `latitude`, `longitude`, `mean_sea_level`.
- **Columns Excluded as Non-Informative:** `RL_of_zeroGauge` (constant `0`), `Is_DischargeDataAvailable` (constant `'No'`), `Block`/`Village`/`Subtributary`/`SubSubtributary` (`100% '-'`), and constant `River`/`Basin`/`Tributary` within `_006`.

---

## 8. Limitations, Unresolved Questions & Relevance to RescueNet-AI

- **Limitations & Unresolved Questions:**
  1. **Absence of Danger / Warning Thresholds & Flood Labels:** Neither `_006` nor `_007` contains flood danger levels, full reservoir levels, or historical flood-event labels.
  2. **Unresolved Datum Shifts & Sensor Freezes:** Without `Telangana SW` metadata, `< 5 m` drops and `>= 24h` flatlines (`32.9%` of clean `_006` rows) cannot be automatically corrected without risk of distorting real hydrological regimes.
  3. **Static Metadata Anomaly in `_006`:** Every row in `_006` lists `Tributary = "Wardha"` regardless of district (`Khammam`, `Bhadradri`, `Siddipet`, etc.).
- **Relevance to RescueNet-AI Flood-Risk Prediction:**
  - River water level is the **primary physical hydrological state variable** bridging rainfall to inundation. Unlike the rainfall telemetry dataset (which lacked `0.0 mm` readings and suffered a major `2023–2025` regime inversion), the water-level datasets cover the full `2021–2025` span at `~95%` exact `1h` sampling and show clear SW Monsoon rise (`+1.03 m` 75th-pct above station baseline).
  - Once datum regimes and flatlines are resolved per station (prioritizing high-continuity stations like `Wyra`, `Tallapaya Pogallapalli`, `Boggulavagu Project`, `Mathadivagu Projecct`, and `Poduttur`) and integrated with `river_discharge_manual_daily_telangana_sw_ts_2001_2025.csv`, nearby rainfall stations, and official flood danger thresholds, these series will form the core temporal backbone of `RescueNet-AI`.
