"""Comprehensive Pytest Suite for RescueNet-AI ML Pipelines, Registry & Backend Services.

Tests cover:
1. Model loading & central ml_registry.json integrity
2. Exact feature-column order & prediction reproducibility vs raw pipeline outputs
3. Missing & invalid input values (Pydantic + domain validators)
4. Negative rainfall / negative discharge / non-positive water-level rejections
5. Insufficient historical sequence lengths & missing consecutive dates
6. Unknown / unsupported stations & incompatible measurement regimes (006/007/discharge)
7. Output schema formatting & honest UNAVAILABLE/NOT_READY status responses
8. Chronological split non-overlap & target-exclusion data leakage checks
9. Dataset 4 NDEM shapefile record parity & spatial point-in-polygon lookup
"""

from __future__ import annotations

from datetime import date, timedelta
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient
import joblib
import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import backend.main as backend_main
from backend.ml_services import (
    get_flood_risk_status,
    get_imd_rainfall_status,
    get_official_thresholds_summary,
    get_telangana_location_ml_summary,
    load_ml_registry,
    lookup_flood_inundation_history,
    predict_next_day_discharge_historical,
    predict_next_day_imd_rainfall,
    predict_next_hour_rainfall,
    predict_next_hour_water_level_006,
    predict_next_hour_water_level_007,
)
from backend.ml_services.location_summary_service import (
    MissingExternalDatasetsError,
    get_missing_runtime_datasets,
)


def _files_present(*rel_paths: str) -> bool:
    return all((PROJECT_ROOT / rel).is_file() for rel in rel_paths)


_HAS_SPLIT_CSVS = _files_present(
    "data/processed/train.csv",
    "data/processed/val.csv",
    "data/processed/test.csv",
    "data/processed/river_discharge/bayyaram_train.csv",
    "data/processed/river_discharge/bayyaram_val.csv",
    "data/processed/river_discharge/bayyaram_test.csv",
    "data/processed/imd_rainfall/imd_train.csv",
    "data/processed/imd_rainfall/imd_val.csv",
    "data/processed/imd_rainfall/imd_test.csv",
)
_HAS_WL006_CSVS = _files_present(
    "data/processed/water_level/rwl_006_test.csv",
    "data/processed/water_level/rwl_006_processed.csv",
)
_HAS_WL007_CSVS = _files_present(
    "data/processed/water_level/rwl_007_post_nov2022_test.csv",
    "data/processed/water_level/rwl_007_processed.csv",
)
_HAS_IMD_CSVS = _files_present(
    "data/processed/imd_rainfall/imd_test.csv",
    "data/processed/imd_rainfall/imd_telangana_district_daily.csv",
)
_HAS_NDEM_AND_GIS = _files_present(
    "data/raw/boundaries/telangana_districts.geojson",
    "data/processed/flood_inundation/ndem_telangana_verified_districts.geojson",
    "data/processed/imd_rainfall/imd_telangana_district_daily.csv",
)


def test_registry_and_artifact_loading():
    reg = load_ml_registry()
    comps = {c["component_name"]: c for c in reg["components"]}
    expected = {
        "rainfall_next_hour",
        "water_level_006_next_hour",
        "water_level_007_next_hour",
        "river_discharge_bayyaram_historical",
        "historical_flood_inundation_lookup",
        "imd_gridded_rainfall",
        "official_thresholds_registry",
        "genuine_flood_risk_prediction",
    }
    assert expected.issubset(set(comps.keys()))
    for name in (
        "rainfall_next_hour",
        "water_level_006_next_hour",
        "water_level_007_next_hour",
        "river_discharge_bayyaram_historical",
        "imd_gridded_rainfall",
    ):
        art = PROJECT_ROOT / comps[name]["model_artifact_location"]
        assert art.exists(), f"Missing artifact: {art}"
        loaded = joblib.load(art)
        assert loaded is not None


