"""Stage 3 (Dataset 5): IMD Historical Gridded Rainfall Inspection & Blocker Verification.

Scans `data/raw/` for IMD NetCDF (.nc), binary grid (.grd/.ctl), GeoTIFF, or CSV
extracts. Never fabricates gridded rainfall data when raw files are absent. Documents
the exact missing-dataset blocker and expected ingestion specification.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import PROJECT_ROOT, RAW_IMD_DIR, REPORTS_IMD_DIR


def check_imd_availability() -> dict:
    raw_root = PROJECT_ROOT / "data" / "raw"
    candidate_extensions = {".nc", ".nc4", ".grd", ".ctl", ".tif", ".tiff"}
    matched_files = []
    for p in raw_root.rglob("*"):
        if p.is_file():
            is_imd_named = "imd" in p.name.lower() or "imd" in str(p.parent).lower()
            if p.suffix.lower() in candidate_extensions or is_imd_named:
                matched_files.append(str(p))

    if not matched_files:
        status = {
            "status": "NOT_READY_BLOCKED_MISSING_RAW_DATA",
            "approved_for_application": False,
            "raw_files_found": [],
            "expected_raw_directory": str(RAW_IMD_DIR),
            "required_formats": [
                "IMD 0.25-deg x 0.25-deg daily gridded rainfall NetCDF (.nc) or binary (.grd/.ctl)",
                "Optional station/district-clipped daily CSV extract derived from verified IMD grids",
            ],
            "missing_dependencies_in_env": ["xarray", "netCDF4"],
            "blocker_explanation": (
                "No IMD historical gridded rainfall files (.nc, .grd, .csv) exist anywhere inside "
                f"{raw_root}. Processing, EDA, feature engineering, baseline evaluation, and model "
                "training cannot run without raw official IMD files. No synthetic data will be generated."
            ),
        }
    else:
        status = {
            "status": "RAW_FILES_DETECTED_PENDING_INGESTION",
            "approved_for_application": False,
            "raw_files_found": matched_files,
        }

    with open(REPORTS_IMD_DIR / "01_imd_status.json", "w", encoding="utf-8") as f:
        json.dump(status, f, indent=2)
    return status


def main() -> None:
    status = check_imd_availability()
    print("=== DATASET 5 (IMD GRIDDED RAINFALL) CHECK ===")
    print(json.dumps(status, indent=2))


if __name__ == "__main__":
    main()
