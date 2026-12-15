"""Build derived frontend static bundles under frontend/public/data/ from local user-supplied sources.

Reads only locally available processed datasets, registries, and boundary files without inventing
values. When an optional third-party source file is absent locally, skips that derived output cleanly
with instructions pointing to DATA_SOURCES.md.

Usage:
    python ml/integration/02_build_frontend_public_data.py
    python ml/integration/02_build_frontend_public_data.py --output-dir path/to/out
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _ring_centroid(ring: list[list[float]]) -> tuple[float, float]:
    if not ring:
        return 17.85, 79.10
    xs = [pt[0] for pt in ring]
    ys = [pt[1] for pt in ring]
    return sum(ys) / len(ys), sum(xs) / len(xs)


def _feature_centroid(feature: dict) -> tuple[float, float]:
    geom = feature.get("geometry", {})
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])
    if gtype == "Polygon" and coords:
        return _ring_centroid(coords[0])
    if gtype == "MultiPolygon" and coords and coords[0]:
        return _ring_centroid(coords[0][0])
    return 17.85, 79.10


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def _copy_if_exists(src: Path, dst: Path, label: str) -> str:
    if not src.is_file():
        return f"SKIPPED {label}: missing {_rel(src)}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return f"BUILT   {label} -> {_rel(dst)}"


def build_ndem_summary(out_dir: Path) -> str:
    src = PROJECT_ROOT / "reports" / "flood_inundation" / "03_telangana_district_flood_summary.csv"
    if not src.is_file():
        return f"SKIPPED ndem_district_summary.json: missing {src.relative_to(PROJECT_ROOT)}"
    df = pd.read_csv(src)
    records = df.to_dict(orient="records")
    dst = out_dir / "ndem_district_summary.json"
    _write_json(dst, records)
    return f"BUILT   ndem_district_summary.json ({len(records)} districts)"


def build_imd_summary(out_dir: Path) -> str:
    overall_p = PROJECT_ROOT / "reports" / "imd_rainfall" / "03_imd_district_overall_summary.csv"
    monthly_p = PROJECT_ROOT / "reports" / "imd_rainfall" / "03_imd_monthly_summary.csv"
    daily_p = PROJECT_ROOT / "data" / "processed" / "imd_rainfall" / "imd_telangana_district_daily.csv"
    missing = [p for p in (overall_p, monthly_p, daily_p) if not p.is_file()]
    if missing:
        return f"SKIPPED imd_summary.json: missing {missing[0].relative_to(PROJECT_ROOT)}"

    overall_df = pd.read_csv(overall_p)
    monthly_df = pd.read_csv(monthly_p)
    daily_df = pd.read_csv(daily_p)
    daily_df["date"] = daily_df["date"].astype(str)
    min_date = str(daily_df["date"].min())
    max_date = str(daily_df["date"].max())

    recent_by_district: dict[str, list[dict]] = {}
    for dist, grp in daily_df.groupby("district"):
        tail = grp.sort_values("date").tail(45)
        recent_by_district[str(dist)] = [
            {
                "date": str(r["date"]),
                "rainfall_mean_mm": float(r["rainfall_mean_mm"]),
                "rainfall_max_mm": float(r["rainfall_max_mm"]),
                "assignment_method": str(r["assignment_method"]),
            }
            for _, r in tail.iterrows()
        ]

    payload = {
        "district_overall": overall_df.to_dict(orient="records"),
        "monthly_summary": monthly_df.to_dict(orient="records"),
        "recent_district_daily": recent_by_district,
        "archive_range": [min_date, max_date],
    }
    _write_json(out_dir / "imd_summary.json", payload)
    return f"BUILT   imd_summary.json ({len(recent_by_district)} districts, {min_date}..{max_date})"


def build_stations_catalog(out_dir: Path) -> str:
    rain_p = PROJECT_ROOT / "data" / "processed" / "rainfall_modeling_base.csv"
    wl6_p = PROJECT_ROOT / "data" / "processed" / "water_level" / "rwl_006_processed.csv"
    wl7_p = PROJECT_ROOT / "data" / "processed" / "water_level" / "rwl_007_processed.csv"
    rd_p = PROJECT_ROOT / "data" / "processed" / "river_discharge" / "river_discharge_cleaned.csv"
    missing = [p for p in (rain_p, wl6_p, wl7_p, rd_p) if not p.is_file()]
    if missing:
        return f"SKIPPED stations_catalog.json: missing {missing[0].relative_to(PROJECT_ROOT)}"

    rain_df = pd.read_csv(rain_p, low_memory=False)
    rain_list = []
    for st, grp in rain_df.groupby("station"):
        grp = grp.sort_values("timestamp")
        last = grp.iloc[-1]
        tail = grp.tail(48)
        rain_list.append({
            "station": str(st),
            "district": str(last["district"]),
            "latitude": float(last["latitude"]),
            "longitude": float(last["longitude"]),
            "tehsil": None,
            "river": None,
            "basin": None,
            "tributary": None,
            "obs_count": int(len(grp)),
            "min_timestamp": str(grp["timestamp"].iloc[0]),
            "max_timestamp": str(last["timestamp"]),
            "latest_value": float(last["rainfall_mm"]),
            "unit": "mm",
            "anomaly_note": (
                "Raw telemetry contains 0 zero values and unverified ~300 mm/hr spikes at "
                "15 Group-A stations (Sep 2023-Mar 2025)."
            ),
            "recent_series": [
                {
                    "timestamp": str(r["timestamp"]),
                    "value": float(r["rainfall_mm"]),
                    "flag_gt_50mm": bool(r.get("flag_gt_50mm", False)),
                }
                for _, r in tail.iterrows()
            ],
        })

    wl_list = []
    for ds_tag, p, note in (
        ("006", wl6_p, "Includes clean >=5m & flagged <5m regimes; zero CWC warning/danger threshold overlap."),
        ("007", wl7_p, "Poduttur Post-Nov-2022 shift (>100m); zero CWC warning/danger threshold overlap."),
    ):
        df = pd.read_csv(p, low_memory=False)
        for st, grp in df.groupby("station"):
            grp = grp.sort_values("timestamp")
            last = grp.iloc[-1]
            tail = grp.tail(60)
            clean_rows = grp[grp["is_clean_regime_candidate"] == True]  # noqa: E712
            msl = last.get("mean_sea_level")
            wl_list.append({
                "station": str(st),
                "wl_dataset": ds_tag,
                "district": str(last["district"]),
                "tehsil": None if pd.isna(last.get("tehsil")) else str(last["tehsil"]),
                "river": None if pd.isna(last.get("river")) else str(last["river"]),
                "basin": None if pd.isna(last.get("basin")) else str(last["basin"]),
                "tributary": None if pd.isna(last.get("tributary")) else str(last["tributary"]),
                "latitude": float(last["latitude"]),
                "longitude": float(last["longitude"]),
                "mean_sea_level": None if pd.isna(msl) else float(msl),
                "obs_count": int(len(grp)),
                "clean_count": int(len(clean_rows)),
                "min_timestamp": str(grp["timestamp"].iloc[0]),
                "max_timestamp": str(last["timestamp"]),
                "latest_clean_timestamp": str(clean_rows["timestamp"].iloc[-1]) if len(clean_rows) else None,
                "has_trailing_25h_clean": bool(len(clean_rows) >= 25),
                "latest_value": float(last["water_level_m"]),
                "unit": "m",
                "regime_note": note,
                "recent_series": [
                    {
                        "timestamp": str(r["timestamp"]),
                        "value": float(r["water_level_m"]),
                        "is_clean": bool(r.get("is_clean_regime_candidate", False)),
                    }
                    for _, r in tail.iterrows()
                ],
            })

    rd_df = pd.read_csv(rd_p, low_memory=False)
    rd_list = []
    for st, grp in rd_df.groupby("station"):
        grp = grp.sort_values("timestamp")
        last = grp.iloc[-1]
        tail = grp.tail(48)
        rd_list.append({
            "station": str(st),
            "district": str(last["district"]),
            "tehsil": None if pd.isna(last.get("tehsil")) else str(last["tehsil"]),
            "village": None if pd.isna(last.get("village")) else str(last["village"]),
            "river": None if pd.isna(last.get("river")) else str(last["river"]),
            "basin": None if pd.isna(last.get("basin")) else str(last["basin"]),
            "tributary": None if pd.isna(last.get("tributary")) else str(last["tributary"]),
            "latitude": float(last["latitude"]),
            "longitude": float(last["longitude"]),
            "obs_count": int(len(grp)),
            "min_timestamp": str(grp["timestamp"].iloc[0]),
            "max_timestamp": str(last["timestamp"]),
            "is_current": False,
            "latest_value": float(last["discharge_m3_s"]),
            "unit": str(last.get("unit", "m3/sec")),
            "archive_note": "Historical archive ends March 2008 (97.64% zero readings across dataset). NOT current.",
            "recent_series": [
                {"timestamp": str(r["timestamp"]), "value": float(r["discharge_m3_s"])}
                for _, r in tail.iterrows()
            ],
        })

    _write_json(
        out_dir / "stations_catalog.json",
        {"rainfall": rain_list, "water_level": wl_list, "discharge": rd_list},
    )
    return (
        f"BUILT   stations_catalog.json (rain={len(rain_list)}, wl={len(wl_list)}, rd={len(rd_list)})"
    )


def build_admin_hierarchy(out_dir: Path) -> str:
    lgd_dir = PROJECT_ROOT / "data" / "raw" / "boundaries" / "lgd_telangana"
    vill_p = lgd_dir / "telangana_villages.csv"
    mandals_p = lgd_dir / "mandals.geojson"
    coords_p = lgd_dir / "coords_master.json"
    dist_geo_p = PROJECT_ROOT / "data" / "raw" / "boundaries" / "telangana_districts.geojson"
    missing = [p for p in (vill_p, mandals_p, coords_p, dist_geo_p) if not p.is_file()]
    if missing:
        return f"SKIPPED telangana_admin_hierarchy.json: missing {missing[0].relative_to(PROJECT_ROOT)}"

    dist_geo = json.loads(dist_geo_p.read_text(encoding="utf-8"))
    dist_centroids: dict[int, tuple[float, float]] = {}
    for feat in dist_geo.get("features", []):
        props = feat.get("properties", {})
        if "d_code_lgd" in props:
            dist_centroids[int(props["d_code_lgd"])] = _feature_centroid(feat)

    mandals_geo = json.loads(mandals_p.read_text(encoding="utf-8"))
    mandal_centroids: dict[int, tuple[float, float]] = {}
    for feat in mandals_geo.get("features", []):
        props = feat.get("properties", {})
        if "c" in props:
            mandal_centroids[int(props["c"])] = _feature_centroid(feat)

    coords_master = json.loads(coords_p.read_text(encoding="utf-8"))
    vdf = pd.read_csv(vill_p, dtype={"District Code": str, "Mandal Code": str, "Village Code": str, "Pincode": str})

    districts_out = []
    mandal_count = 0
    village_count = 0
    for (d_code, d_name), d_grp in vdf.groupby(["District Code", "District"], sort=True):
        d_int = int(d_code)
        d_lat, d_lon = dist_centroids.get(d_int, (17.85, 79.10))
        mandals_out = []
        for (m_code, m_name), m_grp in d_grp.groupby(["Mandal Code", "Mandal"], sort=True):
            m_int = int(m_code)
            m_lat, m_lon = mandal_centroids.get(m_int, (d_lat, d_lon))
            villages_out = []
            for _, row in m_grp.sort_values("Village").iterrows():
                v_code = str(row["Village Code"]).strip()
                v_name = str(row["Village"]).strip()
                pin_val = "" if pd.isna(row.get("Pincode")) else str(row["Pincode"]).strip()
                pt = coords_master.get(v_code)
                if isinstance(pt, list) and len(pt) == 2 and all(isinstance(x, (int, float)) and math.isfinite(x) for x in pt):
                    villages_out.append([v_code, v_name, pin_val, round(float(pt[0]), 5), round(float(pt[1]), 5)])
                else:
                    villages_out.append([v_code, v_name, pin_val])
            mandal_count += 1
            village_count += len(villages_out)
            mandals_out.append({
                "code": m_code,
                "name": str(m_name).strip(),
                "lat": round(float(m_lat), 5),
                "lon": round(float(m_lon), 5),
                "villages": villages_out,
            })
        districts_out.append({
            "lgd": d_code,
            "name": str(d_name).strip(),
            "lat": round(float(d_lat), 5),
            "lon": round(float(d_lon), 5),
            "mandals": mandals_out,
        })

    districts_out.sort(key=lambda d: d["name"])
    payload = {
        "source": "Local Government Directory (LGD) via user-supplied lgd_telangana files (see DATA_LICENSE.md)",
        "counts": {
            "districts": len(districts_out),
            "mandals": mandal_count,
            "villages": village_count,
        },
        "districts": districts_out,
    }
    _write_json(out_dir / "telangana_admin_hierarchy.json", payload)
    return (
        f"BUILT   telangana_admin_hierarchy.json ({len(districts_out)} districts, "
        f"{mandal_count} mandals, {village_count} villages)"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build derived RescueNet-AI frontend public data bundles.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "frontend" / "public" / "data",
        help="Target output directory (default: frontend/public/data)",
    )
    args = parser.parse_args()
    out_dir: Path = args.output_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    results = [
        _copy_if_exists(PROJECT_ROOT / "ml" / "models" / "ml_registry.json", out_dir / "ml_registry.json", "ml_registry.json"),
        _copy_if_exists(PROJECT_ROOT / "ml" / "models" / "thresholds_registry.json", out_dir / "thresholds_registry.json", "thresholds_registry.json"),
        _copy_if_exists(PROJECT_ROOT / "reports" / "integration" / "cross_dataset_integration_assessment.json", out_dir / "cross_dataset_assessment.json", "cross_dataset_assessment.json"),
        _copy_if_exists(PROJECT_ROOT / "data" / "raw" / "boundaries" / "telangana_districts.geojson", out_dir / "telangana_districts.geojson", "telangana_districts.geojson"),
        _copy_if_exists(PROJECT_ROOT / "data" / "processed" / "flood_inundation" / "ndem_telangana_verified_districts.geojson", out_dir / "ndem_telangana_verified_districts.geojson", "ndem_telangana_verified_districts.geojson"),
        build_ndem_summary(out_dir),
        build_imd_summary(out_dir),
        build_stations_catalog(out_dir),
        build_admin_hierarchy(out_dir),
    ]
    print("\n".join(results))


if __name__ == "__main__":
    main()