@pytest.mark.skipif(not _HAS_SPLIT_CSVS, reason="Requires excluded local split CSV datasets (see DATA_SOURCES.md)")
def test_data_leakage_and_chronological_splits():
    # 1. Rainfall
    r_tr = pd.read_csv(PROJECT_ROOT / "data/processed/train.csv", usecols=["timestamp"])
    r_va = pd.read_csv(PROJECT_ROOT / "data/processed/val.csv", usecols=["timestamp"])
    r_te = pd.read_csv(PROJECT_ROOT / "data/processed/test.csv", usecols=["timestamp"])
    assert pd.to_datetime(r_tr["timestamp"]).max() < pd.to_datetime(r_va["timestamp"]).min()
    assert pd.to_datetime(r_va["timestamp"]).max() < pd.to_datetime(r_te["timestamp"]).min()

    # 2. Water Level 006 & 007
    audit_wl = json.loads((PROJECT_ROOT / "reports/water_level/modeling/integrity_and_leakage_audit.json").read_text())
    for tag in ("006", "007"):
        assert audit_wl[tag]["strict_chronological_no_overlap"] is True
        assert audit_wl[tag]["all_clean_numeric_inputs_finite_no_nan"] is True
        assert audit_wl[tag]["target_excluded_from_features"] is True
        assert audit_wl[tag]["max_lag1_station_consistency_diff"] == 0.0
        assert audit_wl[tag]["max_target_t_plus_1h_diff"] == 0.0
        assert audit_wl[tag]["test_selected_used_for_tuning"] is False

    # 3. River Discharge
    rd_tr = pd.read_csv(PROJECT_ROOT / "data/processed/river_discharge/bayyaram_train.csv", usecols=["obs_date"])
    rd_va = pd.read_csv(PROJECT_ROOT / "data/processed/river_discharge/bayyaram_val.csv", usecols=["obs_date"])
    rd_te = pd.read_csv(PROJECT_ROOT / "data/processed/river_discharge/bayyaram_test.csv", usecols=["obs_date"])
    assert pd.to_datetime(rd_tr["obs_date"]).max() < pd.to_datetime(rd_va["obs_date"]).min()
    assert pd.to_datetime(rd_va["obs_date"]).max() < pd.to_datetime(rd_te["obs_date"]).min()

    # 4. IMD Gridded Rainfall
    imd_tr = pd.read_csv(PROJECT_ROOT / "data/processed/imd_rainfall/imd_train.csv", usecols=["obs_date"])
    imd_va = pd.read_csv(PROJECT_ROOT / "data/processed/imd_rainfall/imd_val.csv", usecols=["obs_date"])
    imd_te = pd.read_csv(PROJECT_ROOT / "data/processed/imd_rainfall/imd_test.csv", usecols=["obs_date"])
    assert pd.to_datetime(imd_tr["obs_date"]).max() < pd.to_datetime(imd_va["obs_date"]).min()
    assert pd.to_datetime(imd_va["obs_date"]).max() < pd.to_datetime(imd_te["obs_date"]).min()


def test_rainfall_service_valid_parity_and_invalid_inputs():
    payload = {
        "station": "Lanka sagar",
        "district": "KHAMMAM",
        "latitude": 17.206,
        "longitude": 80.657,
        "timestamp": "2025-07-21 16:00:00",
        "rainfall_current": 4.0,
        "rainfall_lag_1h": 2.0,
    }
    res1 = predict_next_hour_rainfall(payload)
    res2 = predict_next_hour_rainfall(payload)
    assert res1["predicted_next_hour_rainfall_mm"] == res2["predicted_next_hour_rainfall_mm"]
    assert res1["unit"] == "mm"
    assert res1["persistence_baseline_mm"] == 4.0
    assert res1["readiness_status"] == "PARTIALLY READY"

    # Negative rainfall rejected
    with pytest.raises((ValidationError, ValueError)):
        predict_next_hour_rainfall({**payload, "rainfall_current": -1.5})

    # Invalid timestamp rejected
    with pytest.raises(ValueError):
        predict_next_hour_rainfall({**payload, "timestamp": "not-a-date"})

    # Unknown station emits warning rather than crashing
    unk = predict_next_hour_rainfall({**payload, "station": "UnseenGaugeX"})
    assert any("not seen during training" in w for w in unk["warnings"])


