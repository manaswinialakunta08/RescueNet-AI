# Telangana Flood Risk Management System — Rainfall Dataset Analysis & Next-Hour Forecasting Report

> **Scope Distinction:** This report covers exploratory data analysis, data quality auditing, reproducible preprocessing, feature engineering, and next-hour rainfall forecasting for the `Telangana SW` telemetry rainfall dataset (`RescueNet-AI`). **This model does NOT predict flood risk.** Operational flood-risk prediction requires integrating river water levels, river discharge, catchment hydrology, weather data, and verified historical flood-event labels.

---

## 1. Dataset Overview & Source Metadata

- **Source File:** [rainfall_tel_hr_telangana_sw_ts_2021_2025.csv](file:///c:/Users/ASUS/RescueNet-AI/data/raw/rainfall/rainfall_tel_hr_telangana_sw_ts_2021_2025.csv) (`9,131,690` bytes, `72,223` rows × `20` columns, preserved read-only).
- **Coverage:** `38` stations across `22` districts in `Telangana` (`Agency = "Telangana SW"`, `State LGD Code = 36`).
- **Actual Date Range vs. Filename:** Despite `2021_2025` in the filename, all `72,223` timestamps parse as `%d-%m-%Y %H:%M` spanning **`2023-05-30 06:00:00` to `2025-12-31 22:00:00`** (`16,534` unique timestamps across `2023`, `2024`, `2025` only).
- **Sibling Dataset Check:** No external codebook/sensor metadata is present in the workspace. Sibling water-level files ([rwl_tel_hr_telangana_sw_006_2021_2025.csv](file:///c:/Users/ASUS/RescueNet-AI/data/raw/water_levels/rwl_tel_hr_telangana_sw_006_2021_2025.csv), [rwl_tel_hr_telangana_sw_007_2021_2025.csv](file:///c:/Users/ASUS/RescueNet-AI/data/raw/water_levels/rwl_tel_hr_telangana_sw_007_2021_2025.csv)) share **0 overlapping stations** with the `38` rainfall stations.

---

## 2. Data Dictionary

| Raw Column | Standardized Name | Dtype | Description | Quality / Missing Status |
|---|---|---|---|---|
| `SlNo` | `sl_no` | `int64` | Row sequence number (`1`–`72,223`) | 0 missing |
| `Station` | `station` | `str` | Monitoring station name (`38` unique) | 0 missing |
| `Agency` | `agency` | `str` | `Telangana SW` | 0 missing |
| `State LGD Code` / `State` | `state_lgd_code`, `state` | `int64` / `str` | `36` / `Telangana` | 0 missing |
| `District LGD Code` / `District` | `district_lgd_code`, `district` | `int64` / `str` | `22` districts (1-to-1 with LGD code) | 0 missing |
| `Tehsil`..`Local River` (9 cols) | `tehsil`..`local_river` | `str` | Administrative & river hierarchy | **100% `'-'` (`72,223/72,223`)** |
| `Latitude`, `Longitude` | `latitude`, `longitude` | `float64` | Coordinates (`38` lat, `37` lon) | `Kinnerasani project` & `Lanka sagar` share `80.657` lon |
| `Data Acquisition Time` | `timestamp_raw` | `str` | Observation timestamp (`%d-%m-%Y %H:%M`) | 0 unparsed |
| `Telemetry Hourly Rainfall (mm)` | `rainfall_mm` | `float64` | Telemetry reading labeled hourly rainfall (mm) | `0` NaN, `0` zeros, `19` `< 0`, `51.6%` `> 50` |

---

## 3. Exploratory Data Analysis & Distribution Shift

### 3.1 Statistical Summary (`Telemetry Hourly Rainfall (mm)`)

| Subset | Count | Mean | Median | Mode | Std | Variance | Min | Q1 | Q3 | IQR | Max | Skewness |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **All Raw Records** | 72,223 | 170.48 | 272.00 | 0.5 | 166.40 | 27,689.07 | -448.5 | 1.0 | 331.5 | 330.5 | 3,406.0 | 0.288 |
| **0–50 mm Subset** | 34,936 | 2.91 | 1.00 | 0.5 | 5.36 | 28.71 | 0.5 | 0.5 | 2.5 | 2.0 | 50.0 | 4.229 |
| **>50 mm Subset** | 37,268 | 327.79 | 330.50 | 331.5, 334.0 | 49.56 | 2,456.22 | 50.5 | 312.0 | 347.0 | 35.0 | 3,406.0 | 16.380 |

![Bimodal Value Distribution](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/01_rainfall_distribution.png)

![Yearly and Group Boxplots](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/02_rainfall_boxplots.png)

### 3.2 Station-Wise, District-Wise & Temporal Findings

- **Station Dichotomy:** `15` stations (**Group A**) have `2,397–4,598` rows each with overall medians `299.0–322.5 mm` (`60.2%–77.4%` `> 50 mm`) and contain all `19` negative values. `23` stations (**Group B**) have `343–1,532` rows each with medians `0.5–1.5 mm` (`0.0%–6.7%` `> 50 mm`).
- **District Coverage Bias:** Districts containing Group A stations (`BHUPALPALLY` median `316.5`, `ADILABAD` `307.0`, `RAJANNA SIRCILLA` `320.0`) appear much higher than `KHAMMAM` (`1.0`, `4` Group B stations) or `NALGONDA` (`0.5`, `3` Group B stations). District averages cannot be interpreted as higher actual rainfall totals.
- **Distribution Shift (`Sep 2023–Mar 2025` vs `Apr–Nov 2025`):** Group A stations emitted `~300–340 mm` continuously during dry winter months (`2024-12` median `319.5`, `2025-02` median `334.0`, `97.7%–98.4%` `> 50 mm`) with a smooth diurnal rise from `305.0` at `06:00` to `358.0` at `14:00`, before dropping back to `~1.0 mm` in `2025-04` (`1.0`), `2025-08` (`1.0`), and `2025-11` (`1.0`, despite `Mid manair balancing reservoir` spikes up to `3,406.0`).

![Station-wise Comparison](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/03_station_comparison.png)

![District-wise Comparison](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/04_district_comparison.png)

![Monthly Trends and Coverage](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/05_monthly_trends.png)

![Station x Year-Month Heatmap](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/06_temporal_heatmaps.png)

![Time-Series and Diurnal Patterns](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/07_time_series_and_patterns.png)

![Distribution Shift Investigation](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/08_distribution_shift_investigation.png)

---

## 4. Verified Findings vs. Assumptions vs. Unresolved Data-Quality Issues

This separation makes explicit what is directly proven by the data, what modeling assumptions were made, and what remains unresolved without external agency documentation.

### 4.1 Verified Findings (Directly Observed)
1. **Zero `0.0 mm` readings:** `0` of `72,223` rows equal `0.0`. The smallest positive value is `0.5 mm`.
2. **Duplicates & Conflicts:** `5,599` extra exact duplicate rows (excluding `SlNo`); `428` conflicting `(station, timestamp)` pairs (`856` rows, including exact `512.0` differences such as `[127.5, 639.5]` and `[149.0, 661.0]`).
3. **Negative Values:** `19` negative values (`-448.5` to `-45.0`), all at `9` Group A stations.
4. **Irregular Intervals:** `2,610` off-hour timestamps (`minute != 0`). Across `66,196` unique `(station, timestamp)` pairs (`66,158` intervals), `55.63%` are exact `1h`, `4.32%` are `< 1h`, and `40.04%` are gaps `> 1h` (max `6,174h`).
5. **Localization & Diurnal Cycle of Shift:** The `~300–358` regime is localized to `15` Group A stations (`Sep 2023–Mar 2025`), features dense hourly winter reporting (`>6,200` rows/month in `Dec 2024–Feb 2025`), and exhibits a smooth `06:00 -> 14:00` diurnal rise inconsistent with rainfall.

### 4.2 Explicit Assumptions & Preprocessing Choices
1. **No Zero-Imputation of Missing Hours:** Unrecorded timestamps are NOT replaced with `0.0 mm` because no documentation confirms non-reporting equals dry weather (telemetry dropouts also produce missing timestamps).
2. **Exact-Timestamp Alignment Only:** Lags (`t-1h..3h`), rolling windows (`<= t`), and targets (`t+1h`) match exact timestamps; `27,978` base rows lacking `t+1h` are excluded rather than shifting across gaps.
3. **Preservation of Extreme Positive Values:** Values `> 50 mm` (including `37` values `> 500 mm` up to `3,406.0`) are retained with explicit flags (`flag_gt_50mm`..`flag_gt_500mm`) rather than silently deleted, so modeling and evaluation reflect raw telemetry reality honestly.
4. **Exclusion of Ambiguous Conflicts & Negatives:** `856` conflicting `(station, timestamp)` rows (cannot uniquely define ground truth) and `19` negative rows (physically invalid for rainfall) are excluded from [rainfall_modeling_base.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/rainfall_modeling_base.csv) (`65,749` rows retained = `91.04%` of raw).

### 4.3 Unresolved Data-Quality Issues
1. **Physical Origin of the `~300+ mm` Regime:** Without `Telangana SW` telemetry/sensor logs, it cannot be verified whether Group A's `~300–358` readings reflect a different physical sensor channel, unit scaling, cumulative counter, or firmware offset.
2. **Late-2025 Extreme Spikes:** `Mid manair balancing reservoir` (`525.5–3,406.0 mm` in `Oct–Dec 2025`), `Wyra Project_1` (`501.0–639.5 mm`), and `Boggulawagu` (`702.0 mm`) remain unverified as either gauge faults or extreme events.
3. **Missing Administrative Metadata:** All `9` columns `Tehsil`..`Local River` are `'-'` throughout.

---

## 5. Preprocessing, Feature Engineering & Leakage Audit

| Stage | Dataset | Rows | Transformation |
|---|---|---:|---|
| 1. Raw (Read-Only) | [rainfall_tel_hr_telangana_sw_ts_2021_2025.csv](file:///c:/Users/ASUS/RescueNet-AI/data/raw/rainfall/rainfall_tel_hr_telangana_sw_ts_2021_2025.csv) | 72,223 | Unmodified source CSV |
| 2. Quality-Checked | [rainfall_quality_checked.csv](file:///c:/Users/ASUS/RescueNet-AI/data/interim/rainfall_quality_checked.csv) | 72,223 | Standardized names, parsed timestamps, boolean `flag_*` columns |
| 3. Provisional Cleaned | [rainfall_provisional_cleaned.csv](file:///c:/Users/ASUS/RescueNet-AI/data/interim/rainfall_provisional_cleaned.csv) | 66,624 | Dropped `9` 100%-`'-'` columns & `5,599` exact duplicates; flagged anomalies retained |
| 4. Final Modeling Base | [rainfall_modeling_base.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/rainfall_modeling_base.csv) | 65,749 | Excluded `856` conflicting & `19` negative rows; extremes retained |
| 5. Modeling Target Subset | [rainfall_features_full.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/rainfall_features_full.csv) | 37,771 | Exact `t+1h` target available (`27,978` without `t+1h` dropped) |

### Chronological Split & Distribution Shift Across Splits

| Split | Rows (%) | Timestamp Span | Target Median | Mean | `> 50 mm` Share |
|---|---:|---|---:|---:|---:|
| **Train** | 26,443 (70.01%) | `2023-05-30 06:00` → `2025-02-10 03:00` | 313.00 mm | 238.12 mm | **71.3%** |
| **Validation** | 5,663 (14.99%) | `2025-02-10 04:00` → `2025-07-21 15:00` | 308.50 mm | 203.90 mm | **59.9%** |
| **Test (Untouched)** | 5,665 (15.00%) | `2025-07-21 16:00` → `2025-12-29 11:00` | **1.50 mm** | 12.15 mm | **1.7%** |

- **Zero-Leakage Verification:** Identical timestamps are kept together at split boundaries (`train.max < val.min` and `val.max < test.min`). All imputers (`SimpleImputer`), scalers (`StandardScaler`), encoders (`OneHotEncoder`, `OrdinalEncoder`), and 5-fold timestamp-grouped `TimeSeriesSplit` CV are fit strictly on Training data.
- **Rolling Feature Ablation (Validation Only):** Adding `rolling_mean_3h`, `rolling_max_3h`, `rolling_std_3h`, `rolling_obs_count_3h`, `rolling_mean_6h`, and `rolling_obs_count_6h` (computed strictly over `<= t` exact hourly grid) reduced mean Validation RMSE from `31.1691` to `30.5487` across `Ridge`, `RandomForest`, and `HistGradientBoosting`.
- **Feature/Inference Parity:** Verified `08_prediction.py` builds the exact `26` features in `final_model_metadata.json` (`feature_names_in_order`) with `max_feat_diff = 1.42e-14` and `max_pred_diff = 0.00` against batch `test.csv` scoring.

---

## 6. Validation-Only Model Comparison & Candidate Selection

Per strict ML evaluation discipline, **all candidate comparison and hyperparameter selection used Training and Validation data only** ([07_validation_model_comparison.csv](file:///c:/Users/ASUS/RescueNet-AI/reports/metrics/07_validation_model_comparison.csv)); the Test set was not inspected during selection.

- **Selection Metric Justification (`Validation RMSE`):** `Validation RMSE` was chosen as the primary selection criterion (matching the `TimeSeriesSplit` CV objective) because squared error strongly penalizes large miss errors during intense rainfall bursts, whereas `Validation MAE` is tracked alongside to monitor typical hourly error.

| Model | Stage | Train RMSE | Val MAE | Val RMSE | Val R² |
|---|---|---:|---:|---:|---:|
| **HistGradientBoosting_Tuned** | tuned | 43.26 | 8.99 | **28.56** | **0.9707** |
| RandomForest_Tuned | tuned | 40.18 | **7.51** | 28.59 | 0.9706 |
| RandomForest | untuned | 37.63 | 7.66 | 28.92 | 0.9699 |
| ExtraTrees | untuned | 37.82 | 7.60 | 29.09 | 0.9696 |
| ExtraTrees_Tuned | tuned | 41.44 | 7.93 | 29.12 | 0.9695 |
| HistGradientBoosting | untuned | 36.29 | 7.91 | 29.49 | 0.9687 |
| GradientBoosting | untuned | 40.70 | 7.71 | 30.68 | 0.9662 |
| DecisionTree | untuned | 41.08 | 8.18 | 31.33 | 0.9647 |
| **Persistence_Baseline** | baseline | 58.38 | 7.81 | 31.49 | 0.9643 |
| Ridge | untuned | 49.46 | 12.77 | 33.24 | 0.9603 |
| LinearRegression | untuned | 49.46 | 12.79 | 33.25 | 0.9603 |
| Ridge_Tuned | tuned | 49.56 | 12.61 | 33.92 | 0.9586 |

- **Selected ML Candidate:** `HistGradientBoosting_Tuned` (`max_iter=150, max_depth=4, learning_rate=0.03, min_samples_leaf=50, l2_regularization=0.1`; 5-fold CV RMSE `56.12`, Validation RMSE **`28.56 mm`** vs Persistence `31.49 mm`, a `9.3%` RMSE reduction on Validation). Note that `Persistence_Baseline` still achieved lower Validation MAE (`7.81 mm` vs `8.99 mm`).

---

## 7. Untouched Test Set Evaluation & Distribution-Shift Impact

Only `Persistence_Baseline` and the validation-selected `HistGradientBoosting_Tuned` were evaluated on the untouched Test split ([07_final_test_evaluation.csv](file:///c:/Users/ASUS/RescueNet-AI/reports/metrics/07_final_test_evaluation.csv)):

| Model | Val MAE | Val RMSE | Test MAE | Test MSE | Test RMSE | Test R² |
|---|---:|---:|---:|---:|---:|---:|
| **Persistence_Baseline** | **7.81** | 31.49 | **9.53** | 7,342.19 | 85.69 | 0.2456 |
| **HistGradientBoosting_Tuned** | 8.99 | **28.56** | 15.09 | **7,263.00** | **85.22** | **0.2538** |

### Regime-Stratified & Diagnostic Breakdown on Untouched Test

| Test Subset | Rows | Model | MAE | RMSE | R² |
|---|---:|---|---:|---:|---:|
| **`<= 50 mm` (Physical Rain)** | 5,568 | `Persistence_Baseline` | **4.80** | 42.93 | -55.49 |
| **`<= 50 mm` (Physical Rain)** | 5,568 | `HistGradientBoosting_Tuned` | 9.63 | **19.26** | -10.38 |
| **`> 50 mm` (Extreme/Anomalous)** | 97 | `Persistence_Baseline` | **281.19** | **568.36** | **0.1704** |
| **`> 50 mm` (Extreme/Anomalous)** | 97 | `HistGradientBoosting_Tuned` | 328.32 | 634.72 | -0.0347 |

### How the Train/Val → Test Distribution Shift Affects Reliability
1. **Regime Mismatch Undermines ML Calibration:** `Train` (`71.3% > 50 mm`) and `Val` (`59.9% > 50 mm`) are dominated by the `~300+ mm` regime, while `Test` (`Jul–Dec 2025`) is `98.3%` in the `<= 50 mm` physical rainfall regime (`median = 1.50 mm`). Consequently, `HistGradientBoosting_Tuned` carries upward regime bias learned from 2023–early 2025 into late 2025, resulting in **58% higher Test MAE (`15.09 mm` vs `9.53 mm`)** and **2× higher MAE on physical rain (`9.63 mm` vs `4.80 mm`)**.
2. **Monthly & Station Dominance of Persistence:** Persistence achieved lower MAE at **`37` of `38` stations**, lower RMSE at **`30` of `38` stations**, and lower MAE in **`5` of `6` test months** (winning both MAE and RMSE in `2025-07` through `2025-10`). `HistGradientBoosting_Tuned` only slightly lowered global Test RMSE (`85.22` vs `85.69`) due to `2025-11` (`RMSE 381.98` vs `403.01`), where `Mid manair balancing reservoir` spikes up to `3,406.0 mm` dominated squared error.
3. **Missing Lag Impact:** On Test rows without `t-1h` (`has_lag_1h = 0`, `n = 1,804`), Persistence achieved `MAE = 6.25 mm` and `RMSE = 41.86 mm` vs `HistGradientBoosting_Tuned` `MAE = 13.84 mm` and `RMSE = 43.24 mm`.
4. **Honest Final Assessment:** Because `Persistence_Baseline` decisively outperforms `HistGradientBoosting_Tuned` on typical hourly error (`MAE 9.53 vs 15.09 mm`) and across almost all stations and normal monsoon months, **the ML model does NOT reliably outperform the Persistence Baseline for operational next-hour rainfall forecasting** on this dataset as currently recorded.

![Model Comparison Metrics](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/09_model_comparison_metrics.png)

![Actual vs Predicted](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/10_actual_vs_predicted.png)

![Residual Analysis](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/11_residual_analysis.png)

![Error by Station and Time](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/12_error_by_station_and_time.png)

---

## 8. Limitations & Next Steps

- **Limitations:** Unresolved `~300+ mm` telemetry shift (`Sep 2023–Mar 2025`), zero `0.0 mm` records (preventing dry-hour vs outage distinction), `40.04%` inter-observation gaps `> 1h`, no synoptic meteorological variables, and single-target hourly rainfall scope (not flood-risk).
- **Future Improvements:** Obtain `Telangana SW` telemetry channel documentation to separate/correct Group A `>50 mm` anomalies; incorporate verified zero-rainfall hours and weather predictors; add spatial neighbor features; and integrate river water levels (`rwl_tel_hr_telangana_sw_006/007`), discharge (`river_discharge_manual_daily_telangana_sw_ts_2001_2025.csv`), catchment data, and flood labels in subsequent `RescueNet-AI` phases.
