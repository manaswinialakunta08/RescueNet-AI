# RescueNet-AI — Phase 4 Water-Level Forecasting Report (`rwl_006` & `rwl_007`)

> **CRITICAL SCOPE NOTICE**
> All models in this phase forecast **next-hour river water level (in meters)** ONLY.
> Neither Dataset `006` nor Dataset `007` contains verified flood-event labels, official danger/warning thresholds, discharge ratings, or upstream–downstream catchment routing.
> **Next-hour water-level forecasts must NOT be interpreted as flood occurrence predictions or operational flood warnings.**

---

## 1. Executive Summary & Scientific Integrity

This report documents Phase 4 (Model Training, Chronological Hyperparameter Tuning, Station-Aware Generalization Analysis, and Untouched Test Evaluation) for both Telangana river water-level datasets, kept strictly separate:

1. **Dataset `006` (Godavari Basin — 26 stations):** Evaluated under two complementary formulations on `is_clean_modeling_candidate == True`:
   - **Water-Level Change (`006_delta` / `006_all_clean_delta`):** Trains across all 26 clean-candidate training stations (`n_train = 157,486`, `n_val = 30,667`, `n_test = 24,549`) to predict 1-hour change $\Delta WL_{t+1} = WL_{t+1} - WL_t$.
   - **Compatible Absolute Level (`006_abs` / `006_ge5m_abs`):** Excludes pre-transition `< 5.0 m` (`flag_lt_5m_regime == True`) rows from Training (`n_train = 67,423`, `n_val = 30,667`, `n_test = 24,549`) so training and evaluation share the same `>= 5 m` elevation-scale regime.
2. **Dataset `007` (Krishna Basin — Poduttur single station, Post-Nov-2022 regime only):** Uses `rwl_007_post_nov2022_{train,val,test}.csv` (`n_train = 6,972`, `n_val = 1,649`, `n_test = 1,582` clean candidates), kept strictly separate from pre-Nov-2022 records (`median 0.618 m`) without any assumed offset subtraction. Evaluated under both `007_delta` and `007_abs`.

### Honest Verdict vs Persistence Baseline

| Experiment | Validation-Selected Model | Val Pers MAE -> ML MAE (m) | Val Pers RMSE -> ML RMSE (m) | Clean Test n | Test Pers MAE -> ML MAE (m) | Test Pers RMSE -> ML RMSE (m) | ML Beats Pers MAE? | ML Beats Pers RMSE? |
|---|---|---:|---:|---:|---:|---:|:---:|:---:|
| **`006_delta`** (`006_all_clean_delta`) | `ExtraTrees` (untuned) | 0.1075 -> **0.1283** | 0.7596 -> **0.6656** | 24,549 | 0.1572 -> **0.2009** | 0.9430 -> **0.8497** | **No** | **Yes** |
| **`006_abs`** (`006_ge5m_abs`) | `LinearRegression` (untuned) | 0.1075 -> **0.1751** | 0.7596 -> **0.6617** | 24,549 | 0.1572 -> **0.2405** | 0.9430 -> **0.8179** | **No** | **Yes** |
| **`007_delta`** (`007_post_delta`) | `HistGradientBoosting_Tuned` | 0.0630 -> **0.1170** | 0.4628 -> **0.4381** | 1,582 | 0.2408 -> **0.2949** | 0.9727 -> **0.8551** | **No** | **Yes** |
| **`007_abs`** (`007_post_abs`) | `ExtraTrees_Tuned` | 0.0630 -> **0.1337** | 0.4628 -> **0.4574** | 1,582 | 0.2408 -> **0.8108** | 0.9727 -> **1.2163** | **No** | **No** |