@pytest.mark.skipif(not _HAS_WL006_CSVS, reason="Requires excluded local rwl_006 CSV datasets (see DATA_SOURCES.md)")
def test_water_level_006_service_valid_parity_and_validation():
    df_test = pd.read_csv(PROJECT_ROOT / "data/processed/water_level/rwl_006_test.csv", low_memory=False)
    sample = df_test[df_test["is_clean_modeling_candidate"]].iloc[0]
    ts_end = pd.to_datetime(sample["timestamp"])
    proc = pd.read_csv(PROJECT_ROOT / "data/processed/water_level/rwl_006_processed.csv", low_memory=False)
    proc["timestamp"] = pd.to_datetime(proc["timestamp"])
    hist = proc[
        (proc["station"] == sample["station"])
        & (proc["timestamp"] >= ts_end - pd.Timedelta(hours=24))
        & (proc["timestamp"] <= ts_end)
    ].sort_values("timestamp")["water_level_m"].tolist()
    assert len(hist) == 25

    res = predict_next_hour_water_level_006({
        "station": sample["station"],
        "latitude": float(sample["latitude"]),
        "longitude": float(sample["longitude"]),
        "mean_sea_level": float(sample["mean_sea_level"]),
        "timestamp": str(ts_end),
        "hourly_history_25h": hist,
    })
    # Exact parity against direct model evaluation on sample feature row
    pipe = joblib.load(PROJECT_ROOT / "ml/models/water_level/006/best_model.joblib")
    feat_cols = json.loads((PROJECT_ROOT / "ml/models/water_level/006/feature_columns.json").read_text())["feature_names_in_order"]
    direct = float(sample["wl_current"]) + float(pipe.predict(df_test[df_test["is_clean_modeling_candidate"]].iloc[[0]][feat_cols])[0])
    assert abs(res["predicted_next_hour_water_level_m"] - round(direct, 4)) < 1e-6

    # Reject insufficient history (< 25 readings)
    with pytest.raises((ValidationError, ValueError)):
        predict_next_hour_water_level_006({
            "station": sample["station"],
            "latitude": 19.3,
            "longitude": 79.2,
            "mean_sea_level": 185.0,
            "timestamp": str(ts_end),
            "hourly_history_25h": hist[:10],
        })

    # Reject negative / zero readings
    with pytest.raises(ValueError):
        predict_next_hour_water_level_006({
            "station": sample["station"],
            "latitude": 19.3,
            "longitude": 79.2,
            "mean_sea_level": 185.0,
            "timestamp": str(ts_end),
            "hourly_history_25h": [-2.0] * 25,
        })


@pytest.mark.skipif(not _HAS_WL007_CSVS, reason="Requires excluded local rwl_007 CSV datasets (see DATA_SOURCES.md)")
def test_water_level_007_service_regime_and_validation():
    df_test = pd.read_csv(PROJECT_ROOT / "data/processed/water_level/rwl_007_post_nov2022_test.csv", low_memory=False)
    sample = df_test[df_test["is_clean_modeling_candidate"]].iloc[0]
    ts_end = pd.to_datetime(sample["timestamp"])
    proc = pd.read_csv(PROJECT_ROOT / "data/processed/water_level/rwl_007_processed.csv", low_memory=False)
    proc["timestamp"] = pd.to_datetime(proc["timestamp"])
    hist = proc[
        (proc["timestamp"] >= ts_end - pd.Timedelta(hours=24))
        & (proc["timestamp"] <= ts_end)
    ].sort_values("timestamp")["water_level_m"].tolist()

    res = predict_next_hour_water_level_007({
        "station": "Poduttur",
        "timestamp": str(ts_end),
        "hourly_history_25h": hist,
    })
    assert res["target_mode"] == "delta"
    assert res["station"] == "Poduttur"

    # Reject pre-Nov-2022 readings (< 100 m) and wrong station
    with pytest.raises(ValueError):
        predict_next_hour_water_level_007({
            "station": "Poduttur",
            "timestamp": str(ts_end),
            "hourly_history_25h": [0.8] * 25,
        })
    with pytest.raises(ValueError):
        predict_next_hour_water_level_007({
            "station": "Asifabad",
            "timestamp": str(ts_end),
            "hourly_history_25h": hist,
        })


