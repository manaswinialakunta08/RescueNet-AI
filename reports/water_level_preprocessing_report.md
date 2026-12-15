# RescueNet-AI — River Water-Level Preprocessing & Validation Report (`_006` & `_007`)

> **Scope & Status:** This report documents Phases 1–8 of detailed data validation, anomaly investigation, cleaning, and preprocessing for `rwl_tel_hr_telangana_sw_006_2021_2025.csv` and `rwl_tel_hr_telangana_sw_007_2021_2025.csv`. **No ML models have been trained, no danger thresholds or flood labels have been invented, and both original raw CSVs remain untouched.**

---

## 1. Confirmed Findings

1. **Duplicate & Conflicting Records (`07_conflict_investigation.py`):**
   - **`_006` (`897,783` raw rows):** Contains `153,208` exact duplicate extra rows (`17.07%`). After removing exact duplicates (`744,575` rows remain), **`64,703` conflicting `(Station, timestamp)` pairs (`129,406` rows)** remain.
   - **`_007` (`42,184` raw rows):** Contains `11,367` exact duplicate extra rows (`26.95%`). After exact deduplication (`30,817` rows remain), **`529` conflicting `(Station, timestamp)` pairs (`1,058` rows)** remain.
   - **Zero metadata divergence:** Within conflicting pairs in both `_006` and `_007`, `Agency`, `District`, `River`, `Basin`, `Latitude`, `Longitude`, `RL_of_zeroGauge`, and `MeanSeaLevel` are **100% identical** (`0` metadata differences). Nearly all conflicts (`64,699 / 64,703` in `_006` and `529 / 529` in `_007`) occur on adjacent `SlNo` rows (`slno_median_gap = 1.0`), frequently showing exact integer offsets (`621` pairs in `_006`, `24` in `_007`), `NaN vs value` pairs (`412` in `_006`, `14` in `_007`), or mixed `< 5 m` vs `> 50 m` values (`210` in `_006`, `4` in `_007`).

2. **Poduttur (`_007`) Measurement Shift (`08_poduttur_shift_analysis.py`, `10_timestamp_validation.py`):**
   - After an isolated single-hour spike to `768.0 m` on `2022-04-20 12:00`, the sustained step-change begins at **`2022-11-12 17:00:00`**:
     - **Pre-Nov 2022 (`n = 7,730`):** `median = 0.543 m` (`Q1 = 0.273`, `Q3 = 1.007`, `IQR = 0.734`).
     - **Post-Nov 2022 (`n = 21,998`):** `median = 539.020 m` (`Q1 = 538.809`, `Q3 = 539.369`, `IQR = 0.560`).
   - **Precision shift confirms instrumentation/reporting change:** `3-decimal` (`0.001 m`) readings drop from `65.6%` (`2021`) and `74.2%` (`2022`) to **`0` in `2023`**, **`0` in `2024`**, and **`1` in `2025`** (the lone `0.962 m` value on `2025-12-15`), while `2-decimal` (`0.01 m`) readings dominate `2023–2025`. Meanwhile, `522` rows (`median = 188.0 m`) appear as single-hour telemetry glitches throughout `2021–2025`.

3. **Flatline Readings in `_006` (`09_flatline_analysis.py`):**
   - Out of `615,006` deduplicated non-conflict rows in `_006`:
     - `254,180` rows (`41.33%`) change hour-to-hour (`1 obs` runs).
     - `103,716` rows (`16.86%`) are short stable runs (`2–5 obs`, median duration `1.0h`).
     - `54,698` rows (`8.89%`) are moderate stable runs (`6–23 obs`, median duration `8.0h`).
     - `23,602` rows (`3.84%`) are suspicious prolonged constant runs (`24–167 obs`, `428` runs, median `49.5h`).
     - **`178,810` rows (`29.07%`)** are severe flatlines (`>= 168 obs`, `252` runs, median `671.0h`, max **`5,111.0h` / 4,935 obs** at `Mandamarri`, `188.531 m`, `2022-12-03` to `2023-07-04`).

4. **Timestamp & Measurement Validation (`10_timestamp_validation.py`):**
   - `0` unparseable timestamps, `0` out-of-order `SlNo` timestamps, `0` negative values, `0` zero values in either raw CSV.
   - `4,856` off-hour timestamps in `_006` (`59.09%` on-hour completeness across `[first_ts, last_ts]` station spans; `93.32%` of consecutive processed intervals equal `1.0h`).
   - `352` off-hour timestamps in `_007` (`73.92%` on-hour completeness; `93.62%` of consecutive processed intervals equal `1.0h`).

![Conflict Analysis](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/08_conflict_analysis.png)

![Poduttur Shift Analysis](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/09_poduttur_shift_analysis.png)