**Key Conclusion:**
- **Persistence (`WL(t+1) = WL(t)`) achieves lower Test MAE than every ML model across all four experiments.** During normal hydrological hours, river water levels change by only ~0.00–0.05 m/h, so small non-zero ML regression residuals accumulate worse typical-hour MAE than predicting zero change.
- **ML improves Test RMSE in three experiments (`006_delta`, `006_abs`, `007_delta`), while `007_abs` fails severely (`R² = 0.0868` vs Persistence `0.4160`).** Inspection of the largest errors reveals why: ML learns slight mean-reversion/damping after multi-meter step jumps (`~7–9 m` single-hour shifts at Yousufnagar, Lingapalle, and Poduttur's recurring `544.789 m` plateau), reducing large-squared residuals at the cost of typical-hour MAE.

---

## 2. Dataset `006` — Godavari Basin (26 Stations)

### 2.1 Data Used, Split Structure & Station Coverage

- **Source Splits:** [`rwl_006_train.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_006_train.csv) (`2021-04-30 11:00` to `2023-09-18 09:00`), [`rwl_006_val.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_006_val.csv) (`2023-09-18 10:00` to `2025-04-06 15:00`), [`rwl_006_test.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_006_test.csv) (`2025-04-06 16:00` to `2025-12-31 22:00`).
- **Features (34 total):** 33 numeric features (`wl_current`, lags `1h/2h/3h/6h/12h/24h`, differences `1h/3h/6h/24h`, rise rates `3h/6h`, causal 6h & 24h rolling mean/std/min/max, calendar + cyclical `hour/month` encodings, `is_sw_monsoon_jun_sep`, `latitude`, `longitude`, `mean_sea_level`) + 1 categorical (`station`, one-hot encoded for linear/tree pipelines or native categorical for `HistGradientBoostingRegressor`).
- **Station Coverage Attrition Across Splits** (full table: [`006_station_split_coverage.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/006_station_split_coverage.csv)):
  - **Train Clean:** **26 / 26 stations** (`157,486` clean rows; `249,916` total rows).
  - **Validation Clean:** **25 / 26 stations** (`30,667` clean rows; `53,559` total rows — `Mandamarri` had `0 / 541` clean candidate windows in Val).
  - **Test Clean:** **16 / 26 stations** (`24,549` clean rows; `53,547` total rows). Ten stations (`Palwai Purushotham Rao Project`, `Nallavagu`, `Mandalapadu`, `Bayyaram`, `Nagulapeta`, `Kinnerasani`, `ChinnaBellal Kadam Project`, `Mandamarri`, `Bhutaram`, `Mallaruvagu Gourarapuvagu`) have **`test_clean = 0`** despite `1,191–3,192` raw Test rows each because missing 1h target/lag boundaries or quality exclusions prevented complete clean 25h windows in late 2025. Thus, Dataset `006` Test metrics evaluate performance over **16 surviving stations**, not all 26.

### 2.2 Regime Filtering (`flag_lt_5m_regime`)

- In `rwl_006_train.csv` clean candidates, **`90,063` rows (`57.2%`)** carry `flag_lt_5m_regime == True` vs **`67,423` (`42.8%`)** with `>= 5.0 m`.
- In Validation (`n = 30,667`) and Test (`n = 24,549`), **`0%`** of clean rows carry `flag_lt_5m_regime == True`.
- Excluding `< 5 m` gauge-depth rows from Training (`006_ge5m_abs`, `67,423` rows) is essential for **absolute-level** modeling so linear/tree targets align with the `>= 5 m` elevation regime observed in Val/Test. Conversely, predicting **1-hour change `ΔWL`** (`006_all_clean_delta`, `157,486` rows) is shift-invariant to constant station datums and allows safely retaining all 26 stations in Training.

### 2.3 Validation Comparison & Hyperparameter Tuning

Tuning used 5-fold timestamp-grouped `TimeSeriesSplit` strictly on Training rows ([`val_comparison_006_delta.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/val_comparison_006_delta.csv), [`val_comparison_006_abs.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/val_comparison_006_abs.csv)):

