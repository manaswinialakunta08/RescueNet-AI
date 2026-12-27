"""Unit tests for Phase 2 backend service fixes (IMD, thresholds, rainfall metadata)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import backend.ml_services.imd_service as imd_service
import backend.ml_services.rainfall_service as rainfall_service
import backend.ml_services.thresholds_service as thresholds_service


def test_imd_district_lookup_case_and_whitespace_insensitive():
    variants = [
        "Bhadradri Kothagudem",
        "bhadradri kothagudem",
        "  BHADRADRI   KOTHAGUDEM  ",
    ]
    results = [imd_service.get_imd_rainfall_status(v) for v in variants]
    for res in results:
        assert "district_climatology_summary" in res
        assert res["district_climatology_summary"]["district"] == "Bhadradri Kothagudem"
        assert res["warnings"] == []
    assert (
        results[0]["district_climatology_summary"]
        == results[1]["district_climatology_summary"]
        == results[2]["district_climatology_summary"]
    )


def test_imd_missing_report_files_produce_explicit_warnings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    missing_audit = tmp_path / "missing_audit.json"
    missing_eda = tmp_path / "missing_eda.json"
    missing_csv = tmp_path / "missing_summary.csv"

    monkeypatch.setattr(imd_service, "AUDIT_PATH", missing_audit)
    monkeypatch.setattr(imd_service, "EDA_PATH", missing_eda)
    monkeypatch.setattr(imd_service, "DISTRICT_SUMMARY_CSV_PATH", missing_csv)
    imd_service._get_district_summary_map.cache_clear()
    try:
        res = imd_service.get_imd_rainfall_status("Mulugu")
    finally:
        imd_service._get_district_summary_map.cache_clear()

    assert res["years_covered"] == []
    assert res["districts_covered"] == 0
    assert res["overall_grid_stats"] == {}
    assert "district_climatology_summary" not in res
    assert len(res["warnings"]) == 3
    joined = " ".join(res["warnings"])
    assert "02_imd_processing_audit.json" in joined
    assert "03_imd_eda_summary.json" in joined
    assert "03_imd_district_overall_summary.csv" in joined


def test_thresholds_exact_district_matching_and_no_adilabad_false_positive():
    # Explanatory footnote "(listed Adilabad in table)" must NOT match Adilabad
    adilabad = thresholds_service.get_official_thresholds_summary("Adilabad")
    assert adilabad["cwc_stations_count"] == 0
    assert adilabad["cwc_stations"] == []

    # Exact canonical district match for Mancherial still succeeds
    mancherial = thresholds_service.get_official_thresholds_summary("  mancherial ")
    assert mancherial["cwc_stations_count"] == 1
    assert mancherial["cwc_stations"][0]["station_name"] == "Mancherial"

    # Case & extra-whitespace normalization
    bk = thresholds_service.get_official_thresholds_summary("  BHADRADRI   KOTHAGUDEM ")
    assert bk["cwc_stations_count"] == 2
    assert {s["station_name"] for s in bk["cwc_stations"]} == {
        "Dummagudem (Dummugudem)",
        "Bhadrachalam",
    }

    # Explicit alias defined in registry "(Bhopalpalli)" still resolves Kaleswaram
    alias = thresholds_service.get_official_thresholds_summary("bhopalpalli")
    assert alias["cwc_stations_count"] == 1
    assert alias["cwc_stations"][0]["station_name"] == "Kaleswaram"

    # Short substring must NOT match Mulugu
    assert thresholds_service.get_official_thresholds_summary("Mul")["cwc_stations_count"] == 0

    # Whitespace-only or None returns all 9 stations
    assert thresholds_service.get_official_thresholds_summary(None)["cwc_stations_count"] == 9
    assert thresholds_service.get_official_thresholds_summary("   ")["cwc_stations_count"] == 9


def test_rainfall_baseline_note_reads_actual_metadata_dynamically():
    meta_path = PROJECT_ROOT / "ml" / "models" / "rainfall" / "final_model_metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    expected_pers = f"{meta['persistence_test_metrics']['mae']:.2f}"
    expected_ml = f"{meta['best_ml_test_metrics']['mae']:.2f}"
    expected_model = meta["best_ml_model_name"]

    note, warnings = rainfall_service._build_baseline_note(meta)
    assert warnings == []
    assert expected_model in note
    assert expected_pers in note
    assert expected_ml in note

    # Verify note reflects altered metadata values rather than hardcoded constants
    custom_meta = {
        "best_ml_model_name": "CustomTestModel",
        "ml_outperforms_persistence_mae": True,
        "persistence_test_metrics": {"mae": 12.34},
        "best_ml_test_metrics": {"mae": 7.89},
    }
    custom_note, custom_warnings = rainfall_service._build_baseline_note(custom_meta)
    assert custom_warnings == []
    assert "CustomTestModel" in custom_note
    assert "7.89" in custom_note
    assert "12.34" in custom_note
    assert "9.53" not in custom_note
    assert "15.09" not in custom_note


def test_rainfall_missing_metadata_handled_safely(monkeypatch: pytest.MonkeyPatch):
    note, warnings = rainfall_service._build_baseline_note({})
    assert "unavailable" in note.lower()
    assert len(warnings) == 1
    assert "unavailable" in warnings[0].lower()
    assert "9.53" not in note
    assert "15.09" not in note

    # Also verify full service call handles missing evaluation metrics without crashing
    real_model, real_meta = rainfall_service._get_rainfall_artifacts()
    stripped_meta = {
        k: v
        for k, v in real_meta.items()
        if k not in ("persistence_test_metrics", "best_ml_test_metrics", "ml_outperforms_persistence_mae")
    }
    monkeypatch.setattr(rainfall_service, "_get_rainfall_artifacts", lambda: (real_model, stripped_meta))

    res = rainfall_service.predict_next_hour_rainfall({
        "station": "Lanka sagar",
        "district": "KHAMMAM",
        "latitude": 17.206,
        "longitude": 80.657,
        "timestamp": "2025-07-21 16:00:00",
        "rainfall_current": 4.0,
        "rainfall_lag_1h": 2.0,
    })
    assert res["persistence_baseline_mm"] == 4.0
    assert res["predicted_next_hour_rainfall_mm"] >= 0.0
    assert "unavailable" in res["baseline_note"].lower()
    assert any("evaluation metadata" in w.lower() for w in res["warnings"])
