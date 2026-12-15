# RescueNet-AI — Dataset 5: IMD Historical Gridded Rainfall Status Report

> **Check Script & JSON Status:** [`01_imd_dataset_check.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/imd_rainfall/01_imd_dataset_check.py), [`01_imd_status.json`](file:///c:/Users/ASUS/RescueNet-AI/reports/imd_rainfall/01_imd_status.json)
> **Pipeline Status:** **`NOT READY`** (`NOT_READY_BLOCKED_MISSING_RAW_DATA`)

---

## 1. Inspection Finding

Scanning the entire [`data/raw/`](file:///c:/Users/ASUS/RescueNet-AI/data/raw/) tree confirmed **`0` IMD historical gridded rainfall files** (`.nc`, `.nc4`, `.grd`, `.ctl`, `.tif`, or IMD CSV extracts) exist in `C:\Users\ASUS\RescueNet-AI`. Additionally, `xarray` and `netCDF4` are not installed in the current Python environment.

---

## 2. Scientific Rule & Blocker

Per strict project rules (*never fabricate missing data or substitute unverified synthetic grids*), EDA, spatial/temporal feature engineering, baseline comparisons, and forecasting models **cannot** be run for Dataset 5 until official IMD daily gridded rainfall files (e.g., `0.25° x 0.25°` NetCDF `.nc` or `.grd`) are placed inside `data/raw/imd_rainfall/`.

---

## 3. Ready Ingestion Contract (Once Raw IMD Data Is Supplied)

1. Place official IMD gridded NetCDF (`.nc`) or binary grid (`.grd`) files in [`data/raw/imd_rainfall/`](file:///c:/Users/ASUS/RescueNet-AI/data/raw/imd_rainfall/).
2. Install open-source NetCDF reader (`xarray` + `netCDF4` or `scipy.io.netcdf_file`).
3. Verify coordinate grid (`lat/lon` WGS84 bounds covering Telangana), missing-data sentinel values (e.g., `-99.9` or `-999.0`), units (`mm/day`), and exact date range (`YYYY-MM-DD`).
4. Run `01_imd_dataset_check.py` followed by EDA, station/district spatial aggregation, chronological train/val/test splitting, and persistence/climatology baseline evaluation before exposing any IMD ML output.