| Experiment | Model | Stage | CV Mean MAE (m) | Val MAE (m) | Val RMSE (m) | Val $R^2$ (Level) | Notes |
|---|---|---|---:|---:|---:|---:|---|
| **`006_delta`** | `Persistence_Baseline` | baseline | — | **0.1075** | 0.7596 | 0.999964 | Lowest Val MAE |
| `006_delta` | **`ExtraTrees`** (**Selected**) | untuned | — | **0.1283** | 0.6656 | 0.999972 | Val $\Delta R^2 = 0.2321$ |
| `006_delta` | `DecisionTree` | untuned | — | 0.1285 | 0.6963 | 0.999970 | Val $\Delta R^2 = 0.1597$ |
| `006_delta` | `ExtraTrees_Tuned` | tuned | 0.1599 | 0.1289 | 0.6716 | 0.999972 | `max_depth=10, min_samples_leaf=30, max_features=0.6` |
| `006_delta` | `RandomForest_Tuned` | tuned | 0.1648 | 0.1291 | 0.6561 | 0.999973 | `max_depth=10, min_samples_leaf=30, max_features=0.6` |
| `006_delta` | `GradientBoosting` | untuned | — | 0.1317 | 0.6625 | 0.999972 | Val $\Delta R^2 = 0.2394$ |
| `006_delta` | `HistGradientBoosting_Tuned` | tuned | 0.1752 | 0.1338 | 0.6595 | 0.999973 | `max_depth=4, lr=0.03, max_iter=150, leaf=30` |
| `006_delta` | `LinearRegression` | untuned | — | 0.1649 | 0.6595 | 0.999973 | Val $\Delta R^2 = 0.2463$ |
| **`006_abs`** | `Persistence_Baseline` | baseline | — | **0.1075** | 0.7596 | 0.999964 | Lowest Val MAE |
| `006_abs` | **`LinearRegression`** (**Selected**) | untuned | — | **0.1751** | **0.6617** | 0.999973 | Preserves near-unit slope on `wl_current` |
| `006_abs` | `Ridge` / `Ridge_Tuned` | untuned/tuned | 0.2751 | 0.1845 / 0.2005 | 0.6727 / 0.6837 | 0.999972 / 0.999971 | Regularization slightly shrinks slope |
| `006_abs` | `ExtraTrees_Tuned` / `ExtraTrees` | tuned/untuned | 15.3182 | 0.4595 / 0.5276 | 1.0751 / 1.3394 | 0.999927 / 0.999887 | Tree splits suffer on wide elevation spans (`~60–520 m`) |
| `006_abs` | `RandomForest` / `DecisionTree` | untuned | — | 1.8391 / 4.8891 | 6.9725 / 20.4093 | 0.996950 / 0.973869 | Severe absolute-level leaf discretization |

**Tuning Takeaway for `006`:** High-dimensional station elevation spans (`60–520 m`) cause tree models predicting absolute water levels (`006_abs`) to incur large discretization errors (`CV MAE 15.3–18.3 m`, `Val MAE 0.46–4.89 m`), whereas linear regression learns `WL(t+1) ≈ WL(t) + small correction` cleanly (`Val MAE 0.1751 m`). Switching target to `ΔWL` (`006_delta`) immediately brings tree ensembles down to `Val MAE 0.128–0.139 m` (`ExtraTrees` selected). Note also that level $R^2 > 0.9999$ in multi-station `006` data is dominated by between-station elevation differences (~70 m vs ~515 m); **`val_delta_r2` (~0.23–0.26)** and **MAE/RMSE** are the physically meaningful metrics.

### 2.4 Untouched Test Evaluation (`n = 24,549` Clean Rows, 16 Stations)

