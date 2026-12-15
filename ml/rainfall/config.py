"""Shared configuration and path definitions for the Telangana rainfall ML pipeline."""

from pathlib import Path

# Project root: c:\Users\ASUS\RescueNet-AI
PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_RAINFALL_PATH = (
    PROJECT_ROOT / "data" / "raw" / "rainfall" / "rainfall_tel_hr_telangana_sw_ts_2021_2025.csv"
)
RAW_WATER_LEVELS_006_PATH = (
    PROJECT_ROOT / "data" / "raw" / "water_levels" / "rwl_tel_hr_telangana_sw_006_2021_2025.csv"
)
RAW_WATER_LEVELS_007_PATH = (
    PROJECT_ROOT / "data" / "raw" / "water_levels" / "rwl_tel_hr_telangana_sw_007_2021_2025.csv"
)
RAW_DISCHARGE_PATH = (
    PROJECT_ROOT / "data" / "raw" / "discharge" / "river_discharge_manual_daily_telangana_sw_ts_2001_2025.csv"
)

INTERIM_DIR = PROJECT_ROOT / "data" / "interim"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "ml" / "models" / "rainfall"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
METRICS_DIR = REPORTS_DIR / "metrics"

# Ensure output directories exist (never modify RAW paths)
for _dir in (INTERIM_DIR, PROCESSED_DIR, MODELS_DIR, REPORTS_DIR, FIGURES_DIR, METRICS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

TIMESTAMP_COL_RAW = "Data Acquisition Time"
VALUE_COL_RAW = "Telemetry Hourly Rainfall (mm)"
TIMESTAMP_FORMAT = "%d-%m-%Y %H:%M"

# Standardized column mapping used from Phase 3 onward
STANDARD_COLUMN_MAP = {
    "SlNo": "sl_no",
    "Station": "station",
    "Agency": "agency",
    "State LGD Code": "state_lgd_code",
    "State": "state",
    "District LGD Code": "district_lgd_code",
    "District": "district",
    "Tehsil": "tehsil",
    "Block": "block",
    "Village": "village",
    "River": "river",
    "Basin": "basin",
    "Tributary": "tributary",
    "Subtributary": "subtributary",
    "SubSubtributary": "sub_subtributary",
    "Local River": "local_river",
    "Latitude": "latitude",
    "Longitude": "longitude",
    "Data Acquisition Time": "timestamp_raw",
    "Telemetry Hourly Rainfall (mm)": "rainfall_mm",
}

TARGET_COL = "Target_Next_Hour_Rainfall"
RANDOM_SEED = 42
