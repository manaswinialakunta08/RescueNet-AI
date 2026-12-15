# RescueNet-AI — Official IMD & CWC Threshold Registry Report

> **Verified Registry JSON:** [`thresholds_registry.json`](file:///c:/Users/ASUS/RescueNet-AI/ml/models/thresholds_registry.json)
> **CSVs:** [`cwc_telangana_thresholds.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/thresholds/cwc_telangana_thresholds.csv), [`imd_rainfall_categories.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/thresholds/imd_rainfall_categories.csv)
> **Parser & Audit Script:** [`extract_official_thresholds.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/thresholds/extract_official_thresholds.py)

---

## 1. IMD Official 24-Hour Heavy Rainfall Categories

Verified directly from downloaded IMD SOP PDF ([`imd_forecasting_sop.pdf`](file:///c:/Users/ASUS/RescueNet-AI/data/raw/thresholds/imd_forecasting_sop.pdf), Table 1.5 & Table 12.12 — 24-hour accumulated rainfall ending at **0300 UTC / 08:30 IST**):

| Category | 24h Rainfall Range (`mm`) | Approximate Percentile Band | Verification Status |
|---|---|---|---|
| **No Rain** | `0.0` | Dry | VERIFIED_DIRECT_FROM_PDF |
| **Very Light Rainfall** | `0.1 – 2.4` | Trace – 2.4 mm | VERIFIED_DIRECT_FROM_PDF |
| **Light Rainfall** | `2.5 – 15.5` | Up to 65th | VERIFIED_DIRECT_FROM_PDF |
| **Moderate Rainfall** | `15.6 – 64.4` | 65th – 95th | VERIFIED_DIRECT_FROM_PDF |
| **Heavy Rainfall** | **`64.5 – 115.5`** | 95th – 99th | VERIFIED_DIRECT_FROM_PDF |
| **Very Heavy Rainfall** | **`115.6 – 204.4`** | 99.0th – 99.9th | VERIFIED_DIRECT_FROM_PDF |
| **Extremely Heavy Rainfall** | **`>= 204.5`** | > 99.9th | VERIFIED_DIRECT_FROM_PDF |

*Scientific Guard:* High IMD rainfall categories classify **meteorological rainfall intensity**, NOT guaranteed river flooding (flooding also depends on antecedent soil moisture, basin area, topography, and reservoir operations).

---

## 2. CWC Flood Forecasting SOP (April 2025) — Verified Telangana Stations

Verified directly from downloaded CWC Flood Forecasting SOP ([`cwc_sopapril2025.pdf`](file:///c:/Users/ASUS/RescueNet-AI/data/raw/thresholds/cwc_sopapril2025.pdf), document date `2025-04`, Streams `22` & `62`):

| Station Name | River | District | CWC Network Role | Warning Level (m) | Danger Level (m) | Highest Flood Level (HFL, m) | HFL Date | Verification Status |
|---|---|---|---|---:|---:|---:|---|---|
| **Kaleswaram** | Godavari | Jayashankar Bhupalpally | Level Forecasting (#139) | **103.50** | **104.75** | 108.19 | 2022-07-15 | VERIFIED_DIRECT_FROM_PDF |
| **Eturunagaram** | Godavari | Mulugu | Level Forecasting (#140) | **73.33** | **75.83** | 77.66 | 1990-08-24 | VERIFIED_DIRECT_FROM_PDF |
| **Dummagudem (Dummugudem)** | Godavari | Bhadradri Kothagudem | Level Forecasting (#141) | **53.00** | **55.00** | 60.25 | 1986-08-15 | VERIFIED_DIRECT_FROM_PDF |
| **Bhadrachalam** | Godavari | Bhadradri Kothagudem | Level Forecasting (#142) | **45.72** | **48.77** | 55.66 | 1986-08-16 | VERIFIED_DIRECT_FROM_PDF |
| **Sirpur Town** | Wardha | Kumuram Bheem Asifabad | Level Forecasting (#143) | **159.95** | **160.95** | 162.74 | 2023-07-29 | VERIFIED_DIRECT_FROM_PDF |
| **Perur** | Godavari | Mulugu | Observation Site (#974) | **78.15** | **81.15** | 87.42 | 2006-08-15 | VERIFIED_DIRECT_FROM_PDF |
| **Mancherial** | Godavari | Mancherial (listed Adilabad) | Observation Site (#977) | **133.316** | **134.816** | 139.136 | 2022-07-14 | VERIFIED_DIRECT_FROM_PDF |
| **K. Agraharam** | Krishna | Jogulamba Gadwal | Observation Site (#981) | **281.00** | **282.00** | 285.30 | 2009-10-02 | VERIFIED_DIRECT_FROM_PDF |
| **Dameracherla** | Musi | Nalgonda | Observation Site (#983) | — | **62.40** | 62.50 | 2009-10-05 | VERIFIED_DIRECT_FROM_PDF |

*Note:* All 5 initial CWC level-forecasting stations (`Bhadrachalam`, `Dummugudem`, `Eturunagaram`, `Kaleswaram`, `Sirpur Town`) match `sopapril2025.pdf` identically, and 4 additional Telangana CWC observation sites were verified.

---

## 3. Overlap Assessment with RescueNet-AI Telemetry Stations

- **Direct Station Name Overlap with `rwl_006` (26 tributary stations) or `rwl_007` (`Poduttur`):** **`0` stations (`[]`)**.
- **Critical Architectural Rule:** Because CWC warning/danger marks are strictly calibrated to each gauge's local river cross-section and zero-gauge datum on main-stem Godavari/Wardha/Krishna/Musi sites, **none of the CWC thresholds may be applied to `rwl_006` or `rwl_007` tributary gauges.**
