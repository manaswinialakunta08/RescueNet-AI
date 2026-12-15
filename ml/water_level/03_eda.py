"""Phase 3: Exploratory Data Analysis (EDA) for Water-Level Datasets (_006 & _007).

Uses quality-checked interim tables (without altering raw CSVs) to analyze:
- Water-level distributions (raw bounded vs extreme spikes)
- Station-wise distributions and comparison with MeanSeaLevel metadata
- Temporal trends, monthly, and seasonal patterns (2021-2025)
- Missing-data, flatlines, conflicts, and outlier patterns
- Station-wise measurement frequency and coverage

Saves structured EDA tables to reports/metrics/water_level/ and figures to
reports/figures/water_level/.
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
from config import FIGURES_WL_DIR, INTERIM_WL_DIR, METRICS_WL_DIR

sns.set_theme(style="whitegrid", context="notebook")


def assign_season(month: int) -> str:
    if month in (1, 2):
        return "Winter (Jan-Feb)"
    if month in (3, 4, 5):
        return "Pre-Monsoon (Mar-May)"
    if month in (6, 7, 8, 9):
        return "SW Monsoon (Jun-Sep)"
    return "Post-Monsoon (Oct-Dec)"


def load_qc(tag: str) -> pd.DataFrame:
    df = pd.read_csv(INTERIM_WL_DIR / f"rwl_{tag}_quality_checked.csv", low_memory=False)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["year"] = df["timestamp"].dt.year
    df["month"] = df["timestamp"].dt.month
    df["year_month"] = df["timestamp"].dt.to_period("M").astype(str)
    df["season"] = df["month"].map(assign_season)
    return df


def run_eda() -> None:
    df6 = load_qc("006")
    df7 = load_qc("007")

    # Non-duplicate, non-conflict, finite <= 10,000m working view for readable distribution/trend plots
    # (extreme spikes and conflicts are explicitly quantified and plotted separately)
    clean6 = df6.loc[
        (~df6["flag_exact_duplicate_drop_candidate"])
        & (~df6["flag_conflicting_station_ts"])
        & (df6["water_level_m"].notna())
        & (df6["water_level_m"] <= 10000.0)
    ].copy()
    clean7 = df7.loc[
        (~df7["flag_exact_duplicate_drop_candidate"])
        & (~df7["flag_conflicting_station_ts"])
        & (df7["water_level_m"].notna())
        & (df7["water_level_m"] <= 10000.0)
    ].copy()

    # Station-level summary for _006 & _007 (including quality rates & datum comparison)
    st_summaries = {}
    for tag, full_df, cl_df in [("006", df6, clean6), ("007", df7, clean7)]:
        q_rates = (
            full_df.groupby("Station" if "Station" in full_df.columns else "station", as_index=False)
            .agg(
                raw_rows=("sl_no", "count"),
                exact_dup_pct=("flag_exact_duplicate_drop_candidate", lambda s: float(s.mean() * 100.0)),
                conflict_pct=("flag_conflicting_station_ts", lambda s: float(s.mean() * 100.0)),
                missing_wl_pct=("flag_missing_wl", lambda s: float(s.mean() * 100.0)),
                sub_1m_pct=("flag_sub_1m_wl", lambda s: float(s.mean() * 100.0)),
                lt_5m_pct=("flag_lt_5m_wl", lambda s: float(s.mean() * 100.0)),
                band_950_1050_pct=("flag_sentinel_approx_999_to_1025", lambda s: float(s.mean() * 100.0)),
                jump_gt10m_count=("flag_jump_gt_10m_1h", "sum"),
                mean_sea_level=("mean_sea_level", "first"),
                district=("district", "first"),
            )
        )
        # Station clean stats + unique timestamp frequency
        st_clean = (
            cl_df.groupby("station", as_index=False)
            .agg(
                clean_rows=("water_level_m", "count"),
                wl_min=("water_level_m", "min"),
                wl_q25=("water_level_m", lambda s: float(s.quantile(0.25))),
                wl_median=("water_level_m", "median"),
                wl_mean=("water_level_m", "mean"),
                wl_q75=("water_level_m", lambda s: float(s.quantile(0.75))),
                wl_max=("water_level_m", "max"),
                wl_std=("water_level_m", "std"),
                first_ts=("timestamp", "min"),
                last_ts=("timestamp", "max"),
            )
        )
        # Exact 1h interval share on unique timestamps
        uniq_ts = full_df[["station", "timestamp"]].drop_duplicates().sort_values(["station", "timestamp"])
        uniq_ts["dt_hr"] = uniq_ts.groupby("station")["timestamp"].diff().dt.total_seconds() / 3600.0
        freq_df = (
            uniq_ts.groupby("station", as_index=False)
            .agg(
                unique_ts=("timestamp", "count"),
                exact_1h_pct=("dt_hr", lambda s: float((s.dropna() == 1.0).mean() * 100.0)),
                gap_gt1h_pct=("dt_hr", lambda s: float((s.dropna() > 1.0).mean() * 100.0)),
            )
        )
        merged = q_rates.merge(st_clean, on="station", how="left").merge(freq_df, on="station", how="left")
        merged["span_hours"] = ((merged["last_ts"] - merged["first_ts"]).dt.total_seconds() / 3600.0) + 1.0
        merged["coverage_pct"] = (merged["unique_ts"] / merged["span_hours"] * 100.0).round(2)
        merged["median_minus_msl"] = (merged["wl_median"] - merged["mean_sea_level"]).round(3)
        merged = merged.sort_values("wl_median", ascending=False)
        merged.to_csv(METRICS_WL_DIR / f"03_eda_station_summary_{tag}.csv", index=False)
        st_summaries[tag] = merged

    # Monthly & Seasonal summaries (plus deviation from station median for _006)
    clean6["wl_dev_from_station_med"] = clean6["water_level_m"] - clean6.groupby("station")["water_level_m"].transform("median")
    clean7["wl_dev_from_station_med"] = clean7["water_level_m"] - clean7.groupby("station")["water_level_m"].transform("median")

    for tag, cl_df in [("006", clean6), ("007", clean7)]:
        m_df = (
            cl_df.groupby("year_month", as_index=False)
            .agg(
                n_obs=("water_level_m", "count"),
                active_stations=("station", "nunique"),
                wl_median=("water_level_m", "median"),
                wl_mean=("water_level_m", "mean"),
                dev_median=("wl_dev_from_station_med", "median"),
                lt_5m_pct=("water_level_m", lambda s: float((s < 5.0).mean() * 100.0)),
            )
            .sort_values("year_month")
        )
        m_df.to_csv(METRICS_WL_DIR / f"03_eda_monthly_{tag}.csv", index=False)

        s_df = (
            cl_df.groupby("season", as_index=False)
            .agg(
                n_obs=("water_level_m", "count"),
                wl_median=("water_level_m", "median"),
                wl_mean=("water_level_m", "mean"),
                dev_median=("wl_dev_from_station_med", "median"),
                dev_q75=("wl_dev_from_station_med", lambda s: float(s.quantile(0.75))),
                lt_5m_pct=("water_level_m", lambda s: float((s < 5.0).mean() * 100.0)),
            )
        )
        s_df.to_csv(METRICS_WL_DIR / f"03_eda_seasonal_{tag}.csv", index=False)

    # ==================== VISUALIZATIONS ====================
    # Fig 1: Water-level distributions (_006 vs _007)
    fig, axes = plt.subplots(1, 3, figsize=(17, 5))
    axes[0].hist(clean6["water_level_m"], bins=60, color="#2b6cb0", edgecolor="white")
    axes[0].set_title("_006 Clean <=10,000m (n={:,})\n(2 spikes at 7.43e9 excluded)".format(len(clean6)))
    axes[0].set_xlabel("Water Level (m)")
    axes[0].set_ylabel("Count")

    axes[1].hist(clean6.loc[clean6["water_level_m"] < 20.0, "water_level_m"], bins=50, color="#38a169", edgecolor="white")
    axes[1].set_title("_006 Low-Value Zoom (< 20 m)")
    axes[1].set_xlabel("Water Level (m)")
    axes[1].set_ylabel("Count")

    axes[2].hist(clean7["water_level_m"], bins=60, color="#dd6b20", edgecolor="white")
    axes[2].set_title("_007 Poduttur Clean (n={:,})\nBimodal: <5m vs ~539m".format(len(clean7)))
    axes[2].set_xlabel("Water Level (m)")
    axes[2].set_ylabel("Count")

    fig.suptitle("River Water-Level Distributions (_006 and _007)", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "01_wl_distribution_006_007.png", dpi=150)
    plt.close(fig)

    # Fig 2: Station-wise comparison vs MeanSeaLevel (_006)
    st6 = st_summaries["006"].sort_values("wl_median", ascending=True)
    fig, axes = plt.subplots(1, 2, figsize=(16, 9), sharey=True)
    y_pos = np.arange(len(st6))
    axes[0].barh(y_pos - 0.18, st6["wl_median"], height=0.35, color="#2b6cb0", label="Observed Median (m)")
    axes[0].barh(y_pos + 0.18, st6["mean_sea_level"], height=0.35, color="#a0aec0", label="Station MeanSeaLevel (m)")
    axes[0].set_yticks(y_pos)
    axes[0].set_yticklabels(st6["station"], fontsize=8)
    axes[0].set_title("_006 Station Median Water Level vs MeanSeaLevel")
    axes[0].set_xlabel("Meters")
    axes[0].legend()

    axes[1].barh(y_pos, st6["lt_5m_pct"], color="#e53e3e")
    axes[1].set_title("% of Station Readings < 5 m (Potential Gauge-Depth / Datum Drop)")
    axes[1].set_xlabel("% of Raw Records < 5 m")

    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "02_station_comparison_006.png", dpi=150)
    plt.close(fig)

    # Fig 3: Water-level trends over time (_006 top stations + _007 Poduttur daily median)
    fig, axes = plt.subplots(2, 1, figsize=(15, 8))
    m6 = pd.read_csv(METRICS_WL_DIR / "03_eda_monthly_006.csv")
    m7 = pd.read_csv(METRICS_WL_DIR / "03_eda_monthly_007.csv")
    x6 = np.arange(len(m6))
    axes[0].plot(x6, m6["dev_median"], marker="o", color="#2b6cb0", label="Median Deviation from Station Median (m)")
    axes[0].set_xticks(x6[::3])
    axes[0].set_xticklabels(m6["year_month"].iloc[::3], rotation=35, ha="right", fontsize=8)
    axes[0].set_title("_006 Network Monthly Median Deviation from Station Baseline (2021-2025)")
    axes[0].set_ylabel("Meters")
    axes[0].legend()

    daily7 = clean7.assign(date=clean7["timestamp"].dt.date).groupby("date", as_index=False)["water_level_m"].median()
    daily7["date"] = pd.to_datetime(daily7["date"])
    axes[1].plot(daily7["date"], daily7["water_level_m"], linewidth=0.9, color="#dd6b20")
    axes[1].set_title("_007 Poduttur Daily Median Water Level Over Time (Shows Multi-Regime Datum Shifts)")
    axes[1].set_ylabel("Water Level (m)")
    axes[1].set_xlabel("Date")

    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "03_wl_trends_over_time.png", dpi=150)
    plt.close(fig)

    # Fig 4: Monthly & seasonal patterns (deviation from station median & <5m share)
    fig, axes = plt.subplots(1, 2, figsize=(15, 5))
    s6 = pd.read_csv(METRICS_WL_DIR / "03_eda_seasonal_006.csv")
    s7 = pd.read_csv(METRICS_WL_DIR / "03_eda_seasonal_007.csv")
    sns.barplot(data=s6, x="season", y="dev_q75", ax=axes[0], color="#319795")
    axes[0].set_title("_006 Seasonal 75th-Pct Rise Above Station Median (m)")
    axes[0].tick_params(axis="x", rotation=15)
    axes[0].set_ylabel("Meters Above Station Median")

    sns.barplot(data=s7, x="season", y="wl_median", ax=axes[1], color="#dd6b20")
    axes[1].set_title("_007 Poduttur Seasonal Median Water Level (m)")
    axes[1].tick_params(axis="x", rotation=15)
    axes[1].set_ylabel("Median Water Level (m)")

    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "04_monthly_and_seasonal_patterns.png", dpi=150)
    plt.close(fig)

    # Fig 5: Missing-data & quality issues by station (_006)
    st6_q = st_summaries["006"].sort_values("conflict_pct", ascending=True)
    fig, axes = plt.subplots(1, 2, figsize=(16, 9), sharey=True)
    y_q = np.arange(len(st6_q))
    axes[0].barh(y_q - 0.18, st6_q["exact_dup_pct"], height=0.35, label="Exact Dup %", color="#4a5568")
    axes[0].barh(y_q + 0.18, st6_q["conflict_pct"], height=0.35, label="Conflict %", color="#e53e3e")
    axes[0].set_yticks(y_q)
    axes[0].set_yticklabels(st6_q["station"], fontsize=8)
    axes[0].set_title("_006 Duplicate & Conflicting Timestamp Rates (%)")
    axes[0].set_xlabel("Percentage of Raw Rows (%)")
    axes[0].legend()

    axes[1].barh(y_q, st6_q["missing_wl_pct"], color="#805ad5")
    axes[1].set_title("_006 Missing (NaN) Water Level Rate (%)")
    axes[1].set_xlabel("Percentage of Raw Rows (%)")

    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "05_missing_and_quality_analysis.png", dpi=150)
    plt.close(fig)

    # Fig 6: Outlier analysis (950-1050m band & >10m 1h jumps)
    st6_o = st_summaries["006"].sort_values("jump_gt10m_count", ascending=True)
    fig, axes = plt.subplots(1, 2, figsize=(16, 9), sharey=True)
    y_o = np.arange(len(st6_o))
    axes[0].barh(y_o, st6_o["jump_gt10m_count"], color="#d69e2e")
    axes[0].set_yticks(y_o)
    axes[0].set_yticklabels(st6_o["station"], fontsize=8)
    axes[0].set_title("_006 Count of 1-Hour Jumps |ΔWL| > 10 m")
    axes[0].set_xlabel("Count of 1h Jumps > 10 m")

    axes[1].barh(y_o, st6_o["band_950_1050_pct"], color="#c53030")
    axes[1].set_title("_006 Share of Readings in 950-1,050 m Band (%)")
    axes[1].set_xlabel("Percentage of Raw Rows (%)")

    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "06_outlier_analysis.png", dpi=150)
    plt.close(fig)

    # Fig 7: Station measurement frequency & temporal coverage (_006 + Poduttur)
    comb_freq = pd.concat(
        [
            st_summaries["006"][["station", "unique_ts", "exact_1h_pct", "coverage_pct"]].assign(dataset="_006"),
            st_summaries["007"][["station", "unique_ts", "exact_1h_pct", "coverage_pct"]].assign(dataset="_007"),
        ],
        ignore_index=True,
    ).sort_values("coverage_pct", ascending=True)

    fig, axes = plt.subplots(1, 2, figsize=(16, 9), sharey=True)
    bar_c = ["#dd6b20" if d == "_007" else "#3182ce" for d in comb_freq["dataset"]]
    axes[0].barh(comb_freq["station"], comb_freq["coverage_pct"], color=bar_c)
    axes[0].set_title("Temporal Coverage (% of Span Hours Recorded)")
    axes[0].set_xlabel("Coverage (%)")

    axes[1].barh(comb_freq["station"], comb_freq["exact_1h_pct"], color=bar_c)
    axes[1].set_title("Share of Consecutive Intervals == 1 Hour (%)")
    axes[1].set_xlabel("Exact 1h Intervals (%)")

    fig.suptitle("Station Measurement Frequency (Blue = _006 [26 stations], Orange = _007 [Poduttur])", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "07_station_measurement_frequency.png", dpi=150)
    plt.close(fig)

    eda_json = {
        "clean_006_rows": int(len(clean6)),
        "clean_007_rows": int(len(clean7)),
        "seasonal_006": pd.read_csv(METRICS_WL_DIR / "03_eda_seasonal_006.csv").to_dict(orient="records"),
        "seasonal_007": pd.read_csv(METRICS_WL_DIR / "03_eda_seasonal_007.csv").to_dict(orient="records"),
    }
    with open(METRICS_WL_DIR / "03_eda_summary.json", "w", encoding="utf-8") as f:
        json.dump(eda_json, f, indent=2)

    print("=== PHASE 3 EDA COMPLETE ===")
    print(f"Clean (non-dup, non-conflict, <=10,000m) rows: _006={len(clean6):,}, _007={len(clean7):,}")
    print(f"Saved 7 figures to {FIGURES_WL_DIR} and station/monthly/seasonal tables to {METRICS_WL_DIR}")


if __name__ == "__main__":
    run_eda()
