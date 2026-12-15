"""Configuration for Dataset 5: IMD Historical Gridded Rainfall."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_IMD_DIR = PROJECT_ROOT / "data" / "raw" / "imd_rainfall"
PROCESSED_IMD_DIR = PROJECT_ROOT / "data" / "processed" / "imd_rainfall"
MODELS_IMD_DIR = PROJECT_ROOT / "ml" / "models" / "imd_rainfall"
REPORTS_IMD_DIR = PROJECT_ROOT / "reports" / "imd_rainfall"

for _d in (RAW_IMD_DIR, PROCESSED_IMD_DIR, MODELS_IMD_DIR, REPORTS_IMD_DIR):
    _d.mkdir(parents=True, exist_ok=True)
