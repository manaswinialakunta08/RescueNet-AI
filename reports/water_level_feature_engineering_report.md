# RescueNet-AI — Water-Level Feature Engineering & Forecasting Dataset Report (`_006` & `_007`)

> **Scope & Status:** This report documents Phase 3 of the water-level pipeline: station-wise modeling feasibility, leak-free lag/rolling feature engineering, exact `t+1h` target construction, dataset validation, and chronological splitting for [rwl_006_processed.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_006_processed.csv) and [rwl_007_processed.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_007_processed.csv). **No ML models have been trained, and no flood thresholds or flood labels have been invented.**

---

## 1. Feature Definitions

Implemented in [14_water_level_feature_engineering.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/14_water_level_feature_engineering.py) using strictly current and past observations (`<= t`) on uninterrupted 1-hour station sequences:

| Feature Group | Columns (`33` numeric features) | Construction & Leakage Guard |
|---|---|---|
| **Current & Exact Lags** | `wl_current`, `wl_lag_1h`, `wl_lag_2h`, `wl_lag_3h`, `wl_lag_6h`, `wl_lag_12h`, `wl_lag_24h` | Exact `shift(k)` inside contiguous `1h` blocks (`contiguous_1h_run >= 25`, i.e., `t-24h..t` uninterrupted). Never crosses stations or timestamp gaps. |
| **Differences & Rate of Rise** | `wl_diff_1h`, `wl_diff_3h`, `wl_diff_6h`, `wl_diff_24h`, `rate_of_rise_3h` (`diff_3h / 3`), `rate_of_rise_6h` (`diff_6h / 6`) | Backward differences `wl(t) - wl(t-k)`. |
| **Backward Rolling Stats** | `wl_rolling_mean_{6h,24h}`, `wl_rolling_std_{6h,24h}`, `wl_rolling_min_{6h,24h}`, `wl_rolling_max_{6h,24h}` | Computed over `{t-(W-1)h..t}` inside contiguous `1h` blocks (`min_periods=W`). Zero future leakage, zero cross-gap pooling. |
| **Calendar & Cyclical** | `hour`, `day`, `month`, `dayofweek`, `hour_sin`, `hour_cos`, `month_sin`, `month_cos`, `is_sw_monsoon_jun_sep` (+ `season`) | Derived strictly from timestamp `t`. |
| **Spatial Metadata** | `latitude`, `longitude`, `mean_sea_level` (+ `station`, `district` identifiers) | Static station properties. |
| **Preserved Quality / Regime Flags** | `flag_flatline_ge_24h`, `flag_flatline_ge_168h`, `flag_lt_5m_regime`, `flag_band_950_to_1050m`, `flag_gt_1000m`, `flag_jump_gt_10m_1h`, `flag_window_24h_has_flatline_ge24h`, `flag_window_24h_has_jump_gt10m`, `flag_window_24h_mixed_lt5m_regime`, `flag_target_flatline_ge_24h`, `flag_target_jump_gt10m`, `is_clean_regime_candidate`, `is_clean_modeling_candidate` (+ `value_regime_band`, `flag_post_nov2022_period` for `_007`) | Preserved alongside features so flatlines and datum shifts are never silently discarded. |

---

## 2. Target Construction & Gap Handling

