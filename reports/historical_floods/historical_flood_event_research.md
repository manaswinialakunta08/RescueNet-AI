# RescueNet-AI — Historical Flood-Event Source Investigation

> **Proposed Event Table Schema:** [`flood_events_schema.json`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/historical_floods/flood_events_schema.json)
> **Rule Enforced:** Zero historical flood rows have been fabricated, and **IMD heavy rainfall days (`>= 64.5 mm`) are NOT treated as flood events.**

---

## 1. Source Investigation Matrix

| Source | Historical Event Records? | Dates & Affected Locations? | Downloadable Format & Access Status | Suitability Assessment |
|---|---|---|---|---|
| **Telangana State Disaster Management (SDMA) / Revenue Dept** | Publishes monsoon circulars, damage/relief memorandums, and occasional press releases | Event-specific press dates & district names inside scattered PDFs/HTML | **NOT structured / NOT bulk downloadable** (requires manual document curation; no public CSV/API archive found) | Manual archival reference only; insufficient for bulk ML labeling |
| **NDMA Situation Reports (`ndmindia.nic.in`) & SACHET (`sachet.ndma.gov.in`)** | Situation Reports log daily state-wise disaster summaries during major monsoons; SACHET is a live alert feed | Situation Reports give daily dates & affected Telangana districts; SACHET alerts are real-time CAP advisories | Situation Reports are **PDF/HTML bulletins** (no clean structured CSV download); SACHET provides **no public multi-year historical bulk export** | Useful for manually verifying **major disaster dates** (`flood_occurrence_label = 1`), requires manual extraction |
| **CWC Flood Bulletins (`ffs.india-wris.gov.in` / India-WRIS)** | Daily monsoon forecasts, Above Normal / Severe / Extreme level exceedances, and HFL dates (e.g., `cwc_sopapril2025.pdf`) | Exact station-date records at CWC forecasting stations (`Bhadrachalam`, `Kaleswaram`, etc.) | **SOP PDF** downloaded cleanly (`cwc_sopapril2025.pdf`); **India-WRIS historical bulletin/level downloads** are mostly portal/session-based | **Best authoritative source** for dated **riverine flood exceedances** at CWC sites once site-level historical series are exported |
| **District Administration / Collectorate Reports** | District-level relief & inundation damage reports during severe events | Dated per district event | Scattered PDFs / portals; non-uniform formats across 33 districts | Secondary confirmation only |
| **Dartmouth Flood Observatory (DFO, Univ. of Colorado)** | **Yes — Global Satellite/News FloodArchive (`1985–present`)** | Start/End dates, Country/Area (`India`), centroid/polygon extent, severity/fatalities | Public archive under CC0, though direct probe to `https://floodobservatory.colorado.edu/temp/FloodArchive.txt` returned **`HTTP/1.1 404 Not Found`** on `2026-12-14` (portal URL changed/unavailable) | Useful supplementary reference for **large regional flood episodes** if portal mirror is retrieved manually, though coarse polygon resolution cannot verify sub-district/station flood boundaries alone |

---

## 2. Why Supervised Flood Classification Cannot Be Built Yet

1. **Positive-Only & Sparse Sources:** Even combining DFO (`large events`) with NDEM (`1998–2022` undated composite polygons) lacks localized daily station/district negative controls (`flood_occurrence_label = 0`) aligned across the `2021–2025` telemetry period.
2. **Station Mismatch with CWC Levels:** Our existing telemetry water-level gauges (`rwl_006` 26 tributary sites + `Poduttur`) do not match the 8 verified CWC warning/danger threshold gauges in `cwc_sopapril2025.pdf`.
3. **Rainfall Warning ≠ Flood Occurrence:** Days exceeding IMD `Heavy` (`64.5 mm`) or `Very Heavy` (`115.6 mm`) thresholds indicate meteorological hazard only—treating them as flood labels would introduce massive false-positive bias.