def test_river_discharge_service_valid_and_rejections():
    res = predict_next_day_discharge_historical({
        "station": "BAYYARAM",
        "daily_records": [
            {"date": "2006-09-19", "discharge_m3_s": 139.00089},
            {"date": "2006-09-20", "discharge_m3_s": 274.90910},
        ],
    })
    assert res["readiness_status"] == "NOT READY"
    assert res["approved_for_application"] is False
    assert res["unit"] == "m3/sec"
    assert len(res["warnings"]) >= 1

    # Unsupported sparse/all-zero stations, gaps, negatives rejected
    with pytest.raises(ValueError):
        predict_next_day_discharge_historical({
            "station": "VARDHAMANKOT",
            "daily_records": [
                {"date": "2005-01-01", "discharge_m3_s": 0.0},
                {"date": "2005-01-02", "discharge_m3_s": 0.0},
            ],
        })
    with pytest.raises(ValueError):
        predict_next_day_discharge_historical({
            "station": "BAYYARAM",
            "daily_records": [
                {"date": "2006-09-17", "discharge_m3_s": 57.5},
                {"date": "2006-09-19", "discharge_m3_s": 139.0},
            ],
        })
    with pytest.raises((ValidationError, ValueError)):
        predict_next_day_discharge_historical({
            "station": "BAYYARAM",
            "daily_records": [
                {"date": "2006-09-19", "discharge_m3_s": -2.0},
                {"date": "2006-09-20", "discharge_m3_s": 10.0},
            ],
        })


@pytest.mark.skipif(not _HAS_IMD_CSVS, reason="Requires excluded local IMD gridded CSV datasets (see DATA_SOURCES.md)")
def test_imd_service_parity_and_rejections():
    test_df = pd.read_csv(PROJECT_ROOT / "data/processed/imd_rainfall/imd_test.csv")
    daily_df = pd.read_csv(PROJECT_ROOT / "data/processed/imd_rainfall/imd_telangana_district_daily.csv")
    feat_cfg = json.loads((PROJECT_ROOT / "ml/models/imd_rainfall/feature_columns.json").read_text())
    model = joblib.load(PROJECT_ROOT / "ml/models/imd_rainfall/best_imd_model.joblib")

    sample = test_df[test_df["rainfall_mean_mm"] > 10.0].iloc[0]
    dist = str(sample["district"])
    base_date = pd.Timestamp(sample["obs_date"])
    hist_df = daily_df[
        (daily_df["district"] == dist)
        & (pd.to_datetime(daily_df["date"]) >= base_date - pd.Timedelta(days=29))
        & (pd.to_datetime(daily_df["date"]) <= base_date)
    ].sort_values("date")

    res = predict_next_day_imd_rainfall({
        "district": dist,
        "daily_history_30d": hist_df[["date", "rainfall_mean_mm", "rainfall_max_mm"]].to_dict(orient="records"),
        "state_context": {
            "state_mean_mm": float(sample["state_mean_mm"]),
            "state_max_mm": float(sample["state_max_mm"]),
            "state_diff_1d": float(sample["state_diff_1d"]),
            "districts_rain_ge10mm": int(sample["districts_rain_ge10mm"]),
        },
    })
    direct_pred = float(max(0.0, model.predict(pd.DataFrame([sample])[feat_cfg["feature_columns_in_order"]])[0]))
    assert abs(res["predicted_next_day_rainfall_mm"] - round(direct_pred, 3)) <= 1e-3
    assert res["approved_for_application"] is True

    valid_records = hist_df[["date", "rainfall_mean_mm"]].to_dict(orient="records")
    # Reject unknown district
    with pytest.raises(ValueError):
        predict_next_day_imd_rainfall({"district": "InvalidDistrict", "daily_history_30d": valid_records})
    # Reject fewer than 30 days
    with pytest.raises((ValidationError, ValueError)):
        predict_next_day_imd_rainfall({"district": dist, "daily_history_30d": valid_records[:20]})
    # Reject negative rainfall
    bad_neg = [dict(r) for r in valid_records]
    bad_neg[0]["rainfall_mean_mm"] = -1.5
    with pytest.raises((ValidationError, ValueError)):
        predict_next_day_imd_rainfall({"district": dist, "daily_history_30d": bad_neg})
    # Reject non-consecutive gap inside 30-day window
    bad_gap = [dict(r) for r in valid_records]
    bad_gap[10]["date"] = "2020-01-01"
    with pytest.raises(ValueError):
        predict_next_day_imd_rainfall({"district": dist, "daily_history_30d": bad_gap})


