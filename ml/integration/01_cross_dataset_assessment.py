"""Stage 5: Quantitative Cross-Dataset Integration Feasibility Assessment.

Evaluates spatial proximity, coordinate alignment, timestamp overlap, sampling
frequency, units, threshold overlap, and target availability across all 5
RescueNet-AI datasets plus newly acquired 33-district boundaries, IMD RF25,
and official CWC/IMD thresholds WITHOUT forcing incompatible datasets together.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORTS_INT_DIR = PROJECT_ROOT / "reports" / "integration"
REPORTS_INT_DIR.mkdir(parents=True, exist_ok=True)


def haversine_km_matrix(lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    r = 6371.0
    p1 = np.radians(lat1)[:, None]
    p2 = np.radians(lat2)[None, :]
    dp = p2 - p1
    dl = np.radians(lon2)[None, :] - np.radians(lon1)[:, None]
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.minimum(1.0, np.sqrt(a)))


def main() -> None:
    rain = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "rainfall_modeling_base.csv", low_memory=False)
    wl6 = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "water_level" / "rwl_006_processed.csv", low_memory=False)
    wl7 = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "water_level" / "rwl_007_processed.csv", low_memory=False)
    rd = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "river_discharge" / "river_discharge_cleaned.csv", low_memory=False)
    imd_dist = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "imd_rainfall" / "imd_telangana_district_daily.csv")

    ndem_audit = json.loads((PROJECT_ROOT / "reports" / "flood_inundation" / "03_telangana_clip_summary.json").read_text(encoding="utf-8"))
    imd_audit = json.loads((PROJECT_ROOT / "reports" / "imd_rainfall" / "02_imd_processing_audit.json").read_text(encoding="utf-8"))
    imd_eda = json.loads((PROJECT_ROOT / "reports" / "imd_rainfall" / "03_imd_eda_summary.json").read_text(encoding="utf-8"))
    thresh_reg = json.loads((PROJECT_ROOT / "ml" / "models" / "thresholds_registry.json").read_text(encoding="utf-8"))

    rain["timestamp"] = pd.to_datetime(rain["timestamp"])
    wl6["timestamp"] = pd.to_datetime(wl6["timestamp"])
    wl7["timestamp"] = pd.to_datetime(wl7["timestamp"])
    rd["timestamp"] = pd.to_datetime(rd["timestamp"])
    imd_dist["obs_date"] = pd.to_datetime(imd_dist["date"])

    rain_min, rain_max = rain["timestamp"].min(), rain["timestamp"].max()
    wl6_min, wl6_max = wl6["timestamp"].min(), wl6["timestamp"].max()
    wl7_post = wl7[wl7["timestamp"] >= pd.Timestamp("2022-11-12 17:00:00")].copy()
    wl7_min, wl7_max = wl7_post["timestamp"].min(), wl7_post["timestamp"].max()
    rd_min, rd_max = rd["timestamp"].min(), rd["timestamp"].max()

    rain_ts = set(rain["timestamp"].unique())
    wl6_ts = set(wl6["timestamp"].unique())
    wl7_ts = set(wl7_post["timestamp"].unique())

    # 1. Nearest Rainfall station to each Water-Level station
    rain_st = rain[["station", "district", "latitude", "longitude"]].drop_duplicates().reset_index(drop=True)
    wl_st = pd.concat([
        wl6[["station", "district", "latitude", "longitude"]].drop_duplicates().assign(wl_source="006"),
        wl7[["station", "district", "latitude", "longitude"]].drop_duplicates().assign(wl_source="007"),
    ], ignore_index=True)

    dmat = haversine_km_matrix(
        wl_st["latitude"].to_numpy(),
        wl_st["longitude"].to_numpy(),
        rain_st["latitude"].to_numpy(),
        rain_st["longitude"].to_numpy(),
    )
    pair_rows = []
    for i, w_row in wl_st.iterrows():
        j = int(np.argmin(dmat[i]))
        r_row = rain_st.iloc[j]
        pair_rows.append({
            "wl_source": w_row["wl_source"],
            "wl_station": w_row["station"],
            "wl_district": w_row["district"],
            "nearest_rain_station": r_row["station"],
            "rain_district": r_row["district"],
            "distance_km": round(float(dmat[i, j]), 3),
        })
    pair_df = pd.DataFrame(pair_rows).sort_values("distance_km")
    pair_df.to_csv(REPORTS_INT_DIR / "wl_to_nearest_rainfall_station.csv", index=False)
    near_pairs = pair_df[pair_df["distance_km"] <= 10.0]

    # 2. Quantify IMD (2005-2006) vs River Discharge (2003-2008) overlap at BAYYARAM
    st_check = pd.read_csv(PROJECT_ROOT / "reports" / "flood_inundation" / "00_station_vs_district_boundary_check.csv")
    bayyaram_dist_rows = st_check[st_check["station"].str.upper() == "BAYYARAM"]
    bay_dist = str(bayyaram_dist_rows.iloc[0]["boundary_polygon_district"]) if len(bayyaram_dist_rows) > 0 else "Mahabubabad"

    rd_bay = rd[rd["station"].str.upper() == "BAYYARAM"].copy()
    rd_bay["obs_date"] = rd_bay["timestamp"].dt.normalize()
    imd_bay = imd_dist[imd_dist["district"] == bay_dist][["obs_date", "rainfall_mean_mm", "rainfall_max_mm"]]
    bay_join = rd_bay.merge(imd_bay, on="obs_date", how="inner")
    bay_corr_same_day = float(bay_join["discharge_m3_s"].corr(bay_join["rainfall_mean_mm"])) if len(bay_join) > 10 else None
    bay_join["rain_lag1"] = bay_join["rainfall_mean_mm"].shift(1)
    bay_corr_lag1 = float(bay_join["discharge_m3_s"].corr(bay_join["rain_lag1"])) if len(bay_join) > 10 else None

    # 3. Quantify IMD (2021-2025) vs Water Level _006 clean daily change / max by verified district
    wl6_clean = wl6[wl6["is_clean_regime_candidate"] == True].copy() if "is_clean_regime_candidate" in wl6.columns else wl6.copy()
    # Map wl6 station -> verified_district from boundary check
    wl_dist_map = (
        st_check[st_check["source"].astype(str) == "WL_006"]
        .drop_duplicates("station")
        .set_index("station")["boundary_polygon_district"]
        .to_dict()
    )
    wl6_clean["verified_district"] = wl6_clean["station"].map(wl_dist_map)
    wl6_clean["obs_date"] = (wl6_clean["timestamp"] - pd.Timedelta(hours=8, minutes=30)).dt.normalize()
    wl6_daily = (
        wl6_clean.dropna(subset=["verified_district"])
        .groupby(["verified_district", "obs_date"], as_index=False)
        .agg(wl_mean_m=("water_level_m", "mean"), wl_max_m=("water_level_m", "max"))
        .sort_values(["verified_district", "obs_date"])
    )
    wl6_daily["wl_daily_max_jump_m"] = wl6_daily.groupby("verified_district")["wl_max_m"].diff(1)
    imd_wl6_join = wl6_daily.merge(
        imd_dist[["district", "obs_date", "rainfall_mean_mm"]],
        left_on=["verified_district", "obs_date"],
        right_on=["district", "obs_date"],
        how="inner",
    )
    wl6_imd_corr_jump = (
        float(imd_wl6_join["wl_daily_max_jump_m"].corr(imd_wl6_join["rainfall_mean_mm"]))
        if len(imd_wl6_join.dropna(subset=["wl_daily_max_jump_m"])) > 10
        else None
    )

    # 4. CWC Station overlap check with Water-Level & Discharge stations
    cwc_stations = {s["station_name"].strip().lower() for s in thresh_reg["cwc_telangana_river_thresholds"]["stations"]}
    wl_names = {str(s).strip().lower() for s in wl_st["station"].unique()}
    rd_names = {str(s).strip().lower() for s in rd["station"].unique()}
    cwc_wl_overlap = sorted(cwc_stations & wl_names)
    cwc_rd_overlap = sorted(cwc_stations & rd_names)

    assessment = {
        "temporal_spans": {
            "rainfall_telemetry": [str(rain_min), str(rain_max)],
            "water_level_006": [str(wl6_min), str(wl6_max)],
            "water_level_007_post_nov2022": [str(wl7_min), str(wl7_max)],
            "river_discharge_manual_daily": [str(rd_min), str(rd_max)],
            "ndem_flood_inundation_clipped": "1998-2022 composite -> 1,949 verified Telangana polygons across 17/33 districts (NO event dates)",
            "imd_gridded_rainfall": "2005-2006 & 2018-2025 daily (3,652 days across 33 verified districts; 08:30 IST window)",
        },
        "shared_hourly_timestamps": {
            "rainfall_and_wl006": int(len(rain_ts & wl6_ts)),
            "rainfall_and_wl007_post": int(len(rain_ts & wl7_ts)),
            "rainfall_and_river_discharge": 0,
            "wl006_and_river_discharge": 0,
        },
        "newly_verified_overlaps": {
            "imd_vs_raw_telemetry_rainfall": imd_eda["telemetry_alignment_check"],
            "imd_2005_2006_vs_bayyaram_discharge": {
                "verified_district": bay_dist,
                "matched_days": int(len(bay_join)),
                "pearson_r_same_day": bay_corr_same_day,
                "pearson_r_rain_lag1d": bay_corr_lag1,
            },
            "imd_2021_2025_vs_wl006_daily": {
                "matched_district_days": int(len(imd_wl6_join)),
                "pearson_r_rain_vs_daily_wl_max_change": wl6_imd_corr_jump,
            },
            "cwc_threshold_stations_count": len(cwc_stations),
            "cwc_overlap_with_wl006_007_stations": cwc_wl_overlap,
            "cwc_overlap_with_river_discharge_stations": cwc_rd_overlap,
            "ndem_verified_telangana_polygons": ndem_audit["verified_telangana_polygons"],
            "ndem_districts_with_polygons": ndem_audit["districts_with_at_least_1_polygon"],
        },
        "spatial_alignment_wl_to_rainfall": {
            "wl_stations_total": int(len(wl_st)),
            "wl_stations_within_5km_of_rain_station": int((pair_df["distance_km"] <= 5.0).sum()),
            "wl_stations_within_10km_of_rain_station": int(len(near_pairs)),
            "min_distance_km": float(pair_df["distance_km"].min()),
            "median_distance_km": float(pair_df["distance_km"].median()),
            "max_distance_km": float(pair_df["distance_km"].max()),
        },
        "gaps_resolved_vs_remaining_blockers": {
            "resolved_gaps": [
                "Telangana 33-district WGS84 boundaries verified & stored (70/71 telemetry stations strictly inside; 0 ring errors).",
                "NDEM 1998-2022 polygons exactly clipped to 1,949 verified Telangana polygons across 17 districts.",
                "IMD 0.25-deg daily gridded rainfall (2005-2006, 2018-2025) downloaded, audited, clipped to all 33 districts, and benchmarked (ExtraTrees beats Persistence & Climatology).",
                "Official IMD heavy rainfall thresholds & 9 CWC Telangana river warning/danger/HFL levels extracted directly from official PDFs into thresholds_registry.json.",
            ],
            "remaining_blockers_preventing_genuine_flood_classifier": [
                "ZERO verified historical dated flood occurrence & non-flood labels exist in any downloaded source (NDEM lacks dates; DFO archive URL returned HTTP 404; SDMA/NDMA SitReps/CWC bulletins require manual extraction or India-WRIS portal access).",
                "ZERO overlap between the 9 CWC Warning/Danger threshold stations and the 27 telemetry water-level gauges in rwl_006/007 (cannot map CWC thresholds onto telemetry gauges without datum calibration).",
                "River Discharge (2003-2008) still has ZERO temporal overlap with Modern Telemetry (2021-2025).",
                "Rainfall telemetry still carries uncalibrated 0.0 mm omission and ~300 mm/hr anomaly (r = -0.145 vs IMD RF25).",
                "Water-level telemetry datums (Poduttur +538 m shift; rwl_006 <5m regime) remain unverified externally.",
            ],
        },
        "can_combine_all_five_datasets": False,
        "can_build_genuine_flood_classifier": False,
        "recommended_architecture": "Separate modular single-domain components (Telemetry Rainfall, Water Level 006/007, IMD Gridded Rainfall, Verified 33-District NDEM GIS Layer, and Official Threshold Registry) orchestrated behind backend/ml_services/ without cross-applying station thresholds or fabricating flood labels.",
    }
    with open(REPORTS_INT_DIR / "cross_dataset_integration_assessment.json", "w", encoding="utf-8") as f:
        json.dump(assessment, f, indent=2)

    print("=== UPDATED STAGE 5 CROSS-DATASET ASSESSMENT COMPLETE ===")
    print(json.dumps({
        "ndem_verified_polygons": assessment["newly_verified_overlaps"]["ndem_verified_telangana_polygons"],
        "imd_years": imd_audit["years_covered"],
        "imd_vs_telemetry_r": imd_eda["telemetry_alignment_check"]["pearson_corr_imd_vs_raw_telemetry_sum"],
        "imd_vs_bayyaram_2005_2006_days": assessment["newly_verified_overlaps"]["imd_2005_2006_vs_bayyaram_discharge"]["matched_days"],
        "imd_vs_bayyaram_same_day_r": assessment["newly_verified_overlaps"]["imd_2005_2006_vs_bayyaram_discharge"]["pearson_r_same_day"],
        "imd_vs_wl006_days": assessment["newly_verified_overlaps"]["imd_2021_2025_vs_wl006_daily"]["matched_district_days"],
        "cwc_overlap_with_wl": assessment["newly_verified_overlaps"]["cwc_overlap_with_wl006_007_stations"],
        "can_predict_floods": assessment["can_build_genuine_flood_classifier"],
    }, indent=2))


if __name__ == "__main__":
    main()
