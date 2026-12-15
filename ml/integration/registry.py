"""Loader and query utilities for the central RescueNet-AI ML Registry."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = PROJECT_ROOT / "ml" / "models" / "ml_registry.json"


@lru_cache(maxsize=1)
def load_ml_registry() -> dict:
    if not REGISTRY_PATH.exists():
        raise FileNotFoundError(f"Central ML registry missing at {REGISTRY_PATH}")
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def get_component_info(component_name: str) -> dict:
    reg = load_ml_registry()
    for comp in reg.get("components", []):
        if comp["component_name"] == component_name:
            return comp
    raise KeyError(f"Component '{component_name}' not found in ml_registry.json")
