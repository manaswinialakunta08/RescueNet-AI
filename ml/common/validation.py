"""Shared validation & dynamic script-loading helpers across RescueNet-AI ML pipelines."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class MLValidationError(ValueError):
    """Raised when client inputs fail schema, physical, or regime validation."""


def load_module_from_path(module_name: str, file_path: Path) -> ModuleType:
    """Import a numbered Python pipeline module cleanly using its own directory config.py."""
    import sys

    if not file_path.exists():
        raise FileNotFoundError(f"Expected ML module not found: {file_path}")

    local_cfg = file_path.parent / "config.py"
    prev_cfg = sys.modules.get("config")
    try:
        if local_cfg.exists():
            cfg_spec = importlib.util.spec_from_file_location(f"{module_name}__config", local_cfg)
            if cfg_spec and cfg_spec.loader:
                cfg_mod = importlib.util.module_from_spec(cfg_spec)
                cfg_spec.loader.exec_module(cfg_mod)
                sys.modules["config"] = cfg_mod

        spec = importlib.util.spec_from_file_location(module_name, file_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not create module spec for {file_path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        if prev_cfg is not None:
            sys.modules["config"] = prev_cfg
        else:
            sys.modules.pop("config", None)


def validate_lat_lon(latitude: float, longitude: float) -> tuple[bool, list[str]]:
    """Validate finite WGS84 coordinates and warn if outside approximate Telangana envelope."""
    if not (np.isfinite(latitude) and np.isfinite(longitude)):
        raise MLValidationError("`latitude` and `longitude` must be finite numbers.")
    if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
        raise MLValidationError(f"Coordinates out of global WGS84 bounds: ({latitude}, {longitude}).")
    warnings = []
    if not (15.80 <= latitude <= 19.95 and 77.20 <= longitude <= 81.85):
        warnings.append(
            f"Coordinates ({latitude:.4f}, {longitude:.4f}) lie outside approximate Telangana bounds "
            "[15.80..19.95N, 77.20..81.85E]."
        )
    return len(warnings) == 0, warnings


def validate_timestamp_str(timestamp_str: str) -> pd.Timestamp:
    ts = pd.to_datetime(timestamp_str, errors="coerce")
    if pd.isna(ts):
        raise MLValidationError(f"Invalid timestamp string: '{timestamp_str}'.")
    return pd.Timestamp(ts)


def haversine_km(lat1: float, lon1: float, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    """Great-circle Haversine distance in kilometers."""
    r = 6371.0
    p1 = np.radians(lat1)
    p2 = np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(lon2 - lon1)
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.minimum(1.0, np.sqrt(a)))
