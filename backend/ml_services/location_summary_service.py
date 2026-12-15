"""Unified Location Lookup Service for Telangana Flood Monitoring Frontend."""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from backend.ml_services.flood_inundation_service import lookup_flood_inundation_history
from backend.ml_services.flood_risk_service import get_flood_risk_status
from backend.ml_services.imd_service import get_imd_rainfall_status
from backend.ml_services.schemas import LocationQueryRequest
from backend.ml_services.thresholds_service import get_official_thresholds_summary
from ml.common.validation import haversine_km, validate_lat_lon
from ml.flood_inundation.spatial_lookup import lookup_district_for_point

REQUIRED_RUNTIME_DATASETS: tuple[dict[str, str], ...] = (
    {
        "dataset": "Telangana SW Rainfall Telemetry (processed)",
        "path": "data/processed/rainfall_modeling_base.csv",
        "source_url": "https://nwdp.nwic.gov.in/",
        "setup_script": "python ml/rainfall/04_preprocessing.py",
    },
    {
        "dataset": "Telangana SW River Water Level _006 (processed)",
        "path": "data/processed/water_level/rwl_006_processed.csv",
        "source_url": "https://nwdp.nwic.gov.in/",
        "setup_script": "python ml/water_level/11_preprocessing.py",
    },
    {
        "dataset": "Telangana SW River Water Level _007 (processed)",
        "path": "data/processed/water_level/rwl_007_processed.csv",
        "source_url": "https://nwdp.nwic.gov.in/",
        "setup_script": "python ml/water_level/11_preprocessing.py",
    },
    {
        "dataset": "Telangana SW Manual Daily River Discharge (cleaned)",
        "path": "data/processed/river_discharge/river_discharge_cleaned.csv",
        "source_url": "https://nwdp.nwic.gov.in/",
        "setup_script": "python ml/river_discharge/02_preprocessing.py",
    },
    {
        "dataset": "Telangana 33-District Boundary GeoJSON",
        "path": "data/raw/boundaries/telangana_districts.geojson",
        "source_url": "https://github.com/gpavanb1/Telangana-Visualisation",
        "setup_script": "python ml/flood_inundation/00_validate_telangana_boundaries.py",
    },
    {
        "dataset": "NDEM Telangana Flood Inundation CSV (1998-2022)",
        "path": "data/processed/flood_inundation/ndem_telangana_verified_districts.csv",
        "source_url": "https://bhuvan.nrsc.gov.in/",
        "setup_script": "python ml/flood_inundation/03_exact_district_clip_and_summary.py",
    },
    {
        "dataset": "NDEM Telangana Flood Inundation GeoJSON (1998-2022)",
        "path": "data/processed/flood_inundation/ndem_telangana_verified_districts.geojson",
        "source_url": "https://bhuvan.nrsc.gov.in/",
        "setup_script": "python ml/flood_inundation/03_exact_district_clip_and_summary.py",
    },
)


class MissingExternalDatasetsError(FileNotFoundError):
    """Raised when excluded local/external datasets have not been installed yet."""

    def __init__(self, missing_datasets: list[dict[str, str]]) -> None:
        self.missing_datasets = missing_datasets
        paths = ", ".join(item["path"] for item in missing_datasets)
        super().__init__(f"Missing external datasets: {paths}")


def get_missing_runtime_datasets() -> list[dict[str, str]]:
    """Return repo-relative metadata for required runtime datasets missing on disk."""
    return [item for item in REQUIRED_RUNTIME_DATASETS if not (PROJECT_ROOT / item["path"]).is_file()]


@lru_cache(maxsize=1)
def _load_station_catalog() -> dict[str, pd.DataFrame]:
    rain = pd.read_csv(
        PROJECT_ROOT / "data" / "processed" / "rainfall_modeling_base.csv",
        usecols=["station", "district", "latitude", "longitude"],
    ).drop_duplicates().reset_index(drop=True)

    wl6 = pd.read_csv(
        PROJECT_ROOT / "data" / "processed" / "water_level" / "rwl_006_processed.csv",
        usecols=["station", "district", "latitude", "longitude"],
    ).drop_duplicates().assign(wl_dataset="006")
    wl7 = pd.read_csv(
        PROJECT_ROOT / "data" / "processed" / "water_level" / "rwl_007_processed.csv",
        usecols=["station", "district", "latitude", "longitude"],
    ).drop_duplicates().assign(wl_dataset="007")
    wl = pd.concat([wl6, wl7], ignore_index=True).reset_index(drop=True)

    rd = pd.read_csv(
        PROJECT_ROOT / "data" / "processed" / "river_discharge" / "river_discharge_cleaned.csv",
        usecols=["station", "district", "latitude", "longitude"],
    ).drop_duplicates().reset_index(drop=True)
    return {"rainfall": rain, "water_level": wl, "discharge": rd}


def _nearest_station(lat: float, lon: float, df: pd.DataFrame) -> dict:
    dists = haversine_km(lat, lon, df["latitude"].to_numpy(), df["longitude"].to_numpy())
    idx = int(np.argmin(dists))
    row = df.iloc[idx]
    out = {
        "station": str(row["station"]),
        "district": str(row["district"]),
        "latitude": float(row["latitude"]),
        "longitude": float(row["longitude"]),
        "distance_km": round(float(dists[idx]), 3),
    }
    if "wl_dataset" in row:
        out["wl_dataset"] = str(row["wl_dataset"])
    return out


def get_telangana_location_ml_summary(payload: LocationQueryRequest | dict) -> dict:
    """Return verified district, nearest stations, NDEM proximity, IMD context, CWC thresholds, & readiness."""
    req = payload if isinstance(payload, LocationQueryRequest) else LocationQueryRequest(**payload)
    _, coord_warnings = validate_lat_lon(req.latitude, req.longitude)
    missing = get_missing_runtime_datasets()
    if missing:
        raise MissingExternalDatasetsError(missing)
    cat = _load_station_catalog()

    dist_info = lookup_district_for_point(req.latitude, req.longitude)
    district_name = req.district or (dist_info["district"] if dist_info else None)

    nearest_rain = _nearest_station(req.latitude, req.longitude, cat["rainfall"])
    nearest_wl = _nearest_station(req.latitude, req.longitude, cat["water_level"])
    nearest_rd = _nearest_station(req.latitude, req.longitude, cat["discharge"])

    inundation = lookup_flood_inundation_history(
        {"latitude": req.latitude, "longitude": req.longitude, "radius_km": req.radius_km}
    )
    flood_risk = get_flood_risk_status()
    imd_status = get_imd_rainfall_status(district=district_name)
    thresholds = get_official_thresholds_summary(district=district_name)

    return {
        "query": {
            "latitude": req.latitude,
            "longitude": req.longitude,
            "radius_km": req.radius_km,
            "district": req.district,
            "mandal": req.mandal,
            "place_name": req.place_name,
        },
        "verified_administrative_district": dist_info,
        "warnings": coord_warnings,
        "nearest_monitoring_stations": {
            "rainfall_telemetry": {**nearest_rain, "component_status": "PARTIALLY READY"},
            "river_water_level": {**nearest_wl, "component_status": "PARTIALLY READY"},
            "river_discharge_2003_2008": {**nearest_rd, "component_status": "NOT READY (Historical 2003-2008 only)"},
        },
        "historical_flood_inundation": inundation,
        "imd_gridded_rainfall": imd_status,
        "official_thresholds": thresholds,
        "genuine_flood_risk": flood_risk,
    }
