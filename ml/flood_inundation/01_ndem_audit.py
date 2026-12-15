"""Stage 3 (Dataset 4): Pure-Python Binary Audit of NDEM All-India Flood Inundation Shapefile.

Inspects all 122,388 records directly from .prj, .shx, .dbf, and .shp binary
headers/tables without requiring C-extension GIS libraries. Verifies geometry
type, CRS, attribute fields, gridcode values, bounding-box integrity, duplicates,
and national vs coarse Telangana bounding-box counts.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    PROCESSED_FLOOD_DIR,
    RAW_NDEM_DBF,
    RAW_NDEM_EXTRACTED_SHP,
    RAW_NDEM_PRJ,
    RAW_NDEM_SHP,
    RAW_NDEM_SHX,
    REPORTS_FLOOD_DIR,
    TELANGANA_BBOX_WGS84,
)


def resolve_shp_path() -> Path:
    if RAW_NDEM_SHP.is_file():
        return RAW_NDEM_SHP
    if RAW_NDEM_EXTRACTED_SHP.is_file():
        return RAW_NDEM_EXTRACTED_SHP
    raise FileNotFoundError("Could not find NDEM_All_India_Flood_Innundation_1998_to_2022.shp")


def read_dbf_records(dbf_path: Path) -> pd.DataFrame:
    """Parse dBASE III/IV .dbf file cleanly into a pandas DataFrame."""
    with open(dbf_path, "rb") as f:
        hdr = f.read(32)
        num_records, hdr_len, rec_len = struct.unpack("<IHH", hdr[4:12])
        fields = []
        while True:
            fld = f.read(32)
            if not fld or fld[0] == 0x0D:
                break
            name = fld[:11].split(b"\x00")[0].decode("ascii", errors="replace").strip()
            ftype = chr(fld[11])
            flen = fld[16]
            fdec = fld[17]
            fields.append((name, ftype, flen, fdec))

        f.seek(hdr_len)
        raw_bytes = f.read(num_records * rec_len)

    # Parse fixed-width records cleanly
    rows = []
    for i in range(num_records):
        offset = i * rec_len
        rec = raw_bytes[offset : offset + rec_len]
        if not rec or rec[0:1] == b"*":  # deletion flag
            continue
        pos = 1
        row = {}
        for name, ftype, flen, fdec in fields:
            val_str = rec[pos : pos + flen].decode("ascii", errors="replace").strip()
            pos += flen
            if ftype in ("N", "F"):
                if val_str == "" or val_str == ".":
                    row[name] = np.nan
                elif fdec == 0 and "." not in val_str:
                    row[name] = int(val_str)
                else:
                    row[name] = float(val_str)
            else:
                row[name] = val_str
        rows.append(row)
    return pd.DataFrame(rows)


def read_shp_header(shp_path: Path) -> dict:
    with open(shp_path, "rb") as f:
        hdr = f.read(100)
    file_code = struct.unpack(">I", hdr[0:4])[0]
    file_len_words = struct.unpack(">I", hdr[24:28])[0]
    version, shape_type = struct.unpack("<II", hdr[28:36])
    xmin, ymin, xmax, ymax = struct.unpack("<4d", hdr[36:68])
    return {
        "file_code": int(file_code),
        "file_bytes_reported": int(file_len_words * 2),
        "file_bytes_actual": int(shp_path.stat().st_size),
        "version": int(version),
        "shape_type_code": int(shape_type),
        "shape_type_name": "Polygon" if shape_type == 5 else f"Other({shape_type})",
        "bbox_wgs84": [float(xmin), float(ymin), float(xmax), float(ymax)],
    }


def main() -> None:
    shp_path = resolve_shp_path()
    prj_text = RAW_NDEM_PRJ.read_text(encoding="utf-8", errors="replace").strip()
    shp_hdr = read_shp_header(shp_path)
    shx_records = (RAW_NDEM_SHX.stat().st_size - 100) // 8

    df = read_dbf_records(RAW_NDEM_DBF)
    df["record_index"] = np.arange(len(df), dtype=int)

    # Geometry & attribute integrity checks
    invalid_bbox = int(((df["xmin"] > df["xmax"]) | (df["ymin"] > df["ymax"])).sum())
    dup_id = int(df["id"].duplicated().sum())
    dup_bbox = int(df.duplicated(subset=["xmin", "ymin", "xmax", "ymax"]).sum())
    missing_vals = {c: int(df[c].isna().sum()) for c in df.columns if c != "record_index"}
    gridcode_counts = {str(k): int(v) for k, v in df["gridcode"].value_counts(dropna=False).to_dict().items()}

    # Approximate width/height (deg) & area estimate (km^2)
    df["centroid_lon"] = 0.5 * (df["xmin"] + df["xmax"])
    df["centroid_lat"] = 0.5 * (df["ymin"] + df["ymax"])
    km_per_deg_lat = 111.32
    km_per_deg_lon = 111.32 * np.cos(np.radians(df["centroid_lat"]))
    df["bbox_width_km"] = (df["xmax"] - df["xmin"]) * km_per_deg_lon
    df["bbox_height_km"] = (df["ymax"] - df["ymin"]) * km_per_deg_lat
    df["bbox_area_km2"] = df["bbox_width_km"] * df["bbox_height_km"]

    # Coarse Telangana bounding-box intersection check
    b = TELANGANA_BBOX_WGS84
    in_tg_bbox = (
        (df["xmax"] >= b["lon_min"])
        & (df["xmin"] <= b["lon_max"])
        & (df["ymax"] >= b["lat_min"])
        & (df["ymin"] <= b["lat_max"])
    )
    tg_df = df[in_tg_bbox].copy().reset_index(drop=True)
    tg_df["spatial_filter_type"] = "coarse_telangana_wgs84_bbox_only"

    tg_csv_path = PROCESSED_FLOOD_DIR / "ndem_telangana_bbox_candidates.csv"
    tg_df.to_csv(tg_csv_path, index=False)

    audit = {
        "raw_shapefile": str(shp_path),
        "prj_crs": prj_text,
        "shp_header": shp_hdr,
        "shx_record_count": int(shx_records),
        "dbf_record_count": int(len(df)),
        "shx_dbf_match": bool(shx_records == len(df)),
        "attribute_columns": [c for c in df.columns if c not in ("record_index", "centroid_lon", "centroid_lat", "bbox_width_km", "bbox_height_km", "bbox_area_km2")],
        "has_event_dates": False,
        "has_flood_depths": False,
        "has_district_or_state_column": False,
        "missing_values": missing_vals,
        "gridcode_value_counts": gridcode_counts,
        "duplicate_id_count": dup_id,
        "duplicate_bbox_count": dup_bbox,
        "invalid_bbox_count": invalid_bbox,
        "national_bbox_area_km2_stats": {
            "min": float(df["bbox_area_km2"].min()),
            "median": float(df["bbox_area_km2"].median()),
            "mean": float(df["bbox_area_km2"].mean()),
            "p95": float(df["bbox_area_km2"].quantile(0.95)),
            "max": float(df["bbox_area_km2"].max()),
        },
        "telangana_coarse_bbox_wgs84": b,
        "telangana_bbox_candidate_count": int(len(tg_df)),
        "telangana_bbox_candidate_pct": round(100.0 * len(tg_df) / len(df), 3),
        "telangana_candidate_bbox_area_km2_sum": float(tg_df["bbox_area_km2"].sum()),
        "blocker_note": (
            "Authoritative Telangana district boundary shapefile/GeoJSON is missing from data/raw/boundaries/. "
            "Candidate polygons inside [77.20..81.85E, 15.80..19.95N] include bordering portions of Andhra Pradesh, "
            "Maharashtra, Chhattisgarh, and Karnataka and MUST NOT be reported as official district flood counts."
        ),
    }

    with open(REPORTS_FLOOD_DIR / "ndem_audit_summary.json", "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)

    print("=== NDEM FLOOD INUNDATION AUDIT COMPLETE ===")
    print(json.dumps({
        "dbf_records": audit["dbf_record_count"],
        "shx_match": audit["shx_dbf_match"],
        "shape_type": shp_hdr["shape_type_name"],
        "gridcode_counts": gridcode_counts,
        "duplicate_ids": dup_id,
        "telangana_bbox_candidates": audit["telangana_bbox_candidate_count"],
    }, indent=2))


if __name__ == "__main__":
    main()
