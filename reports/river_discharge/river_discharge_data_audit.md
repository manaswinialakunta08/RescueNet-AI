# RescueNet-AI — Phase 1: River Discharge Data Audit Report

> **Raw Dataset Audited:** [`river_discharge_manual_daily_telangana_sw_ts_2001_2025.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/raw/river_discharge/river_discharge_manual_daily_telangana_sw_ts_2001_2025.csv) (`311,771` bytes, unmodified)
> **Audit Script & Tables:** [`01_dataset_audit.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/river_discharge/01_dataset_audit.py), [`river_discharge_audit.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/river_discharge_audit.csv), [`river_discharge_column_audit.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/river_discharge_column_audit.csv), [`01_audit_summary.json`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/01_audit_summary.json)

---

## 1. Structural & Schema Overview

- **Dimensions:** **`2,120` rows x `20` columns**.
- **Measurement Column & Verified Unit:** `Manual Daily River Water Discharge (m3/sec)` -> **`m3/sec`** (`float64`). No alternative unit conversions were invented or assumed.
- **Timestamp Column & Format:** `Data Acquisition Time`, format `%d-%m-%Y %H:%M`, zero invalid parses (`0 / 2,120`).
- **True Date Range vs Filename:** Although the filename lists `2001_2025`, **actual records span `2003-01-01 08:30:00` to `2008-03-31 08:00:00` ONLY**. There are zero records in `2001–2002` or `2009–2025`, and **zero temporal overlap** with the `2021–2025` rainfall or river water-level telemetry datasets.
- **Geographical Coverage:**
  - **1 Agency:** `Telangana SW` (`State LGD Code = 36`, `State = Telangana`)
  - **2 Basins / Rivers:** `Krishna` (`2,075` rows, 4 stations) and `Godavari` (`45` rows, 2 stations)
  - **5 Districts:** `NALGONDA` (`1,067`), `MAHABUBABAD` (`977`), `WARANGAL RURAL` (`32`), `KHAMMAM` (`31`), `BHUPALPALLY` (`13`)
  - **6 Stations:** `VARDHAMANKOT`, `BAYYARAM`, `PRODDATUR`, `MANGAPET`, `MANDALAPADU`, `BUTARAM`

---

## 2. Missing Values & Metadata Placeholders

- **Standard Pandas `NaN` count:** `0` across all 20 columns.
- **Literal Dash (`'-'`) Placeholders:**
  - `Block`, `Village`, `Subtributary`, `SubSubtributary`: **`2,120 / 2,120` (`100.0%`)** contain `'-'`.
  - `Tributary`: **`1,067 / 2,120` (`50.33%`)** contain `'-'` (`VARDHAMANKOT` and `PRODDATUR`).
  - `Local River`: **`1,033 / 2,120` (`48.73%`)** contain `'-'` (`VARDHAMANKOT`), while `PRODDATUR` uses lowercase `'krishna'` (`34` rows).

---

## 3. Data Quality & Integrity Findings

| Check | Result | Evidence / Interpretation |
|---|---:|---|
| Exact duplicate rows | `0` | Verified across all columns and excluding `SlNo` |
| Duplicate `(Station, Timestamp)` or `(Station, Date)` | `0` | At most 1 observation per station per calendar day |
| Conflicting readings on same `(Station, Date)` | `0` | Zero conflicts |
| Negative discharge values (`< 0 m3/sec`) | `0` | Minimum observed is `0.0 m3/sec` |
| Zero discharge readings (`== 0.0 m3/sec`) | `2,070` (**`97.64%`**) | Severe zero-inflation across all 6 stations |
| Positive discharge readings (`> 0.0 m3/sec`) | `50` (**`2.36%`**) | Concentrated in `BAYYARAM` (`44`), `MANGAPET` (`5`), `MANDALAPADU` (`1`) |
| Acquisition time anomalies | `317` rows at `08:03` | Likely transposition typo for `08:30` at `VARDHAMANKOT` (`307`) & `PRODDATUR` (`10`); other times: `08:30` (`1,655`), `08:00` (`111`), `09:00` (`29`), `10:00` (`8`) |
| Off-season high discharge anomaly | `2` rows (`Mar 2008`) | `BAYYARAM` jumped `0.0 -> 198.40 -> 51.39 -> 0.0` on `2008-03-24/25` during dry summer without rain context |

---

## 4. Station-Wise Observation & Sampling Audit

| Station | District | Basin | Rows | Span | Coverage % | 1-Day Pairs | Gaps >1d | Max Gap (d) | Pos (>0) Rows | Max (`m3/s`) | Regime |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| `VARDHAMANKOT` | NALGONDA | Krishna | 1,033 | `2003-01-01` – `2006-04-30` | 84.95% | 1,027 | 5 | 63 | **0 (0.0%)** | 0.000 | Daily-with-gaps (All Zero) |
| `BAYYARAM` | MAHABUBABAD | Krishna | 977 | `2003-01-01` – `2008-03-31` | 50.97% | 956 | 20 | 367 | **44 (4.5%)** | 275.625 | Daily-with-gaps (Viable) |
| `PRODDATUR` | NALGONDA | Krishna | 34 | `2003-01-01` – `2006-04-01` | 2.86% | **0** | 33 | 92 | 0 (0.0%) | 0.000 | Monthly/Sparse |
| `MANGAPET` | WARANGAL RURAL | Godavari | 32 | `2003-01-01` – `2008-03-01` | 1.70% | **0** | 31 | 517 | 5 (15.6%) | 3.005 | Monthly/Sparse |
| `MANDALAPADU` | KHAMMAM | Krishna | 31 | `2003-01-01` – `2008-03-01` | 1.64% | **0** | 30 | 670 | 1 (3.2%) | 6.203 | Monthly/Sparse |
| `BUTARAM` | BHUPALPALLY | Godavari | 13 | `2003-01-01` – `2006-01-01` | 1.19% | **0** | 12 | 519 | 0 (0.0%) | 0.000 | Monthly/Sparse |

**Audit Conclusion:** Only **`BAYYARAM`** combines consecutive daily sampling (`956` 1-day pairs) with non-zero discharge events (`44` positive rows). Four stations (`PRODDATUR`, `MANGAPET`, `MANDALAPADU`, `BUTARAM`) have `0` consecutive daily pairs, and `VARDHAMANKOT` records `0.0 m3/sec` across 100% of its `1,033` days.