- **`006_delta` (`ExtraTrees`):**
  - **Clean Test:** `Persistence MAE = 0.1572 m`, **`ML MAE = 0.2009 m`** (Persistence better by 0.0437 m); `Persistence RMSE = 0.9430 m`, **`ML RMSE = 0.8497 m`** (ML better by 0.0933 m); `ΔWL R² = 0.1882`.
  - **Moving-Hour Clean Subset (`n = 20,044`, where `|wl_diff_1h| > 0` or `|ΔWL_actual| > 0`):** `Pers MAE = 0.1925 m -> ML MAE = 0.2162 m`; `Pers RMSE = 1.0437 m -> ML RMSE = 0.9142 m`.
  - **All Test Rows (Diagnostic, `n = 53,547` including flagged/flatlines):** `Pers MAE = 0.1699 m -> ML MAE = 0.2026 m`; `Pers RMSE = 5.7819 m -> ML RMSE = 5.7616 m` (unflagged/flagged single-hour spikes dominate RMSE).
  - **Residual Quantiles (`actual - pred`):** `p01 = -2.556 m`, `p05 = -0.175 m`, `p25 = -0.019 m`, `p50 = -0.005 m`, `p75 = -0.0004 m`, `p95 = +0.138 m`, `p99 = +3.843 m`.
- **`006_abs` (`LinearRegression`):**
  - **Clean Test:** `Pers MAE = 0.1572 m -> ML MAE = 0.2405 m`; `Pers RMSE = 0.9430 m -> ML RMSE = 0.8179 m`; `ΔWL R² = 0.2477`.

#### Station-Wise Performance Summary (`006_delta`, [`006_test_station_results.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/006_test_station_results.csv))
- Across all **16/16 stations** in Test, **Persistence beats `ExtraTrees` on MAE at 16/16 stations** (`0 / 16` wins for ML MAE), while **ML beats Persistence on RMSE at 9 / 16 stations** (`Yousufnagar`, `Boggulavagu Project`, `Lingapalle`, `Wyra`, `Gaddenna Suddavagu`, `Shanigaram`, `Mathadivagu Projecct`, `Saddarmat Barrage`, `Asifabad`).
- **Hardest Stations (driving aggregate error):**
  - `Yousufnagar` (`n = 1,313`): `Pers MAE 1.4549 m / RMSE 3.1038 m` vs `ML MAE 1.6904 m / RMSE 2.6831 m`. Largest errors in [`006_largest_errors.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/006_largest_errors.csv) show repeated discrete single-hour jumps between `~273.9 m` and `~281.5–281.8 m` (`±7.3 to ±7.7 m` in 1 hour).
  - `Boggulavagu Project` (`n = 1,498`): `Pers MAE 0.4921 m / RMSE 1.7281 m` vs `ML MAE 0.7699 m / RMSE 1.6356 m`.
  - `Lingapalle` (`n = 244`): `Pers MAE 0.2428 m / RMSE 1.3614 m` vs `ML MAE 0.2946 m / RMSE 1.2731 m` (exhibits `±8.17 m` step jumps `130.53 <-> 138.70 m`).
- **Monthly Trend (`2025-04` to `2025-12`, [`006_test_monthly_results.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/006_test_monthly_results.csv)):** Monsoon/post-monsoon months (`2025-07` Pers MAE `0.2816` vs ML `0.3114`; `2025-10` Pers MAE `0.2369` vs ML `0.2841`) have ~3–5x larger errors than dry December (`2025-12` Pers MAE `0.0518` vs ML `0.0811`).

### 2.5 Station-Aware Generalization (`GroupKFold` on Training Data Only)

