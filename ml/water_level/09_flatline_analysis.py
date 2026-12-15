"""Phase 4: Detailed Flatline Analysis for River Water-Level Dataset (_006).

Identifies consecutive identical readings in the deduplicated, non-conflict _006
series, computes run durations in both observation count and elapsed hours,
distinguishes short natural stability (2-5h) and moderate stability (6-23h)
from suspicious prolonged flatlines (24-167h and >=168h / >=1 week), and
visualizes representative flatline vs dynamic periods.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import FIGURES_WL_DIR, INTERIM_WL_DIR, REPORTS_WL_DIR

sns.set_theme(style="whitegrid", context="notebook")


def categorize_run(n_obs: int) -> str:
    if n_obs == 1:
        return "1_changing"
    if n_obs <= 5:
        return "2_short_stable_2_to_5_obs"
    if n_obs <= 23:
        return "3_moderate_stable_6_to_23_obs"
    if n_obs <= 167:
        return "4_suspicious_24_to_167_obs"
    return "5_severe_flatline_ge_168_obs"


def run_flatline_analysis() -> dict:
    df = pd.read_csv(INTERIM_WL_DIR / "rwl_006_provisional_cleaned.csv", low_memory=False)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values(["station", "timestamp"]).reset_index(drop=True)

    changed = (
        (df["station"] != df["station"].shift(1))
        | (df["water_level_m"] != df["water_level_m"].shift(1))
    )
    df["run_id"] = changed.cumsum()

    runs = (
        df.groupby("run_id", as_index=False)
        .agg(
            station=("station", "first"),
            district=("district", "first"),
            water_level_m=("water_level_m", "first"),
            n_obs=("timestamp", "count"),
            start_ts=("timestamp", "min"),
            end_ts=("timestamp", "max"),
        )
    )
    runs["duration_hours"] = (runs["end_ts"] - runs["start_ts"]).dt.total_seconds() / 3600.0
    runs["category"] = runs["n_obs"].map(categorize_run)

    # Merge run category back to rows for station-level row-share breakdown
    df = df.merge(runs[["run_id", "category"]], on="run_id", how="left")

    cat_summary = (
        runs.groupby("category", as_index=False)
        .agg(
            n_runs=("run_id", "count"),
            total_rows=("n_obs", "sum"),
            median_duration_hr=("duration_hours", "median"),
            max_duration_hr=("duration_hours", "max"),
        )
    )
    cat_summary["pct_of_rows"] = (cat_summary["total_rows"] / len(df) * 100.0).round(2)

    st_cat = (
        df.groupby(["station", "category"])
        .size()
        .unstack(fill_value=0)
        .reset_index()
    )
    st_tot = df.groupby("station", as_index=False).agg(total_rows=("timestamp", "count"))
    st_summary = st_tot.merge(st_cat, on="station", how="left")
    for col in [
        "1_changing",
        "2_short_stable_2_to_5_obs",
        "3_moderate_stable_6_to_23_obs",
        "4_suspicious_24_to_167_obs",
        "5_severe_flatline_ge_168_obs",
    ]:
        if col not in st_summary.columns:
            st_summary[col] = 0
        st_summary[f"pct_{col}"] = (st_summary[col] / st_summary["total_rows"] * 100.0).round(2)
    st_summary["pct_suspicious_ge24"] = (
        st_summary["pct_4_suspicious_24_to_167_obs"] + st_summary["pct_5_severe_flatline_ge_168_obs"]
    ).round(2)
    st_summary = st_summary.sort_values("pct_suspicious_ge24", ascending=False)
    st_summary.to_csv(REPORTS_WL_DIR / "09_flatline_by_station_006.csv", index=False)

    top_runs = runs.sort_values("n_obs", ascending=False).head(30).copy()
    top_runs["start_ts"] = top_runs["start_ts"].astype(str)
    top_runs["end_ts"] = top_runs["end_ts"].astype(str)
    top_runs.to_csv(REPORTS_WL_DIR / "09_flatline_top_runs_006.csv", index=False)

    summary = {
        "total_provisional_clean_rows": int(len(df)),
        "total_runs": int(len(runs)),
        "category_breakdown": cat_summary.to_dict(orient="records"),
        "longest_run": top_runs.iloc[0].to_dict(),
        "stations_gt_50pct_flatline_ge24": st_summary.loc[
            st_summary["pct_suspicious_ge24"] > 50.0, ["station", "pct_suspicious_ge24"]
        ].to_dict(orient="records"),
        "most_dynamic_stations_lt_5pct_flatline": st_summary.loc[
            st_summary["pct_suspicious_ge24"] < 5.0, ["station", "pct_suspicious_ge24"]
        ].to_dict(orient="records"),
    }
    with open(REPORTS_WL_DIR / "09_flatline_summary_006.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # Visualization: Station flatline composition + Representative flatline vs dynamic time-series
    fig, axes = plt.subplots(1, 2, figsize=(17, 8))
    st_plot = st_summary.sort_values("pct_suspicious_ge24", ascending=True)
    y = np.arange(len(st_plot))
    p_short = st_plot["pct_2_short_stable_2_to_5_obs"] + st_plot["pct_3_moderate_stable_6_to_23_obs"]
    p_mod = st_plot["pct_4_suspicious_24_to_167_obs"]
    p_sev = st_plot["pct_5_severe_flatline_ge_168_obs"]

    axes[0].barh(y, st_plot["pct_1_changing"], color="#38a169", label="Changing (1 obs)")
    axes[0].barh(y, p_short, left=st_plot["pct_1_changing"], color="#63b3ed", label="Short/Mod Stable (2-23 obs)")
    axes[0].barh(y, p_mod, left=st_plot["pct_1_changing"] + p_short, color="#dd6b20", label="Suspicious (24-167 obs)")
    axes[0].barh(y, p_sev, left=st_plot["pct_1_changing"] + p_short + p_mod, color="#c53030", label="Severe (>=168 obs)")
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(st_plot["station"], fontsize=8)
    axes[0].set_title("_006 Station Row Composition: Dynamic vs Flatline Runs")
    axes[0].set_xlabel("Percentage of Provisional Clean Rows (%)")
    axes[0].legend(fontsize=8, loc="lower right")

    # Right panel: Representative severe flatline station (Mandamarri) vs dynamic station (Wyra)
    top_st = st_summary.iloc[0]["station"]
    dyn_st = st_summary.iloc[-1]["station"]
    sub_top = df.loc[(df["station"] == top_st) & (df["timestamp"] >= "2023-01-01") & (df["timestamp"] <= "2023-12-31")]
    sub_dyn = df.loc[(df["station"] == dyn_st) & (df["timestamp"] >= "2023-01-01") & (df["timestamp"] <= "2023-12-31")]

    # Center relative to each station's 2023 median so both fit clearly
    axes[1].plot(
        sub_top["timestamp"],
        sub_top["water_level_m"] - sub_top["water_level_m"].median(),
        linewidth=1.0,
        color="#c53030",
        label=f"{top_st} (flatline-heavy, {st_summary.iloc[0]['pct_suspicious_ge24']:.1f}% >=24h)",
    )
    axes[1].plot(
        sub_dyn["timestamp"],
        sub_dyn["water_level_m"] - sub_dyn["water_level_m"].median() + 15.0,
        linewidth=1.0,
        color="#2b6cb0",
        label=f"{dyn_st} (+15m offset, dynamic, {st_summary.iloc[-1]['pct_suspicious_ge24']:.1f}% >=24h)",
    )
    axes[1].set_title("2023 Example: Severe Flatline vs Dynamic Station (Centered)")
    axes[1].set_ylabel("Water Level Deviation (m)")
    axes[1].legend(fontsize=8)

    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "10_flatline_analysis_006.png", dpi=150)
    plt.close(fig)

    print("=== PHASE 4: FLATLINE ANALYSIS (_006) ===")
    print(cat_summary.to_string(index=False))
    print(f"\nLongest run: {summary['longest_run']}")
    return summary


if __name__ == "__main__":
    run_flatline_analysis()
