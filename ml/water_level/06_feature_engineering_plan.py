"""Phase 6: Feature Engineering Plan & Data-Support Verification (_006 & _007).

Does NOT train any models. Evaluates empirically on the provisional cleaned
water-level datasets which candidate features are supported by actual timestamp
continuity, station variance, and metadata completeness.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import INTERIM_WL_DIR, METRICS_WL_DIR


def assess_feature_support(tag: str) -> tuple[dict, pd.DataFrame]:
    path = INTERIM_WL_DIR / f"rwl_{tag}_provisional_cleaned.csv"
    df = pd.read_csv(path, low_memory=False)
    df["timestamp"] = pd.to_datetime(df["timestamp"])

    # Exact timestamp availability check for lags (t-1h, t-3h, t-6h, t-24h) and targets (t+1h, t+3h, t+6h)
    idx = df.set_index(["station", "timestamp"])["water_level_m"]

    avail = pd.DataFrame({"station": df["station"], "timestamp": df["timestamp"]})
    for h in (-24, -6, -3, -2, -1, 1, 3, 6):
        shifted = df["timestamp"] + pd.Timedelta(hours=h)
        vals = df.set_index([df["station"], shifted]).index.map(idx)
        avail[f"h_{h:+d}"] = vals.notna()

    avail["has_non_flatline_curr"] = ~df["flag_flatline_ge_24h"]
    avail["has_no_10m_jump_1h"] = ~df["flag_clean_jump_gt_10m_1h"]

    station_support = (
        avail.groupby("station", as_index=False)
        .agg(
            n_clean_obs=("timestamp", "count"),
            pct_has_lag_1h=("h_-1", lambda s: round(float(s.mean() * 100.0), 2)),
            pct_has_lag_3h=("h_-3", lambda s: round(float(s.mean() * 100.0), 2)),
            pct_has_lag_6h=("h_-6", lambda s: round(float(s.mean() * 100.0), 2)),
            pct_has_lag_24h=("h_-24", lambda s: round(float(s.mean() * 100.0), 2)),
            pct_has_target_1h=("h_+1", lambda s: round(float(s.mean() * 100.0), 2)),
            pct_has_target_3h=("h_+3", lambda s: round(float(s.mean() * 100.0), 2)),
            pct_has_target_6h=("h_+6", lambda s: round(float(s.mean() * 100.0), 2)),
            pct_non_flatline=("has_non_flatline_curr", lambda s: round(float(s.mean() * 100.0), 2)),
        )
        .sort_values("n_clean_obs", ascending=False)
    )
    station_support.to_csv(METRICS_WL_DIR / f"06_feature_availability_{tag}.csv", index=False)

    # Check column variance / usability
    constant_cols = [c for c in df.columns if df[c].nunique(dropna=False) <= 1]

    summary = {
        "dataset_tag": tag,
        "provisional_clean_rows": int(len(df)),
        "overall_availability_pct": {
            "lag_1h": round(float(avail["h_-1"].mean() * 100.0), 2),
            "lag_2h": round(float(avail["h_-2"].mean() * 100.0), 2),
            "lag_3h": round(float(avail["h_-3"].mean() * 100.0), 2),
            "lag_6h": round(float(avail["h_-6"].mean() * 100.0), 2),
            "lag_24h": round(float(avail["h_-24"].mean() * 100.0), 2),
            "target_1h": round(float(avail["h_+1"].mean() * 100.0), 2),
            "target_3h": round(float(avail["h_+3"].mean() * 100.0), 2),
            "target_6h": round(float(avail["h_+6"].mean() * 100.0), 2),
            "non_flatline_rows": round(float(avail["has_non_flatline_curr"].mean() * 100.0), 2),
        },
        "zero_variance_or_unusable_cols": constant_cols,
    }
    return summary, station_support


def main() -> None:
    s6, _ = assess_feature_support("006")
    s7, _ = assess_feature_support("007")

    feature_plan = {
        "data_support_summary": {"006": s6, "007": s7},
        "recommended_features": {
            "lag_features": [
                "wl_current (at timestamp t)",
                "wl_lag_1h, wl_lag_2h, wl_lag_3h, wl_lag_6h, wl_lag_12h, wl_lag_24h (exact timestamp lookups <= t)",
                "has_lag_1h, has_lag_3h, has_lag_6h, has_lag_24h (availability flags)",
            ],
            "change_and_rate_of_rise_features": [
                "wl_diff_1h = wl(t) - wl(t-1h) (only when both share the same datum regime)",
                "wl_diff_3h = wl(t) - wl(t-3h)",
                "rate_of_rise_3h = wl_diff_3h / 3.0 (meters/hour)",
                "wl_acceleration_1h = wl_diff_1h(t) - wl_diff_1h(t-1h)",
            ],
            "rolling_window_features_strictly_le_t": [
                "wl_rolling_mean_6h, wl_rolling_max_6h, wl_rolling_min_6h, wl_rolling_std_6h",
                "wl_rolling_mean_24h, wl_rolling_max_24h, wl_rolling_obs_count_24h",
            ],
            "station_and_temporal_features": [
                "wl_deviation_from_train_station_median (fit strictly on Train split)",
                "hour_sin, hour_cos, month_sin, month_cos, is_sw_monsoon_jun_sep",
                "station, district, latitude, longitude, mean_sea_level (plus basin when _006 and _007 are combined)",
            ],
            "excluded_non_informative_columns": [
                "rl_of_zero_gauge (constant 0 across all rows in both datasets)",
                "is_discharge_data_available (constant 'No' across all rows)",
                "block, village, subtributary, sub_subtributary (100% '-')",
                "river, basin, tributary within _006 alone (constant 'Godavari'/'Godavari'/'Wardha')",
            ],
        },
        "critical_prerequisites_before_modeling": [
            "Harmonize or mask gauge-depth (<5m) vs MSL-stage regimes per station before computing wl_diff or rolling features.",
            "Exclude or isolate >=24h flatlines from target definitions so models do not learn artificial zero-change persistence on stuck sensors.",
            "Do NOT interpret raw water level alone as flood risk; verified flood thresholds (warning/danger levels) or flood-event labels are currently absent.",
        ],
    }

    with open(METRICS_WL_DIR / "06_feature_engineering_plan.json", "w", encoding="utf-8") as f:
        json.dump(feature_plan, f, indent=2)

    print("=== PHASE 6: FEATURE ENGINEERING SUPPORT CHECK COMPLETE ===")
    for tag, s in [("006", s6), ("007", s7)]:
        print(f"Dataset {tag} ({s['provisional_clean_rows']:,} clean rows): {s['overall_availability_pct']}")


if __name__ == "__main__":
    main()