To verify whether chronological splits across stations overstate generalization to **unseen monitoring stations**, we ran 5-fold `GroupKFold` grouped strictly by `station` on Training data only ([`006_station_aware_groupkfold_cv.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/006_station_aware_groupkfold_cv.csv)):

| Experiment | Seen-Station Val Pers -> ML MAE (m) | Unseen-Station 5-Fold GroupKFold Pers -> ML MAE (m) | Unseen-Station 5-Fold GroupKFold Pers -> ML RMSE (m) | Unseen Folds Beating Pers MAE | Unseen Folds Beating Pers RMSE |
|---|---:|---:|---:|:---:|:---:|
| **`006_delta`** (`ExtraTrees`) | 0.1075 -> 0.1283 | 0.1466 -> **0.1598** | 0.7143 -> **0.6434** | **0 / 5** | **5 / 5** |
| **`006_abs`** (`LinearRegression`) | 0.1075 -> 0.1751 | 0.1895 -> **0.2649** | 0.8811 -> **0.7662** | **0 / 5** | **4 / 5** |

**Finding:** `006_delta` transfers much more cleanly to unseen stations than `006_abs` (`+0.0132 m` MAE gap vs Persistence in `006_delta`, vs `+0.0754 m` gap in `006_abs`) because 1-hour differences `ΔWL` are invariant to unseen station elevation baselines. Still, Persistence wins MAE in **5 / 5** station-held-out folds for both experiments.

---

## 3. Dataset `007` — Krishna Basin, Poduttur Station (Post-Nov 2022 Regime Only)

### 3.1 Regime Selection & Clean Filtering

- In Phase 2/3, Poduttur exhibited an unresolved datum/regime shift starting around mid-November 2022: pre-shift `rwl_007_processed.csv` (`timestamp < 2022-11-12 17:00:00`, `n = 8,012`) has `median = 0.618 m` (`IQR = 0.280–0.983 m`), whereas post-shift (`n = 21,716`) operates around **`median = 539.03 m`** (consistent with MSL-referenced elevation, though unconfirmed by agency metadata).
- **Strict Separation:** Only [`rwl_007_post_nov2022_train.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_007_post_nov2022_train.csv) (`n_clean = 6,972`, `wl_current` range `537.09–544.789 m`), [`rwl_007_post_nov2022_val.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_007_post_nov2022_val.csv) (`n_clean = 1,649`, `538.46–544.789 m`), and [`rwl_007_post_nov2022_test.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_007_post_nov2022_test.csv) (`n_clean = 1,582`, `536.63–544.789 m`) were used. No assumed offset correction was ever applied, and `latitude`, `longitude`, `mean_sea_level`, and `station` constants were omitted (`30` numeric dynamic/calendar features).

### 3.2 Validation Comparison & Tuning (`007_delta` vs `007_abs`)

| Experiment | Model | Stage | CV Mean MAE (m) | Val MAE (m) | Val RMSE (m) | Val $R^2$ (Level) | Best Tuned Hyperparameters |
|---|---|---|---:|---:|---:|---:|---|
| **`007_delta`** | `Persistence_Baseline` | baseline | — | **0.0630** | 0.4628 | 0.2696 | — |
| `007_delta` | **`HistGradientBoosting_Tuned`** (**Selected**) | tuned | 0.5421 | **0.1170** | **0.4381** | **0.3455** | `l2=1.0, lr=0.03, max_depth=4, max_iter=150, leaf=30` |
| `007_delta` | `GradientBoosting` | untuned | — | 0.1253 | 0.4478 | 0.3160 | Val $\Delta R^2 = 0.0635$ |
| `007_delta` | `ExtraTrees_Tuned` | tuned | 0.5019 | 0.1270 | 0.4389 | 0.3430 | `max_depth=10, max_features=0.6, leaf=30` |
| `007_delta` | `Ridge_Tuned` / `LinearRegression` | tuned/untuned | 0.5581 | 0.1956 / 0.2012 | 0.4446 / 0.4466 | 0.3257 / 0.3197 | `alpha=500.0` |
| **`007_abs`** | `Persistence_Baseline` | baseline | — | **0.0630** | 0.4628 | 0.2696 | — |
| `007_abs` | **`ExtraTrees_Tuned`** (**Selected**) | tuned | 0.5650 | **0.1337** | **0.4574** | **0.2866** | `max_depth=14, max_features=0.6, leaf=30` |
| `007_abs` | `RandomForest_Tuned` | tuned | 0.5787 | 0.1397 | 0.4612 | 0.2746 | `max_depth=10, max_features=0.6, leaf=30` |
| `007_abs` | `LinearRegression` | untuned | — | 0.2012 | 0.4466 | 0.3197 | Outperforms trees on Val RMSE/R² |

### 3.3 Untouched Test Evaluation (`n = 1,582` Clean Post-Nov-2022 Rows)

- **`007_delta` (`HistGradientBoosting_Tuned` — Primary):**
  - **Clean Test:** `Persistence MAE = 0.2408 m` vs **`ML MAE = 0.2949 m`** (Persistence wins MAE); `Persistence RMSE = 0.9727 m` vs **`ML RMSE = 0.8551 m`** (ML wins RMSE); Level `Pers R² = 0.4160` vs **`ML R² = 0.5487`** (`ΔWL R² = 0.2272`).
  - **Moving-Hour Subset (`n = 1,395`):** `Pers MAE 0.2731 -> ML MAE 0.3211 m`; `Pers RMSE 1.0358 -> ML RMSE 0.8936 m`.
  - **All Test Rows (Diagnostic, `n = 1,864`):** `Pers MAE 1.5341 / RMSE 21.5023 m` vs `ML MAE 1.7267 / RMSE 21.5156 m` (282 quality-excluded glitch/gap rows dominate MSE).
  - **Physical Mechanism Behind Errors ([`007_largest_errors.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/007_largest_errors.csv)):** Poduttur exhibits recurring abrupt 1-hour jumps up to an exact ceiling of **`544.789 m`** (observed identical max in Train, Val, and Test) followed by immediate multi-meter drops back to `~537.0–538.5 m` (e.g., `2025-03-29`, `2025-04-01`, `2025-04-02`, `2025-07-01`). `HistGradientBoosting_Tuned` reduces RMSE largely because it learns to predict a negative correction (`delta_pred ≈ -1.6 to -4.0 m`) right after hitting `544.789 m`, partially anticipating telemetry snap-back rather than true hydrological behavior.
- **`007_abs` (`ExtraTrees_Tuned` — Catastrophic Out-of-Range Breakdown):**
  - **Clean Test:** `ML MAE = 0.8108 m` (3.4x worse than Persistence `0.2408 m`), `ML RMSE = 1.2163 m` (worse than Persistence `0.9727 m`), `Level R² = 0.0868`, `ΔWL R² = -0.5637`, median residual `p50 = -0.441 m`.
  - **Cause:** Train `wl_current` min was **`537.09 m`** (Val min `538.46 m`), whereas dry-season Test drawdown (`2025-03` to `2025-05`) dropped to **`536.63 m`**. Because tree-ensemble leaf averages cannot extrapolate below training targets, `007_abs` systematically over-predicted levels during `2025-04` (`MAE 1.6518 m`) and `2025-05` (`MAE 1.4717 m`).

---

## 4. Verification, Integrity Audit & Saved Artifacts

All verification checks in [`integrity_and_leakage_audit.json`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/integrity_and_leakage_audit.json) passed:
- **Zero train/val/test timestamp overlap:** `True` for both `006` and `007`.
- **Zero NaN/inf inputs in clean splits:** `True` for all Train/Val/Test clean matrices.
- **Zero cross-station / lag / future target leakage:** `max_lag1_station_consistency_diff = 0.0`, `max_target_t_plus_1h_diff = 0.0`, target excluded from all feature lists, Test never used during CV/selection.
- **Serialization round-trip parity:** `max(|pred_orig - pred_reloaded|) = 0.0 < 1e-12` for both `006` and `007`.
- **Prediction Scripts Verified (`--demo` & invalid-input checks):** Both [`20_prediction_006.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/20_prediction_006.py) and [`21_prediction_007.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/21_prediction_007.py) achieved `parity_diff_vs_feature_row = 0.0` against feature rows, and rejected invalid sequence lengths, negative values, wrong stations, and pre-Nov-2022 timestamps/values (`< 100 m` for `007`).

### Saved Model Artifacts & Diagnostic Figures

- **Dataset `006` Artifacts:** [`ml/models/water_level/006/`](file:///c:/Users/ASUS/RescueNet-AI/ml/models/water_level/006/) (`best_model.joblib`, `best_abs_model.joblib`, `model_metadata.json`, `feature_columns.json`, `evaluation_metrics.json`)
- **Dataset `007` Artifacts:** [`ml/models/water_level/007/`](file:///c:/Users/ASUS/RescueNet-AI/ml/models/water_level/007/) (`best_model.joblib`, `best_abs_model.joblib`, `model_metadata.json`, `feature_columns.json`, `evaluation_metrics.json`)
- **Modeling Figures (`reports/water_level/modeling/`):**
  - [`01_model_comparison_test.png`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/01_model_comparison_test.png)
  - [`02_actual_vs_predicted_006_007.png`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/02_actual_vs_predicted_006_007.png)
  - [`03_residual_analysis_006_007.png`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/03_residual_analysis_006_007.png)
  - [`04_monthly_error_trends_006_007.png`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/04_monthly_error_trends_006_007.png)
  - [`05_station_wise_test_performance_006.png`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/05_station_wise_test_performance_006.png)
  - [`06_station_aware_groupkfold_006.png`](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/modeling/06_station_aware_groupkfold_006.png)

---

## 5. Final Comparison, Limitations & Next Steps

| Aspect | Dataset `006` (Godavari Basin) | Dataset `007` (Krishna Basin — Poduttur) |
|---|---|---|
| **Best Validation Model** | `ExtraTrees` (`006_delta`) / `LinearRegression` (`006_abs`) | `HistGradientBoosting_Tuned` (`007_delta`) / `ExtraTrees_Tuned` (`007_abs`) |
| **Beats Persistence MAE on Test?** | **No** (0.2009 vs 0.1572 m) | **No** (0.2949 vs 0.2408 m) |
| **Beats Persistence RMSE on Test?** | **Yes** (0.8497 vs 0.9430 m) | **Yes** (`007_delta`: 0.8551 vs 0.9727 m); **No** (`007_abs`: 1.2163 m) |
| **Target Reliability Assessment** | Suitable as an **experimental baseline**, but NOT operationally reliable without upstream rainfall/discharge drivers and station datum verification. | **Low standalone utility**: single station, small post-shift Test (`n = 1,582`), dry-season extrapolation issues for tree `abs` models, and `544.789 m` step artifacts. |

### Remaining Limitations
1. **Univariate water-level inputs lack causal drivers:** Models rely strictly on lagged river levels at the target gauge without basin rainfall (`rainfall_tel_hr`), upstream station lags, or reservoir/gate release logs.
2. **Persistence dominance on MAE:** Over 1-hour horizons, rivers exhibit strong autocorrelation; predicting zero change beats ML on MAE at **16/16** `006` test stations and at Poduttur.
3. **Sensor step jumps & station attrition:** Discrete `±7–9 m` single-hour jumps (Yousufnagar, Lingapalle, Poduttur `544.789 m`) inflate RMSE and mask physical hydrology, while 10 of 26 `006` stations produce zero clean Test windows.
4. **No flood thresholds or flood labels:** These models output meters only and **cannot** classify flood risk.

### Recommended Next Step for RescueNet-AI
- Integrate verified spatial-temporal rainfall (`rainfall_tel_hr`) and upstream-downstream river station couplings for multi-horizon (`3h`, `6h`, `12h`) water-level change modeling, and acquire official CWC/State danger/warning datum metadata before attempting any flood-risk classification.
