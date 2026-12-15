# RescueNet-AI — Telangana Flood Monitoring & Hydrological Analysis Platform

RescueNet-AI is an open-source Telangana flood-monitoring and environmental analysis platform combining a React/TypeScript/Three.js frontend, a FastAPI backend, hydrological ML benchmark pipelines, official CWC/IMD reference thresholds, and GIS boundary validation.

> **Scientific & Safety Scope Notice:**
> RescueNet-AI provides **experimental hydrological forecasting benchmarks and historical environmental summaries only**. It does **not** issue official flood warnings or predict verified flood events (`genuine_flood_risk_prediction` is intentionally marked `NOT READY` in `ml/models/ml_registry.json` due to absent dated flood-occurrence labels and zero overlap between telemetry gauges and calibrated CWC danger-level stations). For live alerts, rely on official IMD, CWC, NDMA SACHET, and Telangana SDMA advisories.

---

## Key Components

1. **Interactive Web Application (`frontend/`)**
   - **Home:** Interactive 3D Telangana map (`Three.js` / `@react-three/fiber`), section-based platform overview, and accessible navigation.
   - **Enter Location (`/map`):** Cascading District → Mandal → Place/Village selector with 3D watershed visualization.
   - **Dashboard (`/dashboard`):** Displays flood-risk availability status, rainfall trends, river water levels, and archived river-discharge context with explicit disclaimers and timestamps.
   - **AI Assistant (`/assistant`):** Grounded location-aware Q&A interface with deterministic fallback when no external LLM key is configured.
2. **FastAPI REST Backend (`backend/`)**
   - `GET /api/health` — Backend liveness check.
   - `POST /api/location/analyze` — Location district lookup, nearest stations, NDEM historical proximity, IMD district rainfall readiness, CWC reference thresholds, and honest flood-risk availability status.
3. **Machine Learning & GIS Pipelines (`ml/`)**
   - `ml/rainfall/` (`01`–`08`): Hourly telemetry rainfall forecasting (`HistGradientBoosting_Tuned`, persistence-benchmarked).
   - `ml/water_level/` (`01`–`21`): River water-level pipelines for Godavari `_006` (26 stations, `ExtraTrees` delta) and Krishna `_007` (Poduttur Post-Nov-2022 delta).
   - `ml/river_discharge/` (`01`–`09`): Historical 2003–2008 `BAYYARAM` benchmark (`NOT READY` for modern serving).
   - `ml/imd_rainfall/` (`01`–`05`): IMD `0.25°` daily gridded rainfall clipping & next-day district-mean forecasting (`ExtraTrees_Tuned`).
   - `ml/flood_inundation/` (`00`–`03`): 33-district WGS84 boundary verification and pure-Python NDEM polygon spatial lookup.
   - `ml/thresholds/`: Official IMD 24h rainfall categories & 9 Telangana CWC station Warning/Danger/HFL registry builder.

---

## Repository Structure

```text
RescueNet-AI/
├── backend/                  # FastAPI server & ml_services REST integration
├── data/                     # Local datasets (restricted/unclear raw & derived files gitignored)
│   └── raw/boundaries/       # Open-source district boundary files + LGD DATA_LICENSE.md
├── frontend/                 # React + Vite + TypeScript + Tailwind + Three.js + Recharts UI
├── ml/                       # Preprocessing, training, evaluation, prediction & active final models
│   └── models/               # ml_registry.json, thresholds_registry.json & active model artifacts
├── reports/                  # Audit reports, metrics JSON/CSVs, and EDA diagnostic plots
├── tests/                    # Python pytest verification suite
├── DATA_LICENSE.md           # Separation of MIT software licence vs third-party data terms
├── DATA_SOURCES.md           # Full dataset provenance, URLs, licences & attribution table
└── requirements.txt          # Python backend & ML dependencies
```

---

## Installation & Setup

### Prerequisites
- **Python:** 3.10+ (tested on Python 3.13 / pandas 3.0.6 / scikit-learn 1.9.1)
- **Node.js:** 18+ and `npm`

### 1. Clone the Repository
```bash
git clone https://github.com/manaswinialakunta08/RescueNet-AI.git
cd RescueNet-AI
```

