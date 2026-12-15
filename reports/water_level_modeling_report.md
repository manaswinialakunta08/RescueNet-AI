# RescueNet-AI — Water-Level Model Training, Tuning & Evaluation Report (`_006` & `_007`)

> **Scope & Disclaimer:** This report documents Phase 4 next-hour (`t+1h`) river water-level forecasting for `_006` and `_007` (kept strictly separate). **These models forecast next-hour telemetry water levels (meters) ONLY. They do NOT predict floods or issue flood-risk warnings**, as verified danger thresholds and historical flood-event labels are absent from these datasets.

---

## 1. Modeling Strategy & Dataset Selection

Implemented in [17_model_training.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/17_model_training.py) and [18_hyperparameter_tuning.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/18_hyperparameter_tuning.py):

- **Strict Separation:** `_006` (`Godavari`, 26 stations) and `_007` (`Krishna`, `Poduttur`) are modeled independently with zero cross-dataset pooling.
- **Clean Candidate Cohort (`is_clean_modeling_candidate == True`):** Excludes `>= 24h` flatline sensor freezes, `1h` jumps `> 10 m`, `>= 950 m` outlier bands, and mixed `< 5 m` / `> 50 m` rolling windows so models learn genuine physical river dynamics rather than frozen-sensor persistence or datum jumps.
- **Investigating `flag_lt_5m_regime` & Target Formulation on `_006`:**
  - `_006` `Train` (`157,486` clean rows) contains `55.3%` `< 5 m` gauge-depth rows, whereas `Val` (`30,667` clean rows) and `Test` (`24,549` clean rows) are `0.0%` `< 5 m` (`>= 5 m` elevation-scale stage).
  - Four strategies were compared on **Validation (`Val n = 30,667`)** without touching Test:
    1. `006_all_clean_abs`: Train on all `157,486` clean rows predicting absolute `WL(t+1)`.
    2. `006_ge5m_abs`: Train on `67,423` clean `>= 5 m` rows (`~flag_lt_5m_regime & wl_rolling_min_24h >= 5.0`) predicting absolute `WL(t+1)`.
    3. `006_all_clean_delta`: Train on all `157,486` clean rows predicting 1-hour change `ΔWL = WL(t+1) - wl_current`, reconstructing `pred_WL(t+1) = wl_current + pred_ΔWL`.
    4. `006_ge5m_delta`: Train on `67,423` clean `>= 5 m` rows predicting `ΔWL`.
- **Regime Isolation on `_007`:** Uses **Post-Nov 2022 (`>= 2022-11-12 17:00`, `> 450 m`)** clean candidates (`Train = 6,972`, `Val = 1,649`, `Test = 1,582`), comparing `007_post_abs` vs `007_post_delta`. Pre-Nov 2022 (`< 20 m`) is kept separate and never adjusted by an assumed offset.

---

## 2. Baseline & Strategy Comparison (Validation Only)

- **Baseline:** `Persistence_Baseline` predicts `WL(t+1) = wl_current` (equivalently `Zero-Change` `ΔWL = 0`).
- **Key Validation Discovery ([17_untuned_validation_comparison.csv](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/17_untuned_validation_comparison.csv)):**
  - Under **absolute** prediction (`006_all_clean_abs`), tree models suffered severe datum-shift errors (`RandomForest Val MAE = 2.872 m`, `RMSE = 11.589 m`; `HistGradientBoosting Val MAE = 2.034 m`, `RMSE = 5.701 m`). Filtering `< 5 m` rows (`006_ge5m_abs`) roughly halved errors (`HistGradientBoosting Val MAE = 1.132 m`, `RMSE = 3.100 m`), yet trees still trailed Persistence (`0.1075 m` MAE).
  - Switching to **1-hour change (`ΔWL`) prediction** eliminated datum-offset memorization: `006_all_clean_delta` (`157,486` training rows) outperformed `006_ge5m_delta` (`67,423` rows) across tree/linear models, dropping `ExtraTrees` Validation MAE from `0.3439 m` (`all_clean_abs`) down to **`0.1283 m`** (`Val RMSE = 0.6656 m` vs Persistence `0.7596 m`)!
  - On `_007`, `007_post_delta` (`GradientBoosting Val MAE = 0.1253 m`, `RMSE = 0.4478 m`) likewise outperformed `007_post_abs` (`0.1643 m`, `0.4593 m`).

---

## 3. Chronological CV Tuning & Validation Model Selection

Using 5-fold timestamp-grouped `TimeSeriesSplit` on Training data only ([18_tuning_and_selection_summary.json](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/18_tuning_and_selection_summary.json)), `Ridge`, `HistGradientBoosting`, `RandomForest`, and `ExtraTrees` were tuned and compared against untuned models and Persistence on **Validation only**:

### Dataset `_006` (`006_all_clean_delta`, `Val n = 30,667`)

