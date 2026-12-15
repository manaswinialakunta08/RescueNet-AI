# RescueNet-AI — Phase 2: River Discharge Data Cleaning & Preprocessing Report

> **Preprocessing Script & Config:** [`02_preprocessing.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/river_discharge/02_preprocessing.py), [`config.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/river_discharge/config.py), [`02_preprocessing_summary.json`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/02_preprocessing_summary.json)

---

## 1. Raw Integrity & Cleaning Decisions

| Operation / Check | Input Count | Output / Action | Reason |
|---|---:|---:|---|
| Raw CSV Preservation | 2,120 rows | **Unchanged** | Raw file kept read-only (`311,771` bytes) |
| Column Standardization | 20 columns | Renamed to `snake_case` | Follows project convention; unit verified as `m3/sec` |
| Timestamp Parsing | 2,120 rows | 0 invalid (`obs_date` normalized) | Standardizes `08:00/08:03/08:30/09:00/10:00` to calendar date |
| `'-'` Placeholders -> `NaN` | 6 columns | `2,120` in Block/Village/Sub(Sub)Tributary; `1,067` Tributary; `1,033` Local River | Eliminates literal hyphen strings representing missing metadata |
| `local_river` Case Typo | 34 rows (`PRODDATUR`) | `'krishna'` -> `'Krishna'` | Consistent naming without altering measurements |
| Exact Duplicates / Date Conflicts | 0 | **0 removed** | Zero exact duplicates (even excl. `SlNo`) and 0 conflicts |
| Negative Values / Target Imputation | 0 | **0 imputed / 0 dropped** | All `2,120` measurements are non-negative and preserved |

---

## 2. Quality & Suitability Flags Added (Conservative Preservation)

Rather than blindly discarding high-discharge pulses or zero observations, [`river_discharge_cleaned.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/river_discharge/river_discharge_cleaned.csv) (`2,120` rows) retains all records and appends explicit audit flags:

- `flag_zero_discharge`: `2,070` rows (`97.64%`) equal to `0.0 m3/sec`.
- `flag_high_discharge_candidate`: `17` rows `>= 50.0 m3/sec` (`BAYYARAM` — preserved as genuine high-flow observations).
- `flag_offseason_march2008_pulse`: `2` rows (`2008-03-24 = 198.40 m3/s`, `2008-03-25 = 51.39 m3/s` in dry summer at `BAYYARAM`) — preserved and tracked in Test sensitivity evaluation.
- `flag_time_0803_typo`: `317` rows (`VARDHAMANKOT` `307`, `PRODDATUR` `10`) with acquisition time `08:03`.
- `flag_sparse_monthly_station`: `110` rows (`BUTARAM`, `MANDALAPADU`, `MANGAPET`, `PRODDATUR` — zero 1-day intervals).
- `flag_all_zero_station`: `1,080` rows (`VARDHAMANKOT`, `PRODDATUR`, `BUTARAM` — 100% zero discharge).
- `is_daily_monitoring_station`: `2,010` rows ([`river_discharge_daily_stations.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/river_discharge/river_discharge_daily_stations.csv)).
- `is_nonzero_daily_station`: `977` rows ([`river_discharge_bayyaram_cleaned.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/river_discharge/river_discharge_bayyaram_cleaned.csv) — **only modeling-viable station**).

Positive and flagged flow events are also mirrored in [`02_flagged_positive_events_audit.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/interim/river_discharge/02_flagged_positive_events_audit.csv).

---

## 3. Suitability Determination Before Feature Engineering

1. **Multi-station pooling is invalid for next-day forecasting metrics:** 4 stations (`110` rows) have **zero** consecutive 1-day intervals, and `VARDHAMANKOT` (`1,033` rows) is `100.0%` zero (including it in Test evaluation artificially halves MAE without modeling flow dynamics).
2. **`BAYYARAM` (`977` rows) is the sole station eligible** for Phase 4–9 next-day discharge modeling, subject to strict gap-aware lag constraints and sparse positive-event sample size (`44` positive rows total).