### 2. Python Backend & ML Setup
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

Start the FastAPI backend:
```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
cp .env.example .env
npm install
npm run dev -- --port 5173 --host
```
Open `http://localhost:5173` in your browser.

---

## External Datasets & Reproducibility

Due to third-party licensing terms, attribution uncertainty, and GitHub storage/LFS limits, restricted or unverified third-party datasets (IMD `RF25` NetCDF grids, NRSC/ISRO NDEM flood shapefiles and polygons, Telangana SW telemetry/discharge CSVs, unverified LGD village dumps, and raw IMD/CWC SOP PDFs) are **excluded from this GitHub repository**.

To enable full backend data endpoints and re-run the ML training pipelines locally:

1. Review [`DATA_SOURCES.md`](DATA_SOURCES.md) and [`DATA_LICENSE.md`](DATA_LICENSE.md) for original download portals and terms of use.
2. Obtain the source files from their official custodians and place them at the expected local paths:
   - **IMD Gridded Rainfall (`0.25°` NetCDF):** Download from `https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html` → `data/raw/imd_rainfall/RF25_ind<YEAR>_rfp25.nc`, then run `ml/imd_rainfall/01`–`04`.
   - **Telangana SW Telemetry & Discharge CSVs:** Obtain via NWIC National Water Data Portal (`https://nwdp.nwic.gov.in/`) → `data/raw/rainfall/`, `data/raw/water_levels/`, `data/raw/river_discharge/`, then run `ml/rainfall/01`–`07`, `ml/water_level/01`–`19`, and `ml/river_discharge/01`–`08`.
   - **NDEM 1998–2022 Flood Inundation Shapefile:** Obtain authorized access via NRSC/Bhuvan (`https://bhuvan.nrsc.gov.in/` / `https://ndem.nrsc.gov.in/`) → `data/raw/flood_inundation/`, then run `ml/flood_inundation/01`–`03`.
   - **LGD Telangana Administrative Directory:** Verify upstream terms at `https://github.com/mchittineni/india-village-finder` / `https://lgdirectory.gov.in/` → `data/raw/boundaries/lgd_telangana/` (see `data/raw/boundaries/lgd_telangana/DATA_LICENSE.md`).
   - **Telangana 33-District Boundaries:** Obtain `data/Telangana.geojson` from `https://github.com/gpavanb1/Telangana-Visualisation` (verify upstream ISB licensing terms) → `data/raw/boundaries/gpavanb1_telangana.geojson`, then run `python ml/flood_inundation/00_validate_telangana_boundaries.py` to generate `data/raw/boundaries/telangana_districts.geojson`.
   - **IMD & CWC SOP PDFs:** Official reference documents from `https://imdpune.gov.in/` and `https://cwc.gov.in/` → `data/raw/thresholds/`, then run `python ml/thresholds/extract_official_thresholds.py`.
3. Generate the derived frontend JSON/GeoJSON data bundles locally:
   ```bash
   python ml/integration/02_build_frontend_public_data.py
   ```
   *(Skips gracefully for any optional external source not yet downloaded.)*

> **Fresh-Clone / Offline Behavior:** When external backend datasets have not been downloaded locally, `POST /api/location/analyze` returns `HTTP 503` with a structured JSON payload (`error_code: "EXTERNAL_DATASETS_MISSING"`, `missing_datasets`, and `available_without_datasets`), and the React frontend degrades gracefully with explicit setup guidance rather than crashing or fabricating predictions.

---

## Running Verification Tests

```bash
# Python backend & ML pipeline suite (dataset-dependent parity tests auto-skip when excluded CSVs are absent)
python -m pytest -v

# Frontend production build, Vitest unit suite & strict ESLint check
cd frontend
npm run build
npm test
npm run lint
```

---

## Licence

- **Original Software:** Licensed under the **MIT License** (see [`LICENSE`](LICENSE)).
- **Datasets & Third-Party Content:** Excluded from the MIT License. See [`DATA_LICENSE.md`](DATA_LICENSE.md) and [`DATA_SOURCES.md`](DATA_SOURCES.md).