@pytest.mark.skipif(not _HAS_NDEM_AND_GIS, reason="Requires excluded local GIS boundaries & NDEM/IMD datasets (see DATA_SOURCES.md)")
def test_flood_inundation_spatial_lookup_and_status_services():
    audit = json.loads((PROJECT_ROOT / "reports/flood_inundation/ndem_audit_summary.json").read_text())
    assert audit["dbf_record_count"] == 122388
    assert audit["shx_dbf_match"] is True
    assert audit["telangana_bbox_candidate_count"] == 6519

    clip_summary = json.loads((PROJECT_ROOT / "reports/flood_inundation/03_telangana_clip_summary.json").read_text())
    assert clip_summary["verified_telangana_polygons"] == 1949
    assert clip_summary["districts_with_at_least_1_polygon"] == 17

    b_geo = json.loads((PROJECT_ROOT / "data/raw/boundaries/telangana_districts.geojson").read_text())
    assert len(b_geo["features"]) == 33

    # Dummugudem (17.876, 80.876) was verified strictly inside an NDEM polygon & Bhadradri Kothagudem
    hit = lookup_flood_inundation_history({"latitude": 17.876, "longitude": 80.876, "radius_km": 5.0})
    assert hit["point_inside_ndem_polygon"] is True
    assert hit["nearby_polygon_count"] >= 5
    assert hit["boundary_clip_status"] == "VERIFIED_33_TELANGANA_DISTRICTS_WGS84"
    assert hit["verified_district"] == "Bhadradri Kothagudem"

    # Official thresholds registry
    all_th = get_official_thresholds_summary()
    assert all_th["cwc_stations_count"] == 9
    assert len(all_th["imd_daily_rainfall_categories"]["categories"]) == 7
    bk_th = get_official_thresholds_summary("Bhadradri Kothagudem")
    bk_names = {s["station_name"] for s in bk_th["cwc_stations"]}
    assert "Bhadrachalam" in bk_names

    # Processed IMD service is PARTIALLY READY
    imd = get_imd_rainfall_status("Bhadradri Kothagudem")
    assert imd["readiness_status"] == "PARTIALLY READY"
    assert imd["approved_for_application"] is True
    assert imd["districts_covered"] == 33

    # Genuine flood-risk classifier remains HONESTLY UNAVAILABLE
    flood_risk = get_flood_risk_status()
    assert flood_risk["status"] == "UNAVAILABLE"
    assert flood_risk["approved_for_application"] is False

    summary = get_telangana_location_ml_summary({"latitude": 17.876, "longitude": 80.876, "radius_km": 5.0})
    assert summary["verified_administrative_district"]["district"] == "Bhadradri Kothagudem"
    assert "nearest_monitoring_stations" in summary
    assert "official_thresholds" in summary
    assert summary["genuine_flood_risk"]["status"] == "UNAVAILABLE"