![Flatline Analysis](file:///c:/Users/ASUS/RescueNet-AI/reports/figures/water_level/10_flatline_analysis_006.png)

---

## 2. Cleaning Decisions & Rationale

Implemented reproducibly in [11_preprocessing.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/11_preprocessing.py) and verified in [12_preprocessing_validation.py](file:///c:/Users/ASUS/RescueNet-AI/ml/water_level/12_preprocessing_validation.py):

| Operation | Decision | Rationale |
|---|---|---|
| Raw CSV files | **Untouched (read-only)** | Preserves original provenance. |
| `_006` & `_007` separation | **Kept separate** ([rwl_006_processed.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_006_processed.csv), [rwl_007_processed.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_007_processed.csv)) | Distinct basins (Godavari vs Krishna) and unresolved Poduttur Nov 2022 datum shift prevent blind merging. |
| Column & whitespace cleanup | Standardized names; stripped trailing spaces (`'Murreduvagu '`, `'Bichkunda '`, `'Pitlam '`) | Eliminates silent string-matching mismatches without changing station identities. |
| 100%-`'-'` columns | Converted `'-'` to `NaN` and dropped 100%-empty columns (`block`, `village`, `subtributary`, `sub_subtributary`; plus `local_river` in `_006`) | Zero information content. |
| Exact duplicates | Removed extra identical rows | Redundant export artifacts (`153,208` in `_006`; `11,367` in `_007`). |
| Conflicting `(station, ts)` | **Excluded from processed files & archived in audit CSVs** | Zero metadata difference to identify the true reading; averaging `0.329` and `952.329` manufactures invalid values. |
| Missing `NaN` water levels | **Excluded from processed non-null series & archived in audit CSVs; NEVER zero-filled** | Zero does not occur in either dataset; missing hours reflect outages/gaps, not `0.0 m`. |
| `> 10,000 m` values | **Excluded (`2` rows at `7,428,462,000.0 m`) & archived in audit CSV** | Physically impossible 10-digit telemetry corruption. |
| Stable runs (`2–23 obs`), prolonged flatlines (`>= 24h`), `< 5m` regimes, `1h` jumps `> 10m`, extreme `<= 10,000m`, off-hour timestamps | **Preserved with explicit boolean flags** | Prevents silent data loss; distinguishes legitimate short stability from `>= 24h` freezes (`flag_flatline_ge_24h`, `flag_flatline_ge_168h`) and datum shifts (`flag_lt_5m_regime`, `value_regime_band`). |

---

## 3. Assumptions

1. **Exact duplicate assumption:** Two rows with identical station, timestamp, coordinates, metadata, and `water_level_m` represent duplicate logging of one observation.
2. **`> 10,000 m` corruption assumption:** `7,428,462,000.0 m` (`7.43 million km`) is physically impossible as a river water level in Telangana and represents numeric corruption.
3. **Short-term stability vs. sensor freeze:** Consecutive identical readings for `2–23` observations are treated as plausible stable pools (`flag_flatline_ge_24h = False`), whereas `>= 24` consecutive identical readings (`>= 1 day`) and `>= 168` (`>= 1 week`) are flagged as suspicious sensor freezes requiring masking before target generation.
4. **No datum offset assumption:** We explicitly **do NOT assume** any fixed offset (e.g., `+294 m` or `+538 m`) to convert `< 20 m` readings to `~539 m` or vice versa.

---

## 4. Records Excluded & Preserved Audit Files

| Accounting Stage | Dataset `_006` | Dataset `_007` | Audit / Output Location |
|---|---:|---:|---|
| **Original raw rows** | **897,783** | **42,184** | Raw CSVs (unchanged) |
| Exact duplicates removed | `-153,208` | `-11,367` | Verified identical extra rows |
| Conflicting `(station, ts)` excluded | `-129,406` | `-1,058` | [rwl_006_conflicts_audit.csv](file:///c:/Users/ASUS/RescueNet-AI/data/interim/water_level/audit/rwl_006_conflicts_audit.csv), [rwl_007_conflicts_audit.csv](file:///c:/Users/ASUS/RescueNet-AI/data/interim/water_level/audit/rwl_007_conflicts_audit.csv) |
| Missing `NaN` water levels excluded | `-161` | `-31` | [rwl_006_missing_wl_audit.csv](file:///c:/Users/ASUS/RescueNet-AI/data/interim/water_level/audit/rwl_006_missing_wl_audit.csv), [rwl_007_missing_wl_audit.csv](file:///c:/Users/ASUS/RescueNet-AI/data/interim/water_level/audit/rwl_007_missing_wl_audit.csv) |
| Corrupt `> 10,000 m` excluded | `-2` | `0` | [rwl_006_corrupted_gt10000m_audit.csv](file:///c:/Users/ASUS/RescueNet-AI/data/interim/water_level/audit/rwl_006_corrupted_gt10000m_audit.csv) |
| **Final processed rows** | **615,006 (68.50%)** | **29,728 (70.47%)** | [rwl_006_processed.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_006_processed.csv), [rwl_007_processed.csv](file:///c:/Users/ASUS/RescueNet-AI/data/processed/water_level/rwl_007_processed.csv) |

### Before vs. After Statistical Summary ([12_final_validation.json](file:///c:/Users/ASUS/RescueNet-AI/reports/water_level/12_final_validation.json))

| Metric | `_006` Before | `_006` After | `_007` Before | `_007` After |
|---|---:|---:|---:|---:|
| Rows (`non-null WL`) | 897,783 (`897,210`) | **615,006** (`0` NaN) | 42,184 (`42,139`) | **29,728** (`0` NaN) |
| Unique Stations | 26 | **26** (`11` districts) | 1 (`Poduttur`) | **1** (`RANGA REDDY`) |
| Date Range | `2021-01-02 23:00` → `2025-12-31 23:00` | `2021-01-05 07:00` → `2025-12-31 23:00` | `2021-01-19 10:00` → `2025-12-15 21:00` | `2021-06-04 01:00` → `2025-12-15 21:00` |
| Exact `1h` Intervals | 95.56% (unique ts) | **93.32%** | 94.58% (unique ts) | **93.62%** |
| Min / Q25 / Median | `0.001 / 68.094 / 130.389` | `0.001 / 6.158 / 127.559` | `0.007 / 309.539 / 538.950` | `0.007 / 5.800 / 538.929` |
| Mean / Q75 / Max | `16,716.48 / 226.41 / 7.428e9` | `144.715 / 225.690 / 1,020.315` | `408.475 / 539.250 / 1,017.789` | `388.667 / 539.260 / 922.929` |
| Std Dev | 11,090,895.16 | **132.992** | 228.238 | **239.445** |

---

## 5. Unresolved Measurement Issues & Limitations

1. **Poduttur (`_007`) Datum Incompatibility Across Time:** The `2021-06`–`2022-11-12` (`~0.54 m`, 3 decimals) and `2022-11-12`–`2025-10` (`~539.0 m`, 2 decimals) segments cannot be reconciled without official gauge zero-elevation logs, and neither matches `MeanSeaLevel = 294.0`. Single-hour `188.0 m` glitches (`522` Mid-band rows) also remain flagged.
2. **Mixed `< 5 m` vs. Elevation-Scale Readings in `_006`:** `143,920` processed rows (`23.40%`) fall `< 5.0 m` while station medians sit near `64–512 m`; `4` stations (`Asifabad`, `Palwai Purushotham Rao Project`, `Nagulapeta`, `Yousufnagar`) have medians `95–382 m` below their listed `MeanSeaLevel`.
3. **`950–1,050 m` & `> 10 m/hr` Jumps:** `25` rows in `950–1,050 m`, `4` rows `> 1,000 m`, and `4,225` 1-hour jumps `> 10 m` remain in `_006` (flagged, not dropped).
4. **Prolonged Sensor Freezes:** `202,412` rows (`32.91%`) in `_006` and `2,903` rows (`9.77%`) in `_007` are flagged as `>= 24h` flatlines (`is_clean_regime_candidate` marks the `408,510` `_006` and `26,714` `_007` rows free of flatlines, 1h jumps `> 10m`, and `>= 950m` bands).
5. **No Danger Thresholds or Flood Labels:** Modeling flood risk requires official warning/danger stage levels and historical flood labels not present in these files.

---

## 6. Suitability for Time-Series Modeling

- **Dataset `_006` (Godavari, 26 stations):** **Conditionally suitable** for per-station hourly water-level forecasting (`408,510` rows pass `is_clean_regime_candidate`, `93.32%` exact `1h` intervals), **provided** models filter/mask `flag_flatline_ge_24h`, isolate `< 5 m` vs elevation-scale regimes per station (`flag_lt_5m_regime`), and prioritize high-continuity stations (`Wyra`, `Tallapaya Pogallapalli`, `Boggulavagu Project`, `Mathadivagu Projecct`). Stations with `> 50%` flatlines (e.g., `Mandamarri`, `Mallaruvagu Gourarapuvagu`, `Sri Komaram Bheem Project`) are unsuitable without sensor-log repair.
- **Dataset `_007` (Poduttur, Krishna/Musi):** **Suitable ONLY when segmented by regime** — specifically the post-shift `2022-11-12` to `2025-10` continuous `~539 m` period (`flag_post_nov2022_period == True` & `value_regime_band == "high_gt450m"`, excluding `188.0 m` glitches and `>= 24h` flatlines), or the pre-shift `2021–2022` `~0.5 m` segment separately. It must **not** be modeled as a single continuous unadjusted series across `2021–2025`.