- **Target:** `Target_Next_Hour_Water_Level` = exact `(station, timestamp + 1h)` observation from `rwl_{tag}_processed.csv`.
- **Strict Gap Policy:**
  - If `(station, timestamp + 1h)` does not exist, **no target is created** (never imputed with `0.0` and never pulled from `t + 2h` or later).
  - Interim full-target tables ([rwl_006_features_all_1h_targets.csv](file:///c:/Users/ASUS/RescueNet-AI/data/interim/water_level/rwl_006_features_all_1h_targets.csv): `578,215` rows; [rwl_007_features_all_1h_targets.csv](file:///c:/Users/ASUS/RescueNet-AI/data/interim/water_level/rwl_007_features_all_1h_targets.csv): `28,279` rows) keep all exact `t+1h` pairs.
  - Final zero-NaN modeling feature datasets ([rwl_006_forecasting_features.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_006_forecasting_features.csv): `357,022` rows; [rwl_007_forecasting_features.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_007_forecasting_features.csv): `16,805` rows) require **`contiguous_1h_run >= 25`** (`25` consecutive hours `t-24h..t` plus `t+1h` = `26` uninterrupted hours), guaranteeing **0 NaNs** in all `33` features and target and **0 cross-gap rolling or lagging**.

### Independent Validation (`15_forecasting_dataset_validation.py`)
All assertions in [15_forecasting_dataset_validation.json](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/15_forecasting_dataset_validation.json) passed:
- **`_006` (`357,022` rows, `26` stations):** `0` NaNs; `target_1h_max_err = 0.00e+00`, `lags_max_err = 0.00e+00`, `roll6_max_err = 1.14e-13`, `roll24_max_err = 1.14e-13`.
- **`_007` (`16,805` rows, `1` station):** `0` NaNs; `target_1h_max_err = 0.00e+00`, `lags_max_err = 0.00e+00`, `roll6_max_err = 2.27e-13`, `roll24_max_err = 2.27e-13`.

---

## 3. Station-Wise Feasibility & Usable Record Counts

From [13_station_feasibility_analysis.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/13_station_feasibility_analysis.py) ([13_station_feasibility_006.csv](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/13_station_feasibility_006.csv), [13_regime_feasibility_007.csv](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/13_regime_feasibility_007.csv)):

| Dataset / Subset | Processed Rows | Exact `t+1h` Pairs | Complete `24h` Gap-Free (`run >= 25`) | Clean Modeling Candidates (`is_clean_modeling_candidate`) |
|---|---:|---:|---:|---:|
| **`_006` (All 26 stations)** | 615,006 | 578,215 | **357,022** | **212,702** (`59.6%` of `357,022`) |
| **`_007` (Poduttur overall)** | 29,728 | 28,279 | **16,805** | **13,804** (`82.1%` of `16,805`) |
| **`_007` Post-Nov 2022 (`>450m`)** | 21,716 | 20,717 | **12,431** | **10,203** |
| **`_007` Pre-Nov 2022 (`<20m`)** | 8,012 | 7,562 | **3,853** | **3,395** |

### Station Feasibility Breakdown (`_006`)
- **High Feasibility (`5` stations, `12,003–15,524` clean 24h rows each):** `Koulasanala` (`15,524`, longest clean streak `827h`), `Wyra` (`13,739`, `696h`), `Mathadivagu Projecct` (`12,908`, `951h`), `Palwai Purushotham Rao Project` (`12,692`, `479h`), `Tallapaya Pogallapalli` (`12,003`, `394h`).
- **Moderate Feasibility (`14` stations, `5,508–11,370` clean 24h rows):** `Saddarmat Barrage` (`11,370`), `Boggulavagu Project` (`11,359`), `Palemvagu` (`11,005`), `Nallavagu` (`9,970`), `Bayyaram` (`9,619`), `Modikuntavagu` (`9,285`), `Asifabad` (`9,187`), `Mandalapadu` (`9,041`), `Nagulapeta` (`8,285`), `Yousufnagar` (`8,155`), `Masaipet` (`7,636`), `Murreduvagu` (`6,271`), `Gaddenna Suddavagu` (`6,162`), `Shanigaram` (`5,508`).
- **Low Feasibility (`7` stations, `902–4,978` clean 24h rows due to `38%–76%` flatlines):** `Kinnerasani` (`4,978`), `Lingapalle` (`4,930`), `ChinnaBellal Kadam Project` (`4,906`), `Sri Komaram Bheem Project` (`4,352`), `Mandamarri` (`3,270`), `Bhutaram` (`1,909`), `Mallaruvagu Gourarapuvagu` (`902`).

![Station Feasibility](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/11_station_feasibility.png)

---

## 4. Regime Limitations (Critical Finding Across Both Datasets)

1. **`_007` (Poduttur) Regime Separation:** The pre-shift (`~0.54 m`, 3 decimals, `89.2% < 5 m`) and post-shift (`~539.0 m`, 2 decimals, `0% < 5 m`) regimes are **not directly comparable without verified datum offsets**. Separate regime-specific modeling is feasible on the **Post-Nov 2022 (`>450 m`)** segment (`12,431` complete rows, `10,203` clean); the Pre-Nov 2022 segment (`3,853` complete rows, `3,395` clean) is small and spans only 14 months (`2021-08`–`2022-10`).
2. **`_006` Hidden Train-to-Val/Test Regime Shift:** Inspecting `flag_lt_5m_regime` across the global `_006` chronological split revealed a major structural shift:
   - **`_006` Train (`2021-04`–`2023-09`):** `40.3%` of all rows (`55.3%` of clean rows) are **`< 5 m`** (`target_clean_median = 3.574 m`).
   - **`_006` Val (`2023-09`–`2025-04`):** **`0.0%`** are `< 5 m` (`target_clean_median = 195.070 m`, `25` clean stations).
   - **`_006` Test (`2025-04`–`2025-12`):** **`0.0%`** are `< 5 m` (`target_clean_median = 188.080 m`, **`16` clean stations** — 10 stations lack clean 24h candidate sequences in late 2025).
   - **Modeling Implication:** Training an absolute-stage model on unadjusted `2021–2023` `< 5 m` rows to predict `2025` `~188 m` stage will induce severe distribution-shift bias. Phase 4 modeling on `_006` should either (a) restrict training to post-shift `>= 5 m` elevation-regime rows (or filter `~flag_lt_5m_regime`), or (b) forecast **1-hour stage change `ΔWL = Target - wl_current`** within consistent-datum regimes.

---

## 5. Chronological Split Details (`16_chronological_split.py`)

All splits are strictly chronological (`train.max < val.min` and `val.max < test.min`), keeping identical timestamps together ([16_chronological_split_summary.json](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/16_chronological_split_summary.json)):

| Dataset & Split | All Rows (%) | Clean Candidate Rows | Date Range | Target Median (All / Clean) |
|---|---:|---:|---|---:|
| **`_006` Train** | 249,916 (70.0%) | 157,486 (26 st) | `2021-04-30 11:00` → `2023-09-18 09:00` | `68.107` / `3.574` m |
| **`_006` Val** | 53,559 (15.0%) | 30,667 (25 st) | `2023-09-18 10:00` → `2025-04-06 15:00` | `187.929` / `195.070` m |
| **`_006` Test** | 53,547 (15.0%) | 24,549 (16 st) | `2025-04-06 16:00` → `2025-12-31 22:00` | `182.548` / `188.080` m |
| **`_007` Post-Nov22 Train** | 8,702 (70.0%) | 6,972 | `2022-11-12 17:00` → `2024-03-17 22:00` | `539.109` / `539.159` m |
| **`_007` Post-Nov22 Val** | 1,865 (15.0%) | 1,649 | `2024-03-17 23:00` → `2024-12-20 14:00` | `538.830` / `538.809` m |
| **`_007` Post-Nov22 Test** | 1,864 (14.99%) | 1,582 | `2024-12-20 15:00` → `2025-10-11 05:00` | `538.549` / `538.520` m |

Saved split CSVs in `data/processed/water_level/`:
- [rwl_006_train.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_006_train.csv), [rwl_006_val.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_006_val.csv), [rwl_006_test.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_006_test.csv)
- [rwl_007_post_nov2022_train.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_007_post_nov2022_train.csv), [rwl_007_post_nov2022_val.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_007_post_nov2022_val.csv), [rwl_007_post_nov2022_test.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_007_post_nov2022_test.csv)

![Chronological Splits](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/12_chronological_splits.png)

---

## 6. Unresolved Questions & Modeling Readiness

- **Unresolved Questions:** (1) Official gauge zero-datum offsets for `< 5 m` vs elevation-scale periods in both `_006` and `_007`; (2) cause of prolonged `>= 24h` flatlines in the 7 Low-feasibility `_006` stations and why 10 stations have no clean 24h sequences in late 2025; (3) warning/danger stage thresholds and historical flood labels.
- **Readiness Verdict:**
  - **`_007` (Post-Nov 2022 `> 450 m` splits):** **Ready** for single-station next-hour water-level forecasting experiments (`10,203` clean rows, stable `~539 m` datum across Train/Val/Test).
  - **`_006` (26 stations):** **Ready with explicit regime & flatline filtering** (`is_clean_modeling_candidate == True` and accounting for the `flag_lt_5m_regime` shift in `Train` vs `Val/Test`, e.g., by training on `~flag_lt_5m_regime` or forecasting `ΔWL` rather than raw stage).
