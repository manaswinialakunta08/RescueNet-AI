"""Shared configuration and path definitions for Telangana river water-level analysis."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_RWL_006_PATH = (
    PROJECT_ROOT / "data" / "raw" / "water_levels" / "rwl_tel_hr_telangana_sw_006_2021_2025.csv"
)
RAW_RWL_007_PATH = (
    PROJECT_ROOT / "data" / "raw" / "water_levels" / "rwl_tel_hr_telangana_sw_007_2021_2025.csv"
)
RAW_RAINFALL_PATH = (
    PROJECT_ROOT / "data" / "raw" / "rainfall" / "rainfall_tel_hr_telangana_sw_ts_2021_2025.csv"
)

INTERIM_WL_DIR = PROJECT_ROOT / "data" / "interim" / "water_level"
AUDIT_WL_DIR = INTERIM_WL_DIR / "audit"
PROCESSED_WL_DIR = PROJECT_ROOT / "data" / "processed" / "water_level"
MODELS_WL_DIR = PROJECT_ROOT / "ml" / "models" / "water_level"
MODELS_WL_006_DIR = MODELS_WL_DIR / "006"
MODELS_WL_007_DIR = MODELS_WL_DIR / "007"
REPORTS_DIR = PROJECT_ROOT / "reports"
REPORTS_WL_DIR = REPORTS_DIR / "water_level"
REPORTS_WL_MODELING_DIR = REPORTS_WL_DIR / "modeling"
FIGURES_WL_DIR = REPORTS_DIR / "figures" / "water_level"
METRICS_WL_DIR = REPORTS_DIR / "metrics" / "water_level"

for _d in (
    INTERIM_WL_DIR,
    AUDIT_WL_DIR,
    PROCESSED_WL_DIR,
    MODELS_WL_DIR,
    MODELS_WL_006_DIR,
    MODELS_WL_007_DIR,
    REPORTS_WL_DIR,
    REPORTS_WL_MODELING_DIR,
    FIGURES_WL_DIR,
    METRICS_WL_DIR,
):
    _d.mkdir(parents=True, exist_ok=True)

TIMESTAMP_COL_RAW = "Data Acquisition Time"
VALUE_COL_RAW = "River Water Level Telemetry Hourly (meter)"
TIMESTAMP_FORMAT = "%d-%m-%Y %H:%M"

STANDARD_WL_COLUMN_MAP = {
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
    "Is_DischargeDataAvailable": "is_discharge_data_available",
    "RL_of_zeroGauge": "rl_of_zero_gauge",
    "MeanSeaLevel": "mean_sea_level",
    "Data Acquisition Time": "timestamp_raw",
    "River Water Level Telemetry Hourly (meter)": "water_level_m",
}

DATASETS = {
    "006": RAW_RWL_006_PATH,
    "007": RAW_RWL_007_PATH,
}
