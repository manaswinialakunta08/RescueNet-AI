# RescueNet-AI — Data Licensing Policy

## 1. Software vs. Data Separation

The **RescueNet-AI** repository contains both original software and references/configurations for third-party environmental and administrative datasets:

1. **Software Code (`MIT License`):**
   - Original Python backend (`backend/`), machine learning pipelines (`ml/`), test suites (`tests/`, `frontend/src/test/`), and React/TypeScript frontend (`frontend/src/`) authored for RescueNet-AI are licensed under the **MIT License** (see the repository `LICENSE`), subject to the licences of third-party open-source packages listed in `requirements.txt` and `frontend/package.json`.
2. **Third-Party Datasets (`NOT Covered by MIT`):**
   - **No blanket MIT, GODL-India, or CC0 licence applies to datasets used by RescueNet-AI.**
   - Permission to download a dataset from a government or academic website does **not** imply permission to redistribute raw or derived copies on GitHub.

## 2. Specific Dataset Licence Rules

- **IMD Daily Gridded Rainfall (`RF25`, `imdpune.gov.in`):** Not licensed for public third-party redistribution. Raw `.nc` files and derived gridded extracts are excluded from this repository. Users must download directly from IMD Pune and cite **Pai et al. (2014), *MAUSAM* 65(1):1–18**.
- **NRSC / ISRO NDEM Flood Inundation (1998–2022):** Subject to NRSC/Bhuvan terms forbidding third-party redistribution of polygons, coordinates, or derivatives. Raw shapefiles and derived polygon extracts are excluded.
- **Telangana SW Telemetry & Discharge (`NWIC`):** Licence status of exported CSVs is marked **UNKNOWN** in-repo pending explicit GODL-India / producer verification; raw and derived CSVs are excluded.
- **IMD & CWC Official Threshold SOP PDFs:** Official government publications; raw PDFs are excluded, while factual station thresholds and rainfall tiers are cited in `ml/models/thresholds_registry.json`.
- **Telangana District & Village Boundaries (`gpavanb1`, `gggodhwani`, `ramSeraph`, `lgd_telangana`):** Upstream licences for `gpavanb1` (no standalone `LICENSE` file; unverified ISB README claim), `gggodhwani` (MIT software `LICENSE` without verified Govt. of Telangana Tank Information System redistribution grant), `ramSeraph` (verbatim `1,237`-byte `LICENSE` not retrieved; metadata only in repo), and `lgd_telangana` (no verified local GODL-India proof) remain **unverified** for public data redistribution. Do not classify these geometry/CSV files as MIT or CC0 without verifiable upstream licence coverage.

## 3. Preserved Local Directory Notice

See [`data/raw/boundaries/lgd_telangana/DATA_LICENSE.md`](data/raw/boundaries/lgd_telangana/DATA_LICENSE.md) for the specific restriction notice preserved for that directory. For the full file-by-file inventory, URLs, and attribution requirements, see [`DATA_SOURCES.md`](DATA_SOURCES.md).
