"""Phase 3: Exploratory Data Analysis (River Discharge Manual Daily).

Analyzes overall & positive-only discharge distributions, station differences,
monthly/seasonal/yearly trends, observation gaps, daily discharge variations (ΔQ),
and correlations. Generates tables and visualizations in reports/river_discharge/.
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
from config import FIGURES_RD_DIR, PROCESSED_RD_DIR, REPORTS_RD_DIR

sns.set_theme(style="whitegrid", context="notebook")


def main() -> None:
    df = pd.read_csv(PROCESSED_RD_DIR / "river_discharge_cleaned.csv", low_memory=False)
    df["obs_date"] = pd.to_datetime(df["obs_date"])
    df["year"] = df["obs_date"].dt.year
    df["month"] = df["obs_date"].dt.month
    df["season"] = df["month"].map(
        lambda m: (
            "SW_Monsoon_Jun_Sep" if m in (6, 7, 8, 9)
            else "NE_Monsoon_Oct_Dec" if m in (10, 11, 12)
            else "Winter_Jan_Feb" if m in (1, 2)
            else "Summer_Mar_May"
        )
    )

    bay = df[df["station"] == "BAYYARAM"].sort_values("obs_date").copy()
    bay["prev_q"] = bay["discharge_m3_s"].shift(1)
    bay["next_q"] = bay["discharge_m3_s"].shift(-1)
    bay_consec = bay[bay["days_since_prev_obs"] == 1.0].copy()
    bay_consec["delta_1d"] = bay_consec["discharge_m3_s"] - bay_consec["prev_q"]

    # Monthly & seasonal summary tables (all data + BAYYARAM)
    monthly_all = (
        df.groupby("month", as_index=False)
        .agg(
            total_obs=("discharge_m3_s", "count"),
            positive_obs=("discharge_m3_s", lambda s: int((s > 0).sum())),
            mean_m3_s=("discharge_m3_s", "mean"),
            max_m3_s=("discharge_m3_s", "max"),
        )
    )
    monthly_bay = (
        bay.groupby("month", as_index=False)
        .agg(
            bay_obs=("discharge_m3_s", "count"),
            bay_pos=("discharge_m3_s", lambda s: int((s > 0).sum())),
            bay_mean_m3_s=("discharge_m3_s", "mean"),
            bay_max_m3_s=("discharge_m3_s", "max"),
        )
    )
    monthly_df = monthly_all.merge(monthly_bay, on="month", how="left")
    monthly_df.to_csv(REPORTS_RD_DIR / "03_eda_monthly_stats.csv", index=False)

    seasonal_bay = (
        bay.groupby("season", as_index=False)
        .agg(
            obs=("discharge_m3_s", "count"),
            positive_obs=("discharge_m3_s", lambda s: int((s > 0).sum())),
            mean_m3_s=("discharge_m3_s", "mean"),
            median_m3_s=("discharge_m3_s", "median"),
            max_m3_s=("discharge_m3_s", "max"),
        )
    )
    seasonal_bay.to_csv(REPORTS_RD_DIR / "03_eda_seasonal_bayyaram.csv", index=False)

    yearly_stats = (
        df.groupby("year", as_index=False)
        .agg(
            total_obs=("discharge_m3_s", "count"),
            stations_active=("station", "nunique"),
            positive_obs=("discharge_m3_s", lambda s: int((s > 0).sum())),
            mean_m3_s=("discharge_m3_s", "mean"),
            max_m3_s=("discharge_m3_s", "max"),
        )
    )
    yearly_stats.to_csv(REPORTS_RD_DIR / "03_eda_yearly_stats.csv", index=False)

    # Numeric correlation on BAYYARAM consecutive pairs
    corr_cols = ["discharge_m3_s", "prev_q", "delta_1d", "month", "year"]
    corr_mat = bay_consec[corr_cols].corr()
    corr_mat.to_csv(REPORTS_RD_DIR / "03_eda_bayyaram_correlations.csv")

    # Save EDA JSON summary
    eda_summary = {
        "total_rows": int(len(df)),
        "zero_pct": round(float((df["discharge_m3_s"] == 0).mean() * 100), 2),
        "bayyaram_consec_1d_pairs": int(len(bay_consec)),
        "bayyaram_delta_1d_nonzero_pairs": int((bay_consec["delta_1d"].abs() > 0).sum()),
        "bayyaram_lag1_pearson_corr": float(corr_mat.loc["discharge_m3_s", "prev_q"]),
        "bayyaram_delta_1d_min": float(bay_consec["delta_1d"].min()),
        "bayyaram_delta_1d_max": float(bay_consec["delta_1d"].max()),
        "bayyaram_delta_1d_std": float(bay_consec["delta_1d"].std()),
    }
    with open(REPORTS_RD_DIR / "03_eda_summary.json", "w", encoding="utf-8") as f:
        json.dump(eda_summary, f, indent=2)

    # ==================== VISUALIZATIONS ====================
    # Fig 1: Overall Zero-vs-Positive Distribution + Positive Histogram
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    counts = [("Zero (0.0 m3/s)", int((df["discharge_m3_s"] == 0).sum())), ("Positive (> 0 m3/s)", int((df["discharge_m3_s"] > 0).sum()))]
    axes[0].bar([c[0] for c in counts], [c[1] for c in counts], color=["#718096", "#2b6cb0"])
    axes[0].set_title("Zero-Inflation Check (n = 2,120 Raw Observations)")
    axes[0].set_ylabel("Observation Count")
    for idx, (_, val_c) in enumerate(counts):
        axes[0].text(idx, val_c + 25, f"{val_c} ({val_c/len(df)*100:.1f}%)", ha="center", fontsize=9)

    pos_vals = df.loc[df["discharge_m3_s"] > 0, "discharge_m3_s"]
    axes[1].hist(pos_vals, bins=20, color="#2b6cb0", edgecolor="white")
    axes[1].set_title(f"Positive Discharge Distribution (n = {len(pos_vals)} Non-Zero Days)")
    axes[1].set_xlabel("Manual Daily Discharge (m3/s)")
    axes[1].set_ylabel("Frequency")
    fig.tight_layout()
    fig.savefig(FIGURES_RD_DIR / "01_discharge_distribution.png", dpi=150)
    plt.close(fig)

    # Fig 2: Station-wise Observation Counts, Positive Days, Max Discharge
    st_summary = (
        df.groupby("station", as_index=False)
        .agg(total=("discharge_m3_s", "count"), pos=("discharge_m3_s", lambda s: int((s > 0).sum())), max_q=("discharge_m3_s", "max"))
        .sort_values("total", ascending=True)
    )
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    y = np.arange(len(st_summary))
    axes[0].barh(y, st_summary["total"], color="#4a5568", label="Total Obs")
    axes[0].barh(y, st_summary["pos"], color="#2b6cb0", label="Positive (>0) Obs")
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(st_summary["station"])
    axes[0].set_xlabel("Record Count")
    axes[0].set_title("Station Coverage: Total vs Positive Observations")
    axes[0].legend()

    axes[1].barh(y, st_summary["max_q"], color="#dd6b20")
    axes[1].set_xlabel("Maximum Recorded Discharge (m3/s)")
    axes[1].set_title("Station Maximum Recorded Discharge (m3/s)")
    fig.tight_layout()
    fig.savefig(FIGURES_RD_DIR / "02_station_comparison.png", dpi=150)
    plt.close(fig)

    # Fig 3: BAYYARAM Complete Time Series & Gap Structure (2003-2008)
    fig, axes = plt.subplots(2, 1, figsize=(14, 7.5))
    axes[0].plot(bay["obs_date"], bay["discharge_m3_s"], marker=".", markersize=3, lw=0.8, color="#2b6cb0")
    off_mask = bay["flag_offseason_march2008_pulse"]
    axes[0].scatter(bay.loc[off_mask, "obs_date"], bay.loc[off_mask, "discharge_m3_s"], color="#c53030", zorder=5, label="Mar 2008 Off-Season Spike (Flagged)")
    axes[0].set_title("BAYYARAM Daily River Water Discharge Time Series (2003-2008)")
    axes[0].set_ylabel("Discharge (m3/s)")
    axes[0].legend()

    # Plot gap size (>1 day) over time
    gaps = bay[bay["days_since_prev_obs"] > 1.0]
    axes[1].vlines(gaps["obs_date"], 0, gaps["days_since_prev_obs"], color="#e53e3e", lw=2)
    axes[1].scatter(gaps["obs_date"], gaps["days_since_prev_obs"], color="#e53e3e", s=20)
    axes[1].set_title("BAYYARAM Observation Gaps > 1 Day Over Time (Max Gap = 367 Days in 2007)")
    axes[1].set_ylabel("Missing Days Since Previous Obs")
    axes[1].set_xlabel("Observation Date")
    fig.tight_layout()
    fig.savefig(FIGURES_RD_DIR / "03_bayyaram_timeseries_and_gaps.png", dpi=150)
    plt.close(fig)

    # Fig 4: Monthly Patterns & Yearly Station Coverage Heatmap
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    axes[0].bar(monthly_df["month"], monthly_df["bay_pos"], color="#2b6cb0", label="Positive Flow Days (BAYYARAM)")
    ax0_twin = axes[0].twinx()
    ax0_twin.plot(monthly_df["month"], monthly_df["bay_max_m3_s"], color="#c53030", marker="o", label="Max Flow (m3/s)")
    axes[0].set_xticks(range(1, 13))
    axes[0].set_xlabel("Month")
    axes[0].set_ylabel("Positive Flow Day Count", color="#2b6cb0")
    ax0_twin.set_ylabel("Max Discharge (m3/s)", color="#c53030")
    axes[0].set_title("BAYYARAM Monthly Flow Frequency & Peak Discharge")

    yr_piv = df.pivot_table(index="station", columns="year", values="discharge_m3_s", aggfunc="count", fill_value=0)
    sns.heatmap(yr_piv, annot=True, fmt="d", cmap="YlGnBu", ax=axes[1])
    axes[1].set_title("Observation Count by Station and Year (Zero Overlap After Mar 2008)")
    fig.tight_layout()
    fig.savefig(FIGURES_RD_DIR / "04_monthly_and_yearly_coverage.png", dpi=150)
    plt.close(fig)

    # Fig 5: Daily Change (Delta Q) & Feature Correlation Heatmap (BAYYARAM)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    nz_delta = bay_consec[bay_consec["delta_1d"].abs() > 0]["delta_1d"]
    axes[0].hist(nz_delta, bins=25, color="#38a169", edgecolor="white")
    axes[0].axvline(0, color="k", linestyle="--", lw=1)
    axes[0].set_title(f"Non-Zero Day-to-Day Discharge Changes ΔQ (n = {len(nz_delta)} pairs)")
    axes[0].set_xlabel("ΔQ = Q(t) - Q(t-1) (m3/s)")
    axes[0].set_ylabel("Frequency")

    sns.heatmap(corr_mat, annot=True, fmt=".2f", cmap="coolwarm", vmin=-1, vmax=1, ax=axes[1])
    axes[1].set_title("BAYYARAM Consecutive-Day Correlation Matrix")
    fig.tight_layout()
    fig.savefig(FIGURES_RD_DIR / "05_daily_variation_and_correlations.png", dpi=150)
    plt.close(fig)

    print("=== PHASE 3 EDA COMPLETE ===")
    print(json.dumps(eda_summary, indent=2))


if __name__ == "__main__":
    main()