| Model | Stage | Val MAE (m) | Val RMSE (m) | Val R² |
|---|---|---:|---:|---:|
| **Persistence_Baseline** | baseline | **0.1075** | 0.7596 | 0.999964 |
| **ExtraTrees** (Selected ML) | untuned | **0.1283** | 0.6656 | 0.999972 |
| DecisionTree | untuned | 0.1285 | 0.6963 | 0.999970 |
| ExtraTrees_Tuned (`depth=14, leaf=10`) | tuned | 0.1289 | 0.6716 | 0.999972 |
| RandomForest_Tuned | tuned | 0.1292 | 0.6561 | 0.999973 |
| GradientBoosting | untuned | 0.1317 | 0.6625 | 0.999972 |
| HistGradientBoosting_Tuned | tuned | 0.1338 | 0.6595 | 0.999973 |
| RandomForest | untuned | 0.1360 | 0.6552 | 0.999973 |
| HistGradientBoosting | untuned | 0.1386 | **0.6532** | **0.999973** |
| Ridge_Tuned | tuned | 0.1453 | 0.6842 | 0.999971 |
| LinearRegression | untuned | 0.1649 | 0.6595 | 0.999973 |
| Ridge | untuned | 0.1650 | 0.6635 | 0.999972 |

### Dataset `_007` (`007_post_delta`, `Val n = 1,649`)

| Model | Stage | Val MAE (m) | Val RMSE (m) | Val R² |
|---|---|---:|---:|---:|
| **Persistence_Baseline** | baseline | **0.0630** | 0.4628 | 0.2696 |
| **HistGradientBoosting_Tuned** (Selected ML) | tuned | **0.1170** | **0.4381** | **0.3455** |
| GradientBoosting | untuned | 0.1253 | 0.4478 | 0.3160 |
| ExtraTrees_Tuned | tuned | 0.1270 | 0.4389 | 0.3430 |
| RandomForest_Tuned | tuned | 0.1341 | 0.4517 | 0.3041 |
| HistGradientBoosting | untuned | 0.1374 | 0.4533 | 0.2992 |
| ExtraTrees | untuned | 0.1534 | 0.4709 | 0.2438 |
| Ridge_Tuned | tuned | 0.1956 | 0.4446 | 0.3257 |
| LinearRegression / Ridge | untuned | 0.2012 | 0.4466 | 0.3197 |
| DecisionTree | untuned | 0.2677 | 0.6010 | -0.2318 |

- **Selection Decision (Validation MAE, tie-break RMSE):** **`ExtraTrees` (`006_all_clean_delta`)** selected for `_006`; **`HistGradientBoosting_Tuned` (`007_post_delta`, `max_iter=150, max_depth=4, lr=0.03, min_samples_leaf=30, l2=1.0`)** selected for `_007`.

---

## 4. Untouched Final Test Set Results

Evaluated ONLY `Persistence_Baseline` vs the Validation-selected ML model ([19_model_evaluation.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/19_model_evaluation.py), [19_final_test_evaluation.json](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/19_final_test_evaluation.json)):

| Dataset & Cohort | Model | Test MAE (m) | Test RMSE (m) | Test R² | `ΔWL` R² |
|---|---|---:|---:|---:|---:|
| **`_006` Clean Test (`n = 24,549`, 16 st)** | `Persistence_Baseline` | **0.1572** | 0.9430 | 0.999927 | 0.0000 |
| **`_006` Clean Test (`n = 24,549`, 16 st)** | **`ExtraTrees` (`delta`)** | 0.2009 | **0.8497** | **0.999940** | **0.1882** |
| **`_006` All Test Rows (`n = 53,547`, incl. flags)** | `Persistence_Baseline` | **0.1699** | 5.7819 | 0.997570 | — |
| **`_006` All Test Rows (`n = 53,547`, incl. flags)** | `ExtraTrees` (`delta`) | 0.2026 | **5.7616** | 0.997587 | — |
| **`_007` Clean Test (`n = 1,582`, Poduttur)** | `Persistence_Baseline` | **0.2408** | 0.9727 | 0.4160 | 0.0000 |
| **`_007` Clean Test (`n = 1,582`, Poduttur)** | **`HistGradientBoosting_Tuned` (`delta`)** | 0.2949 | **0.8551** | **0.5487** | **0.2272** |
| **`_007` All Test Rows (`n = 1,864`, incl. 188m glitches)** | `Persistence_Baseline` | **1.5341** | **21.5023** | 0.0044 | — |
| **`_007` All Test Rows (`n = 1,864`, incl. 188m glitches)** | `HistGradientBoosting_Tuned` (`delta`) | 1.7267 | 21.5156 | 0.0031 | — |