def test_direct_model_inference_and_registries_without_csvs():
    # Water-Level 006 inference + validation using inline 25h history (no CSV dependency)
    hist_006 = [12.40 + 0.01 * i for i in range(25)]
    res_006 = predict_next_hour_water_level_006({
        "station": "Asifabad",
        "latitude": 19.36,
        "longitude": 79.29,
        "mean_sea_level": 185.0,
        "timestamp": "2025-07-21 16:00:00",
        "hourly_history_25h": hist_006,
    })
    assert res_006["component_name"] == "water_level_006_next_hour"
    assert res_006["unit"] == "meter"
    assert isinstance(res_006["predicted_next_hour_water_level_m"], float)
    with pytest.raises((ValidationError, ValueError)):
        predict_next_hour_water_level_006({
            "station": "Asifabad",
            "latitude": 19.36,
            "longitude": 79.29,
            "mean_sea_level": 185.0,
            "timestamp": "2025-07-21 16:00:00",
            "hourly_history_25h": hist_006[:12],
        })

    # Water-Level 007 inference + pre-Nov-2022 regime rejection using inline 25h history
    hist_007 = [539.10 + 0.01 * i for i in range(25)]
    res_007 = predict_next_hour_water_level_007({
        "station": "Poduttur",
        "timestamp": "2025-07-21 16:00:00",
        "hourly_history_25h": hist_007,
    })
    assert res_007["target_mode"] == "delta"
    assert res_007["station"] == "Poduttur"
    with pytest.raises(ValueError):
        predict_next_hour_water_level_007({
            "station": "Poduttur",
            "timestamp": "2025-07-21 16:00:00",
            "hourly_history_25h": [0.9] * 25,
        })

    # IMD Gridded Rainfall direct inference using 30 inline consecutive daily observations
    start = date(2025, 7, 1)
    daily_30d = [
        {"date": (start + timedelta(days=i)).isoformat(), "rainfall_mean_mm": 8.0 + (i % 5), "rainfall_max_mm": 15.0}
        for i in range(30)
    ]
    res_imd = predict_next_day_imd_rainfall({"district": "Mulugu", "daily_history_30d": daily_30d})
    assert res_imd["approved_for_application"] is True
    assert res_imd["predicted_next_day_rainfall_mm"] >= 0.0

    # Registries & honest risk status work completely offline without external datasets
    all_th = get_official_thresholds_summary()
    assert all_th["cwc_stations_count"] == 9
    assert len(all_th["imd_daily_rainfall_categories"]["categories"]) == 7
    flood_risk = get_flood_risk_status()
    assert flood_risk["status"] == "UNAVAILABLE"
    assert flood_risk["approved_for_application"] is False


def test_fastapi_health_and_location_analyze_endpoints(monkeypatch: pytest.MonkeyPatch):
    client = TestClient(backend_main.app)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # Real local environment: either returns 200 (datasets present) or 503 (fresh clone without external datasets)
    missing = get_missing_runtime_datasets()
    resp = client.post("/api/location/analyze", json={"latitude": 17.876, "longitude": 80.876, "radius_km": 5.0})
    if missing:
        assert resp.status_code == 503
        body = resp.json()
        assert body["status"] == "unavailable"
        assert body["error_code"] == "EXTERNAL_DATASETS_MISSING"
        assert len(body["missing_datasets"]) >= 1
    else:
        assert resp.status_code == 200
        assert resp.json()["verified_administrative_district"]["district"] == "Bhadradri Kothagudem"

    # Explicit verification of the structured 503 missing-datasets payload (and zero local OS path leaks)
    def _raise_missing(*_args, **_kwargs):
        raise MissingExternalDatasetsError([{"path": "data/raw/boundaries/telangana_districts.geojson", "source_url": "https://github.com/gpavanb1/Telangana-Visualisation"}])

    monkeypatch.setattr(backend_main, "get_telangana_location_ml_summary", _raise_missing)
    resp_503 = client.post("/api/location/analyze", json={"latitude": 17.876, "longitude": 80.876, "radius_km": 5.0})
    assert resp_503.status_code == 503
    payload_503 = resp_503.json()
    assert payload_503["error_code"] == "EXTERNAL_DATASETS_MISSING"
    assert payload_503["missing_datasets"][0]["path"] == "data/raw/boundaries/telangana_districts.geojson"
    assert "C:\\Users" not in json.dumps(payload_503)
