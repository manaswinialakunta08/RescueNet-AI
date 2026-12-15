"""Shared configuration and path definitions for Telangana River Discharge ML pipeline."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DISCHARGE_PATH = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "river_discharge"
    / "river_discharge_manual_daily_telangana_sw_ts_2001_2025.csv"
)

INTERIM_RD_DIR = PROJECT_ROOT / "data" / "interim" / "river_discharge"
PROCESSED_RD_DIR = PROJECT_ROOT / "data" / "processed" / "river_discharge"
MODELS_RD_DIR = PROJECT_ROOT / "ml" / "models" / "river_discharge"
REPORTS_RD_DIR = PROJECT_ROOT / "reports" / "river_discharge"
FIGURES_RD_DIR = REPORTS_RD_DIR / "figures"

for _d in (INTERIM_RD_DIR, PROCESSED_RD_DIR, MODELS_RD_DIR, REPORTS_RD_DIR, FIGURES_RD_DIR):
    _d.mkdir(parents=True, exist_ok=True)

TIMESTAMP_COL_RAW = "Data Acquisition Time"
VALUE_COL_RAW = "Manual Daily River Water Discharge (m3/sec)"
TIMESTAMP_FORMAT = "%d-%m-%Y %H:%M"
DISCHARGE_UNIT = "m3/sec"

STANDARD_RD_COLUMN_MAP = {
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
    "Manual Daily River Water Discharge (m3/sec)": "discharge_m3_s",
}

TARGET_COL = "Target_Next_Day_Discharge_m3_s"
TARGET_DELTA_COL = "Target_Next_Day_Delta_Discharge_m3_s"
RANDOM_SEED = 42
