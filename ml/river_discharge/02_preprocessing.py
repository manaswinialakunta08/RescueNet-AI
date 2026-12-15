"""Phase 2: Reproducible Data Cleaning & Preprocessing (River Discharge Manual Daily).

Reads raw CSV (without modifying it), standardizes column names, converts '-'
metadata placeholders to NaN, normalizes Local River casing, sorts chronologically
within each station, validates units (m3/sec), adds conservative audit flags
without deleting legitimate high-flow events, and exports cleaned datasets.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    DISCHARGE_UNIT,
    INTERIM_RD_DIR,
    PROCESSED_RD_DIR,
    RAW_DISCHARGE_PATH,
    REPORTS_RD_DIR,
    STANDARD_RD_COLUMN_MAP,
    TIMESTAMP_FORMAT,
)


def main() -> None:
    raw = pd.read_csv(RAW_DISCHARGE_PATH)
    df = raw.rename(columns=STANDARD_RD_COLUMN_MAP).copy()

    # Parse timestamps and calendar dates
    df["timestamp"] = pd.to_datetime(df["timestamp_raw"], format=TIMESTAMP_FORMAT, errors="raise")
    df["obs_date"] = df["timestamp"].dt.normalize()
    df["obs_time"] = df["timestamp"].dt.strftime("%H:%M")
    df["unit"] = DISCHARGE_UNIT

    # Standardize '-' placeholders in optional administrative/hydrological string columns
    dash_cols = ["tributary", "subtributary", "sub_subtributary", "local_river", "block", "village"]
    dash_converted = {}
    for c in dash_cols:
        s = df[c].astype(str).str.strip()
        cnt = int((s == "-").sum())
        dash_converted[c] = cnt
        df[c] = s.replace("-", np.nan)

    # Normalize lowercase 'krishna' typo in local_river -> 'Krishna'
    lowercase_krishna = int((df["local_river"] == "krishna").sum())
    df.loc[df["local_river"] == "krishna", "local_river"] = "Krishna"

    # Sort chronologically within each station
    df = df.sort_values(["station", "obs_date", "timestamp"]).reset_index(drop=True)

    # Re-verify zero duplicates / zero conflicts / zero negative values
    dup_rows = int(df.duplicated(subset=[c for c in df.columns if c not in ("sl_no",)]).sum())
    conflict_st_date = int((df.groupby(["station", "obs_date"])["discharge_m3_s"].nunique() > 1).sum())
    negative_rows = int((df["discharge_m3_s"] < 0).sum())
    assert dup_rows == 0, f"Unexpected duplicates: {dup_rows}"
    assert conflict_st_date == 0, f"Unexpected station-date conflicts: {conflict_st_date}"
    assert negative_rows == 0, f"Unexpected negative discharge rows: {negative_rows}"

    # Compute exact station-wise interval gaps (days)
    df["days_since_prev_obs"] = df.groupby("station")["obs_date"].diff().dt.days
    df["days_to_next_obs"] = df.groupby("station")["obs_date"].shift(-1).sub(df["obs_date"]).dt.days

    # Conservative quality & suitability flags (NO blind deletion of extreme flows!)
    df["flag_zero_discharge"] = df["discharge_m3_s"] == 0.0
    df["flag_high_discharge_candidate"] = df["discharge_m3_s"] >= 50.0
    df["flag_time_0803_typo"] = df["obs_time"] == "08:03"
    df["flag_offseason_march2008_pulse"] = (
        (df["station"] == "BAYYARAM")
        & (df["obs_date"].isin(pd.to_datetime(["2008-03-24", "2008-03-25"])))
        & (df["discharge_m3_s"] > 0.0)
    )

    sparse_stations = {"BUTARAM", "MANDALAPADU", "MANGAPET", "PRODDATUR"}
    all_zero_stations = {"BUTARAM", "PRODDATUR", "VARDHAMANKOT"}
    daily_stations = {"BAYYARAM", "VARDHAMANKOT"}

    df["flag_sparse_monthly_station"] = df["station"].isin(sparse_stations)
    df["flag_all_zero_station"] = df["station"].isin(all_zero_stations)
    df["is_daily_monitoring_station"] = df["station"].isin(daily_stations)
    df["is_nonzero_daily_station"] = df["station"] == "BAYYARAM"

    # Drop completely empty columns? Preserve all standardized columns for traceability,
    # and explicitly document 100%-empty placeholder fields in reports.
    cleaned_path = PROCESSED_RD_DIR / "river_discharge_cleaned.csv"
    df.to_csv(cleaned_path, index=False)

    daily_df = df[df["is_daily_monitoring_station"]].copy().reset_index(drop=True)
    daily_df.to_csv(PROCESSED_RD_DIR / "river_discharge_daily_stations.csv", index=False)

    bayyaram_df = df[df["is_nonzero_daily_station"]].copy().reset_index(drop=True)
    bayyaram_df.to_csv(PROCESSED_RD_DIR / "river_discharge_bayyaram_cleaned.csv", index=False)

    # Audit file for positive/flagged events
    audit_events = df[
        (df["discharge_m3_s"] > 0.0) | df["flag_high_discharge_candidate"] | df["flag_offseason_march2008_pulse"]
    ].copy()
    audit_events.to_csv(INTERIM_RD_DIR / "02_flagged_positive_events_audit.csv", index=False)

    summary = {
        "raw_rows": int(len(raw)),
        "cleaned_rows": int(len(df)),
        "rows_removed": 0,
        "exact_duplicates_found": dup_rows,
        "conflicting_station_date_found": conflict_st_date,
        "negative_discharge_found": negative_rows,
        "dash_placeholders_converted_to_nan": dash_converted,
        "lowercase_krishna_standardized": lowercase_krishna,
        "flag_counts": {
            "flag_zero_discharge": int(df["flag_zero_discharge"].sum()),
            "positive_discharge_rows": int((~df["flag_zero_discharge"]).sum()),
            "flag_high_discharge_candidate_ge50": int(df["flag_high_discharge_candidate"].sum()),
            "flag_time_0803_typo": int(df["flag_time_0803_typo"].sum()),
            "flag_offseason_march2008_pulse": int(df["flag_offseason_march2008_pulse"].sum()),
            "flag_sparse_monthly_station": int(df["flag_sparse_monthly_station"].sum()),
            "flag_all_zero_station": int(df["flag_all_zero_station"].sum()),
            "is_daily_monitoring_station": int(df["is_daily_monitoring_station"].sum()),
            "is_nonzero_daily_station_bayyaram": int(df["is_nonzero_daily_station"].sum()),
        },
        "output_files": {
            "cleaned_all": str(cleaned_path),
            "daily_stations": str(PROCESSED_RD_DIR / "river_discharge_daily_stations.csv"),
            "bayyaram_only": str(PROCESSED_RD_DIR / "river_discharge_bayyaram_cleaned.csv"),
        },
    }
    with open(REPORTS_RD_DIR / "02_preprocessing_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=== PHASE 2 PREPROCESSING COMPLETE ===")
    print(json.dumps(summary["flag_counts"], indent=2))


if __name__ == "__main__":
    main()
