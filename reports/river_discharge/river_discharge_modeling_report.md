# RescueNet-AI — Phase 4–9: River Discharge Modeling & Evaluation Report (`BAYYARAM`)

> **CRITICAL SCOPE NOTICE**
> All models forecast **next-day manual daily river discharge (m3/sec)** for **BAYYARAM station ONLY** over the **`2003-01-02` to `2008-03-30`** record window.
> They do **NOT** predict floods, classify flood risk, or cover `2009–2025`.

---

## 1. Phase 4 — Feasibility & Causal Feature Engineering

### 1.1 Lag-Coverage Attrition (`BAYYARAM`, [`04_bayyaram_lag_attrition.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/04_bayyaram_lag_attrition.csv))

Multi-day gaps commonly occur immediately before/after monsoon pulses (`27d`, `68d`, `69d`, `2–9d`). Requiring exact consecutive multi-day lags collapses positive-event sample size:

| Contiguous Requirement (`[t-k .. t -> t+1]`) | Usable Rows | Positive `Q(t)` | Positive `Q(t+1)` |
|---|---:|---:|---:|
| `t -> t+1` only (`k = 0`) | 956 | 33 | 33 |
| **`lag_1d` + `t -> t+1` (`k = 1`, Chosen)** | **937** | **24** | **24** |
| `lag_2d` + `t -> t+1` (`k = 2`) | 920 | 17 | 17 |
| `lag_3d` + `t -> t+1` (`k = 3`) | 906 | 13 | 13 |
| `lag_7d` + `t -> t+1` (`k = 7`) | 861 | 4 | **4** (-83%) |
| `lag_14d` + `t -> t+1` (`k = 14`) | 796 | 2 | **2** |
| `lag_30d` + `t -> t+1` (`k = 30`) | 661 | 0 | **0** (-100%) |

### 1.2 Engineered Causal Features (`31` Finite Features, [`bayyaram_features.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/river_discharge/bayyaram_features.csv))

Because requiring exact `lag_7`/`lag_14`/`lag_30` wipes out 83%–100% of positive flows, we require strict 1-day continuity ONLY for `(t-1d, t, t+1d)` (`n = 937` rows) and compute causal rolling summaries over actually observed timestamps inside `[t-W+1d .. t]` (`min_periods=1`, zero future observations):
- **Mandatory Lag-1 & Dynamics (`6`):** `q_current`, `q_lag_1d`, `q_diff_1d`, `q_pct_change_1d_safe` (valid only when `q_lag_1d > 0`, bounded `[-1, 10]`, `0.0` when `q_lag_1d == 0`), `has_positive_current`, `has_positive_lag1`.
- **Causal Observed Calendar Windows (`16`):** 3-day, 7-day, and 14-day `mean`, `std`, `min`, `max`, `obs_count` + `q_ratio_to_win7d_mean`.
- **Calendar & Cyclical Seasonality (`9`):** `day`, `month`, `dayofyear`, `doy_sin`, `doy_cos`, `month_sin`, `month_cos`, `is_sw_monsoon_jun_sep`, `is_ne_monsoon_oct_dec`.

---

## 2. Phase 5 — Chronological Split Design ([`05_chronological_split_summary.json`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/05_chronological_split_summary.json))

- **Why Naive 70/15/15 Was Adjusted:** A rigid `70%` cutoff (`idx 655`, `2005-09-07`) splits directly through the single September 2005 monsoon pulse, leaving **only `2` positive target days (`0.31%`)** in Training (`bayyaram_train`).
- **Adjusted Event-Coherent Chronological Split (No Shuffling, Strict Ordering):**
  - **Train (`722` rows, `77.1%`):** `2003-01-02` to `2005-12-31` — `9` positive targets (`mean = 0.1988 m3/s`, **`max = 54.0500 m3/s`**).
  - **Validation (`155` rows, `16.5%`):** `2006-01-01` to `2006-08-13` — `5` positive targets (`mean = 1.3129 m3/s`, **`max = 64.7037 m3/s`**).
  - **Test (`60` rows, `6.4%`):** `2006-09-18` to `2008-03-30` — `10` positive targets (`mean = 21.4188 m3/s`, **`max = 274.9091 m3/s`** — **5.1x higher than Train max**).

---

## 3. Phase 6 & 7 — Baseline, ML Training & Chronological Tuning (Validation Selection)