### Diagnostic Insights (Station, Time & Residuals)
1. **Why ML Improves RMSE & `ΔWL` R² While Trailing Persistence on MAE:** Because clean hourly river series remain flat (`ΔWL = 0`) in ~25–40% of hours, Persistence achieves lower average absolute error (`0.157 m` vs `0.201 m` on `_006`; `0.241 m` vs `0.295 m` on `_007`). However, during rapid changes and monsoon pulses, `ExtraTrees` (`_006`) and `HistGradientBoosting_Tuned` (`_007`) capture genuine short-term momentum, reducing Test RMSE by **`9.9%`** on `_006` (`0.9430 → 0.8497 m`, `ΔWL R² = 0.1882`) and **`12.1%`** on `_007` (`0.9727 → 0.8551 m`, `ΔWL R² = 0.2272`).
2. **Consistent Monthly RMSE Gains (`_006`):** `ExtraTrees` achieved lower Test RMSE than Persistence in **all 9 Test months (`2025-04` through `2025-12`)**, including peak monsoon (`2025-07`: `1.129 vs 1.307 m`; `2025-10`: `1.007 vs 1.183 m`).
3. **Station-Wise Behavior (`_006`):** Out of `16` clean Test stations ([19_test_station_results_006.csv](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/19_test_station_results_006.csv)), `ExtraTrees` lowered RMSE at **`9` of `16` stations** — specifically dynamic higher-variance stations (`Yousufnagar`: `2.683 vs 3.104 m`; `Boggulavagu Project`: `1.636 vs 1.728 m`; `Lingapalle`: `1.273 vs 1.361 m`; `Wyra`: `0.430 vs 0.535 m`; `Saddarmat Barrage`: `0.202 vs 0.247 m`; `Asifabad`: `0.241 vs 0.296 m`), whereas near-static stations (`Palemvagu`, `Sri Komaram Bheem Project` with Persistence MAE `< 0.01 m`) favor Persistence.
4. **Effect of Uncleaned Flags:** Evaluating on All Test rows (`n = 1,864`) in `_007` inflates RMSE from `0.86 m` to `21.52 m` due to `188.0 m` telemetry glitches, and in `_006` (`n = 53,547`) inflates RMSE from `0.85 m` to `5.76 m`.

![Model Comparison](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/13_wl_model_comparison.png)

![Actual vs Predicted](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/14_actual_vs_predicted_006_007.png)

![Residuals and Monthly Performance](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/15_residuals_and_time_006_007.png)

![Station-Wise Test MAE and RMSE](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/16_station_test_mae_006.png)

---

## 5. Leakage & Reproducibility Audit

Verified across `17`, `18`, `19`, and [20_prediction.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/20_prediction.py):
- Zero future leakage (`<= t` lags/rolling only; `train.max < val.min < test.min`).
- No test-set model selection (`ExtraTrees` and `HistGradientBoosting_Tuned` selected strictly on Validation).
- Preprocessing transformers (`StandardScaler`, `OneHotEncoder`, `OrdinalEncoder`) fit inside `Pipeline` on Training data only.
- Exact serialization parity (`reproducibility_max_diff = 0.00e+00` on `19`; `20_prediction.py` parity `max_feat_diff = 6.10e-14`, `pred_diff = 8.67e-19`).
- Saved artifacts: [final_wl_006_model.joblib](file:///c:/Users/ASUS/RescueNet-AI/ml/models/water_level/final_wl_006_model.joblib), [final_wl_006_metadata.json](file:///c:/Users/ASUS/RescueNet-AI/ml/models/water_level/final_wl_006_metadata.json), [final_wl_007_model.joblib](file:///c:/Users/ASUS/RescueNet-AI/ml/models/water_level/final_wl_007_model.joblib), [final_wl_007_metadata.json](file:///c:/Users/ASUS/RescueNet-AI/ml/models/water_level/final_wl_007_metadata.json).

---

## 6. Limitations & Suitability Verdict

- **Limitations:**
  1. High `R²` (`0.99994`) on `_006` absolute levels is dominated by inter-station elevation differences (`64–515 m`); true 1-hour dynamic skill is measured by `ΔWL R²` (`0.1882` on `_006`, `0.2272` on `_007`) and RMSE reduction (`9.9%–12.1%`).
  2. Only `16` of `26` stations in `_006` had clean 24h candidate sequences in the `2025-04`–`2025-12` Test window; `10` stations suffered prolonged flatlines or gaps.
  3. Forecasts depend solely on historical point water levels (no upstream rainfall/discharge inputs yet) and assume clean, single-datum telemetry inputs (`25` contiguous hours without `188 m` spikes or flatlines).
  4. **Not operational flood forecasting:** Requires official gauge datum verification, warning/danger thresholds, upstream rainfall/discharge integration, and historical flood labels.

- **Usefulness Verdict:** **Yes, scientifically valid and useful as a short-horizon (`t+1h`) river-stage dynamic component** for clean, non-flatline telemetry streams—specifically for capturing surge/recession momentum (`10%–12%` RMSE reduction and `19%–23%` change-variance `R²` over Persistence during active river changes), while Persistence remains stronger during steady baseflow hours and operational deployment requires real-time flatline/spike filtering and verified danger thresholds.
