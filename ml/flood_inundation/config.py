"""Configuration for Dataset 4: NDEM Historical Flood Inundation Spatial Processing."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_FLOOD_DIR = PROJECT_ROOT / "data" / "raw" / "flood_inundation"
RAW_NDEM_SHP = RAW_FLOOD_DIR / "NDEM_All_India_Flood_Innundation_1998_to_2022.shp" / "NDEM_All_India_Flood_Innundation_1998_to_2022.shp"
RAW_NDEM_EXTRACTED_SHP = RAW_FLOOD_DIR / "extracted" / "NDEM_All_India_Flood_Innundation_1998_to_2022.shp"
RAW_NDEM_DBF = RAW_FLOOD_DIR / "NDEM_All_India_Flood_Innundation_1998_to_2022.dbf"
RAW_NDEM_SHX = RAW_FLOOD_DIR / "NDEM_All_India_Flood_Innundation_1998_to_2022.shx"
RAW_NDEM_PRJ = RAW_FLOOD_DIR / "NDEM_All_India_Flood_Innundation_1998_to_2022.prj"

# Expected path for optional external Telangana district boundary polygon file
BOUNDARIES_DIR = PROJECT_ROOT / "data" / "raw" / "boundaries"
TELANGANA_DISTRICTS_PATH = BOUNDARIES_DIR / "telangana_districts.geojson"

INTERIM_FLOOD_DIR = PROJECT_ROOT / "data" / "interim" / "flood_inundation"
PROCESSED_FLOOD_DIR = PROJECT_ROOT / "data" / "processed" / "flood_inundation"
REPORTS_FLOOD_DIR = PROJECT_ROOT / "reports" / "flood_inundation"
FIGURES_FLOOD_DIR = REPORTS_FLOOD_DIR / "figures"

for _d in (INTERIM_FLOOD_DIR, PROCESSED_FLOOD_DIR, REPORTS_FLOOD_DIR, FIGURES_FLOOD_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Approximate geographic bounding box enclosing Telangana state (WGS84 degrees).
# Explicitly a COARSE bounding-box pre-filter ONLY — NOT an administrative clip.
TELANGANA_BBOX_WGS84 = {
    "lon_min": 77.20,
    "lat_min": 15.80,
    "lon_max": 81.85,
    "lat_max": 19.95,
}