Using 5-fold `TimeSeriesSplit` strictly on Training (`n = 722`) and selecting strictly on [`bayyaram_val.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/river_discharge/bayyaram_val.csv) (`07_val_comparison_abs.csv` & `07_val_comparison_delta.csv`):

| Mode | Model | Stage | CV Mean MAE (m3/s) | Val MAE (m3/s) | Val RMSE (m3/s) | Val R² | Val Pos MAE (m3/s) | Selected? |
|---|---|---|---:|---:|---:|---:|---:|:---:|
| **Baselines** | `Persistence_Baseline` | baseline | — | 0.3514 | 2.7865 | 0.8767 | 10.8932 | Benchmark |
| **Baselines** | `Seasonal_MonthMean_Baseline` | baseline | — | 1.3129 | 8.0428 | -0.0274 | 40.6985 | Benchmark |
| **Baselines** | `Zero_Baseline` | baseline | — | 1.3129 | 8.0428 | -0.0274 | 40.6985 | Benchmark |
| **`ABS`** | **`GradientBoosting_Tuned`** | **tuned** | **0.1650** | **0.3088** | **2.4352** | **0.9058** | **9.5380** | **Primary (`lr=0.08, depth=2, leaf=2, n=100`)** |
| `ABS` | `RandomForest` / `RandomForest_Tuned` | untuned/tuned | 0.1738 | 0.4090 / 0.4279 | 3.4989 / 3.4418 | 0.8056 / 0.8119 | 12.680 / 13.256 | — |
| `ABS` | `Ridge` (untuned) | untuned | — | 0.4391 | 2.6668 | 0.8871 | 13.5116 | — |
| `ABS` | `LinearRegression` | untuned | — | 2.9658 | 18.6356 | -4.5157 | 91.9411 | Collinear blow-up |
| **`DELTA`** | **`DecisionTree_Tuned`** | **tuned** | **0.1082** | **0.3287** | **2.7203** | **0.8825** | **10.1890** | **Secondary (`max_depth=2, min_samples_leaf=10`)** |
| `DELTA` | `RandomForest_Tuned` | tuned | 0.1054 | 0.3672 | 2.9593 | 0.8609 | 11.3826 | — |

On Validation (`max = 64.70 m3/s`, close to Train max `54.05 m3/s`), **both** validation-selected ML models (`GradientBoosting_Tuned ABS` and `DecisionTree_Tuned DELTA`) beat `Persistence_Baseline` on MAE, RMSE, and R².

---

## 4. Phase 8 — Untouched Test Evaluation (`n = 60`, `2006-09-18` to `2008-03-30`)

Full results in [`08_final_test_metrics.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/08_final_test_metrics.csv) and [`08_test_predictions_detail.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/08_test_predictions_detail.csv):

| Model | Test MAE (`m3/s`) | Test RMSE (`m3/s`) | Test R² | Pos Flow MAE (`n=10`) | Pos MAPE (`n=10`) | Zero Flow MAE (`n=50`) | Rapid Change MAE (`n=12`) | Excl. Mar 2008 R² |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`Persistence_Baseline`** | **13.9521** | 40.7232 | 0.4955 | 78.5732 | 81.77% | 1.0279 | 69.7605 | 0.7578 |
| `DecisionTree_Tuned (DELTA Secondary)` | 13.9657 | **40.4811** | **0.5015** | **77.3609** | 79.78% | 1.2867 | **68.6318** | **0.7622** |
| `GradientBoosting_Tuned (ABS Primary)` | 16.9085 | 50.1631 | 0.2345 | 96.6226 | **61.45%** | 0.9657 | 83.6322 | 0.2559 |
| `Seasonal_MonthMean_Baseline` | 20.9439 | 60.2075 | -0.1027 | 125.6634 | 95.86% | **0.0000** | 104.7195 | -0.1843 |
| `Zero_Baseline` | 21.4188 | 61.2058 | -0.1396 | 128.5126 | 100.00% | **0.0000** | 107.0938 | -0.2333 |

*Note on MAPE:* Global MAPE is mathematically undefined because `50 / 60` (`83.3%`) Test targets equal `0.0 m3/s`; therefore MAPE is computed strictly over the `n = 10` positive Test days (`Q_actual > 0`).

### Honest Scientific Diagnosis of Test Generalization
1. **Persistence wins overall Test MAE (`13.9521 m3/s`), and Primary ML (`GradientBoosting_Tuned ABS`) degrades substantially on Test (`MAE = 16.91 m3/s`, `R² = 0.2345`):**
   Because tree-based models predicting **absolute** levels cannot extrapolate beyond the maximum value seen during training (`54.05 m3/s`), `GradientBoosting_Tuned (ABS)` flat-capped its September 2006 flood-wave predictions at **`43.91 m3/s`** when observed flows reached `139.00`, `274.91`, and `190.77 m3/s` ([`08_test_predictions_detail.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/08_test_predictions_detail.csv)).
2. **`DecisionTree_Tuned (DELTA)` tracks extreme peaks far better (`R² = 0.5015` vs `0.4955`, RMSE `40.48` vs `40.72`) because `Q_t + ΔQ` scales with `Q_t`**, slightly edging out Persistence on `2006-09` (`MAE = 53.70` vs `55.04 m3/s`) and on positive/rapid-change days, though coarse `max_depth=2` leaf splits predicted `+3.59 m3/s` on two zero days in February 2007 (`zero_flow_mae = 1.29` vs `1.03`), costing overall MAE by `0.014 m3/s`.
3. **Dry-Season Unpredictable Spike (`2008-03`):** Excluding March 2008 (`0 -> 198.40 m3/s` in one dry day without antecedent signal) lifts `Persistence R²` to `0.7578` and `DELTA R²` to `0.7622`, whereas `ABS` remains broken (`0.2559`).

![Validation vs Test Comparison](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/figures/06_model_comparison_val_test.png)
![Actual vs Predicted Test](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/figures/07_actual_vs_predicted_test.png)
![Residual and Regime Errors](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/figures/08_residual_and_regime_errors.png)

---

## 5. Phase 9 — Model Artifacts & Prediction Verification

- **Saved Under [`ml/models/river_discharge/`](file:///c:/Users/ASUS/RescueNet-AI/ml/models/river_discharge/):** `best_model.joblib`, `best_delta_model.joblib`, `model_metadata.json`, `feature_columns.json`, `preprocessing_config.json`, `evaluation_metrics.json`, `station_info.json`, `prediction_schema.json`.
- **Prediction Verification ([`09_prediction.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/river_discharge/09_prediction.py)):**
  - Valid `2006-09-20 -> 2006-09-21` demo (`q_current = 274.9091 m3/s`, `actual = 190.7692`): `ABS` returned `43.91 m3/s` with explicit training-ceiling extrapolation warning; `DELTA` returned `273.4869 m3/s`; both matched feature rows with `parity_diff = 0.0`.
  - Invalid/unsupported input tests (`MANDALAPADU`, `VARDHAMANKOT`, `<2` days history, missing `t-1d`, negative flow) all raised explicit `ValueError` rejections.
