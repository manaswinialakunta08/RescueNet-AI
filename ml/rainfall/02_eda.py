"""Phase 2: Comprehensive Exploratory Data Analysis (EDA).

Covers:
- 2.1 Statistical analysis (mean, median, mode, std, variance, min/max, quartiles, IQR, skewness)
- 2.3 Station-wise analysis (counts, mean, median, min/max, availability, anomalies)
- 2.4 District-wise analysis (counts, active stations, mean, median, max, unequal coverage)
- 2.5 Time-based analysis (hourly, daily, monthly, yearly, seasonal) + required plots
- 2.6 Distribution-shift investigation (Sep 2023-Mar 2025 ~300+ regime vs Apr-Nov 2025 ~1 mm)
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
from config import (
    FIGURES_DIR,
    METRICS_DIR,
    RAW_RAINFALL_PATH,
    TIMESTAMP_COL_RAW,
    TIMESTAMP_FORMAT,
    VALUE_COL_RAW,
)

sns.set_theme(style="whitegrid", context="notebook")


def assign_season(month: int) -> str:
    """Map calendar month to Indian meteorological seasons relevant to Telangana."""
    if month in (1, 2):
        return "Winter (Jan-Feb)"
    if month in (3, 4, 5):
        return "Pre-Monsoon / Summer (Mar-May)"
    if month in (6, 7, 8, 9):
        return "SW Monsoon (Jun-Sep)"
    return "Post-Monsoon / NE Monsoon (Oct-Dec)"


def compute_stats(series: pd.Series) -> dict:
    """Compute comprehensive descriptive statistics for a numeric series."""
    modes = series.mode()
    q1 = float(series.quantile(0.25))
    q2 = float(series.quantile(0.50))
    q3 = float(series.quantile(0.75))
    return {
        "count": int(series.count()),
        "mean": float(series.mean()),
        "median": q2,
        "mode": [float(m) for m in modes.tolist()],
        "std": float(series.std()),
        "variance": float(series.var()),
        "min": float(series.min()),
        "q1": q1,
        "q3": q3,
        "iqr": q3 - q1,
        "p95": float(series.quantile(0.95)),
        "p99": float(series.quantile(0.99)),
        "max": float(series.max()),
        "skewness": float(series.skew()),
        "kurtosis": float(series.kurtosis()),
        "zero_count": int((series == 0).sum()),
        "negative_count": int((series < 0).sum()),
        "gt_50_count": int((series > 50).sum()),
        "gt_100_count": int((series > 100).sum()),
        "gt_200_count": int((series > 200).sum()),
    }


def load_prepared_raw() -> pd.DataFrame:
    """Load raw CSV into memory (read-only) with parsed time columns for EDA."""
    df = pd.read_csv(RAW_RAINFALL_PATH, low_memory=False)
    df["timestamp"] = pd.to_datetime(df[TIMESTAMP_COL_RAW], format=TIMESTAMP_FORMAT)
    df["year"] = df["timestamp"].dt.year
    df["month"] = df["timestamp"].dt.month
    df["year_month"] = df["timestamp"].dt.to_period("M").astype(str)
    df["date"] = df["timestamp"].dt.date
    df["hour"] = df["timestamp"].dt.hour
    df["dayofweek"] = df["timestamp"].dt.dayofweek
    df["season"] = df["month"].map(assign_season)
    return df


def run_eda() -> None:
    df = load_prepared_raw()
    val_col = VALUE_COL_RAW

    # 2.1 Overall statistics + regime breakdown
    overall_stats = compute_stats(df[val_col])
    regime_low = compute_stats(df.loc[(df[val_col] >= 0) & (df[val_col] <= 50), val_col])
    regime_high = compute_stats(df.loc[df[val_col] > 50, val_col])

    # 2.3 Station-wise analysis
    station_stats = (
        df.groupby(["Station", "District", "Latitude", "Longitude"], as_index=False)
        .agg(
            n_obs=("SlNo", "count"),
            unique_timestamps=("timestamp", "nunique"),
            first_ts=("timestamp", "min"),
            last_ts=("timestamp", "max"),
            mean_val=(val_col, "mean"),
            median_val=(val_col, "median"),
            std_val=(val_col, "std"),
            min_val=(val_col, "min"),
            q25_val=(val_col, lambda s: s.quantile(0.25)),
            q75_val=(val_col, lambda s: s.quantile(0.75)),
            max_val=(val_col, "max"),
            n_negative=(val_col, lambda s: int((s < 0).sum())),
            n_gt50=(val_col, lambda s: int((s > 50).sum())),
            pct_gt50=(val_col, lambda s: float((s > 50).mean() * 100.0)),
        )
        .sort_values("median_val", ascending=False)
    )
    span_hours = (
        (station_stats["last_ts"] - station_stats["first_ts"]).dt.total_seconds() / 3600.0
    ) + 1.0
    station_stats["span_hours"] = span_hours.round(1)
    station_stats["coverage_pct_of_span"] = (
        station_stats["unique_timestamps"] / station_stats["span_hours"] * 100.0
    ).round(2)

    # Identify station groups based on observed median / >50mm share
    group_a_stations = sorted(
        station_stats.loc[station_stats["median_val"] > 50, "Station"].tolist()
    )
    group_b_stations = sorted(
        station_stats.loc[station_stats["median_val"] <= 50, "Station"].tolist()
    )
    df["station_regime_group"] = np.where(
        df["Station"].isin(group_a_stations),
        "Group A (15 stations, overall median > 290)",
        "Group B (23 stations, overall median <= 1.5)",
    )

    station_stats.to_csv(METRICS_DIR / "02_station_summary.csv", index=False)

    # Station-wise missing hourly intervals summary
    station_gap_rows = []
    for st, sub in df.groupby("Station"):
        ts_sorted = pd.Series(sub["timestamp"].drop_duplicates().sort_values().values)
        diffs_hr = ts_sorted.diff().dropna().dt.total_seconds() / 3600.0
        station_gap_rows.append(
            {
                "Station": st,
                "unique_timestamps": int(len(ts_sorted)),
                "exact_1h_intervals": int((diffs_hr == 1.0).sum()),
                "pct_1h_intervals": float((diffs_hr == 1.0).mean() * 100.0) if len(diffs_hr) else 0.0,
                "sub_hourly_intervals": int((diffs_hr < 1.0).sum()),
                "gap_gt_1h_intervals": int((diffs_hr > 1.0).sum()),
                "median_gap_hours": float(diffs_hr.median()) if len(diffs_hr) else np.nan,
                "max_gap_hours": float(diffs_hr.max()) if len(diffs_hr) else np.nan,
            }
        )
    station_gaps_df = pd.DataFrame(station_gap_rows).sort_values("pct_1h_intervals", ascending=False)
    station_gaps_df.to_csv(METRICS_DIR / "02_station_intervals.csv", index=False)

    # 2.4 District-wise analysis
    district_stats = (
        df.groupby("District", as_index=False)
        .agg(
            n_obs=("SlNo", "count"),
            active_stations=("Station", "nunique"),
            mean_val=(val_col, "mean"),
            median_val=(val_col, "median"),
            std_val=(val_col, "std"),
            min_val=(val_col, "min"),
            q25_val=(val_col, lambda s: s.quantile(0.25)),
            q75_val=(val_col, lambda s: s.quantile(0.75)),
            max_val=(val_col, "max"),
            pct_gt50=(val_col, lambda s: float((s > 50).mean() * 100.0)),
        )
        .sort_values("n_obs", ascending=False)
    )
    district_stats["obs_per_station"] = (
        district_stats["n_obs"] / district_stats["active_stations"]
    ).round(1)
    district_stats.to_csv(METRICS_DIR / "02_district_summary.csv", index=False)

    # 2.5 Time-based analysis
    monthly_stats = (
        df.groupby("year_month", as_index=False)
        .agg(
            n_obs=("SlNo", "count"),
            active_stations=("Station", "nunique"),
            mean_val=(val_col, "mean"),
            median_val=(val_col, "median"),
            q25_val=(val_col, lambda s: s.quantile(0.25)),
            q75_val=(val_col, lambda s: s.quantile(0.75)),
            max_val=(val_col, "max"),
            pct_gt50=(val_col, lambda s: float((s > 50).mean() * 100.0)),
        )
        .sort_values("year_month")
    )
    monthly_stats.to_csv(METRICS_DIR / "02_monthly_summary.csv", index=False)

    yearly_stats = (
        df.groupby("year", as_index=False)
        .agg(
            n_obs=("SlNo", "count"),
            active_stations=("Station", "nunique"),
            mean_val=(val_col, "mean"),
            median_val=(val_col, "median"),
            q25_val=(val_col, lambda s: s.quantile(0.25)),
            q75_val=(val_col, lambda s: s.quantile(0.75)),
            max_val=(val_col, "max"),
            pct_gt50=(val_col, lambda s: float((s > 50).mean() * 100.0)),
        )
        .sort_values("year")
    )
    yearly_stats.to_csv(METRICS_DIR / "02_yearly_summary.csv", index=False)

    hourly_stats = (
        df.groupby("hour", as_index=False)
        .agg(
            n_obs=("SlNo", "count"),
            mean_val=(val_col, "mean"),
            median_val=(val_col, "median"),
            pct_gt50=(val_col, lambda s: float((s > 50).mean() * 100.0)),
        )
        .sort_values("hour")
    )
    hourly_stats.to_csv(METRICS_DIR / "02_hourly_summary.csv", index=False)

    seasonal_stats = (
        df.groupby("season", as_index=False)
        .agg(
            n_obs=("SlNo", "count"),
            active_stations=("Station", "nunique"),
            mean_val=(val_col, "mean"),
            median_val=(val_col, "median"),
            pct_gt50=(val_col, lambda s: float((s > 50).mean() * 100.0)),
        )
    )
    seasonal_stats.to_csv(METRICS_DIR / "02_seasonal_summary.csv", index=False)

    daily_stats = (
        df.groupby("date", as_index=False)
        .agg(
            n_obs=("SlNo", "count"),
            active_stations=("Station", "nunique"),
            mean_val=(val_col, "mean"),
            median_val=(val_col, "median"),
        )
    )
    daily_stats.to_csv(METRICS_DIR / "02_daily_summary.csv", index=False)

    # 2.6 Station x Year distribution comparison & interval/diurnal shift checks
    station_year = (
        df.groupby(["Station", "year"])
        .agg(
            n_obs=("SlNo", "count"),
            median_val=(val_col, "median"),
            mean_val=(val_col, "mean"),
            pct_gt50=(val_col, lambda s: float((s > 50).mean() * 100.0)),
        )
        .reset_index()
    )
    station_year_pivot = station_year.pivot(
        index="Station", columns="year", values=["n_obs", "median_val", "pct_gt50"]
    )
    station_year.to_csv(METRICS_DIR / "02_station_year_comparison.csv", index=False)

    # Compare diurnal curve between <=50mm readings and >50mm readings
    diurnal_by_regime = (
        df.assign(val_regime=np.where(df[val_col] > 50, ">50 mm regime", "0-50 mm regime"))
        .loc[df[val_col] >= 0]
        .groupby(["val_regime", "hour"], as_index=False)
        .agg(n_obs=("SlNo", "count"), median_val=(val_col, "median"), mean_val=(val_col, "mean"))
    )
    diurnal_by_regime.to_csv(METRICS_DIR / "02_diurnal_by_regime.csv", index=False)

    # Compare interval length (delta t) for <=50mm vs >50mm transitions
    df_sorted = df.sort_values(["Station", "timestamp"]).copy()
    df_sorted["dt_hours"] = (
        df_sorted.groupby("Station")["timestamp"].diff().dt.total_seconds() / 3600.0
    )
    df_sorted["regime"] = np.where(df_sorted[val_col] > 50, ">50", "0-50")
    interval_by_regime = (
        df_sorted.dropna(subset=["dt_hours"])
        .groupby("regime")
        .agg(
            n=("dt_hours", "count"),
            pct_exact_1h=("dt_hours", lambda s: float((s == 1.0).mean() * 100.0)),
            pct_sub_hourly=("dt_hours", lambda s: float(((s > 0) & (s < 1.0)).mean() * 100.0)),
            pct_zero_dt=("dt_hours", lambda s: float((s == 0.0).mean() * 100.0)),
            median_dt_hr=("dt_hours", "median"),
        )
        .to_dict(orient="index")
    )

    # Save master EDA JSON summary
    eda_summary = {
        "overall_stats": overall_stats,
        "regime_0_to_50_stats": regime_low,
        "regime_gt_50_stats": regime_high,
        "station_groups": {
            "group_a_count": len(group_a_stations),
            "group_a_stations": group_a_stations,
            "group_b_count": len(group_b_stations),
            "group_b_stations": group_b_stations,
        },
        "interval_by_regime": interval_by_regime,
        "specific_shift_months_check": monthly_stats[
            monthly_stats["year_month"].isin(
                ["2023-09", "2023-10", "2024-12", "2025-02", "2025-04", "2025-08", "2025-11"]
            )
        ].to_dict(orient="records"),
    }
    with open(METRICS_DIR / "02_eda_summary.json", "w", encoding="utf-8") as f:
        json.dump(eda_summary, f, indent=2)

    # ==================== VISUALIZATIONS ====================
    # Fig 1: Rainfall distribution histogram (overall & split regimes)
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))
    axes[0].hist(df[val_col], bins=60, color="#2b6cb0", edgecolor="white")
    axes[0].set_title("All Records (Raw Distribution)")
    axes[0].set_xlabel("Recorded Value (mm)")
    axes[0].set_ylabel("Count")

    low_vals = df.loc[(df[val_col] >= 0) & (df[val_col] <= 50), val_col]
    axes[1].hist(low_vals, bins=50, color="#38a169", edgecolor="white")
    axes[1].set_title(f"0 to 50 mm Subset (n={len(low_vals):,})")
    axes[1].set_xlabel("Recorded Value (mm)")
    axes[1].set_ylabel("Count")

    high_vals = df.loc[(df[val_col] > 50) & (df[val_col] <= 500), val_col]
    axes[2].hist(high_vals, bins=50, color="#dd6b20", edgecolor="white")
    axes[2].set_title(f">50 to 500 mm Subset (n={len(high_vals):,})")
    axes[2].set_xlabel("Recorded Value (mm)")
    axes[2].set_ylabel("Count")

    fig.suptitle("Telangana SW Rainfall Dataset: Bimodal Value Distribution", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "01_rainfall_distribution.png", dpi=150)
    plt.close(fig)

    # Fig 2: Boxplots (overall/yearly and by Group A vs Group B)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    sns.boxplot(data=df, x="year", y=val_col, ax=axes[0], showfliers=False, color="#4299e1")
    axes[0].set_title("Recorded Values by Year (Outliers Hidden)")
    axes[0].set_xlabel("Year")
    axes[0].set_ylabel("Telemetry Hourly Rainfall (mm)")

    sns.boxplot(
        data=df,
        x="year",
        y=val_col,
        hue="station_regime_group",
        ax=axes[1],
        showfliers=False,
        palette="Set2",
    )
    axes[1].set_title("By Year and Station Regime Group (Outliers Hidden)")
    axes[1].set_xlabel("Year")
    axes[1].set_ylabel("Telemetry Hourly Rainfall (mm)")
    axes[1].legend(title="", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "02_rainfall_boxplots.png", dpi=150)
    plt.close(fig)

    # Fig 3: Station-wise comparison
    st_plot = station_stats.sort_values("median_val", ascending=True)
    fig, axes = plt.subplots(1, 2, figsize=(16, 10), sharey=True)
    colors = ["#dd6b20" if m > 50 else "#3182ce" for m in st_plot["median_val"]]
    axes[0].barh(st_plot["Station"], st_plot["median_val"], color=colors)
    axes[0].set_title("Station Median Recorded Value (mm)")
    axes[0].set_xlabel("Median (mm)")

    axes[1].barh(st_plot["Station"], st_plot["n_obs"], color=colors)
    axes[1].set_title("Station Observation Count")
    axes[1].set_xlabel("Number of Records")

    fig.suptitle("Station-wise Comparison (Orange = Group A 15 Stations, Blue = Group B 23 Stations)", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "03_station_comparison.png", dpi=150)
    plt.close(fig)

    # Fig 4: District-wise comparison (highlighting unequal station coverage)
    dist_plot = district_stats.sort_values("median_val", ascending=True)
    fig, axes = plt.subplots(1, 3, figsize=(18, 8), sharey=True)
    axes[0].barh(dist_plot["District"], dist_plot["median_val"], color="#805ad5")
    axes[0].set_title("District Median Value (mm)")
    axes[0].set_xlabel("Median (mm)")

    axes[1].barh(dist_plot["District"], dist_plot["n_obs"], color="#319795")
    axes[1].set_title("Total Record Count")
    axes[1].set_xlabel("Records")

    axes[2].barh(dist_plot["District"], dist_plot["active_stations"], color="#d69e2e")
    axes[2].set_title("Active Stations in District")
    axes[2].set_xlabel("Station Count")

    fig.suptitle("District-wise Comparison (Note Unequal Station Counts and Group A Presence)", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "04_district_comparison.png", dpi=150)
    plt.close(fig)

    # Fig 5: Monthly mean, median, record counts, active station coverage
    fig, axes = plt.subplots(2, 2, figsize=(16, 9), sharex=True)
    x = np.arange(len(monthly_stats))
    labels = monthly_stats["year_month"].tolist()

    axes[0, 0].plot(x, monthly_stats["mean_val"], marker="o", color="#2b6cb0")
    axes[0, 0].set_title("Monthly Mean Recorded Value (mm)")
    axes[0, 0].set_ylabel("Mean (mm)")

    axes[0, 1].plot(x, monthly_stats["median_val"], marker="o", color="#c53030")
    axes[0, 1].set_title("Monthly Median Recorded Value (mm)")
    axes[0, 1].set_ylabel("Median (mm)")

    axes[1, 0].bar(x, monthly_stats["n_obs"], color="#38a169")
    axes[1, 0].set_title("Monthly Record Counts")
    axes[1, 0].set_ylabel("Record Count")

    axes[1, 1].plot(x, monthly_stats["active_stations"], marker="s", color="#805ad5")
    axes[1, 1].set_title("Monthly Active Station Coverage (out of 38)")
    axes[1, 1].set_ylabel("Active Stations")
    axes[1, 1].set_ylim(0, 42)

    for ax in axes[1, :]:
        ax.set_xticks(x[::2])
        ax.set_xticklabels(labels[::2], rotation=45, ha="right", fontsize=8)

    fig.suptitle("Monthly Trends, Record Counts, and Active Station Coverage (May 2023 - Dec 2025)", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "05_monthly_trends.png", dpi=150)
    plt.close(fig)

    # Fig 6: Heatmaps (Station x Year-Month median, and Hour x Month median)
    piv_st_ym = df.pivot_table(
        index="Station", columns="year_month", values=val_col, aggfunc="median"
    ).reindex(station_stats.sort_values("median_val", ascending=False)["Station"])

    fig, ax = plt.subplots(figsize=(18, 11))
    sns.heatmap(piv_st_ym, cmap="YlOrRd", ax=ax, cbar_kws={"label": "Median Value (mm)"})
    ax.set_title("Station x Year-Month Median Value Heatmap (Shows ~300+ Regime Isolated to 15 Stations, Sep 2023 - Mar 2025)")
    ax.set_xlabel("Year-Month")
    ax.set_ylabel("Station")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "06_temporal_heatmaps.png", dpi=150)
    plt.close(fig)

    # Fig 7: Time-series & hourly/seasonal patterns
    fig, axes = plt.subplots(2, 2, figsize=(15, 9))
    sns.lineplot(data=diurnal_by_regime, x="hour", y="median_val", hue="val_regime", marker="o", ax=axes[0, 0])
    axes[0, 0].set_title("Hourly Diurnal Profile by Value Regime")
    axes[0, 0].set_xlabel("Hour of Day (0-23)")
    axes[0, 0].set_ylabel("Median Value (mm)")

    dow_stats = df.groupby("dayofweek", as_index=False)[val_col].agg(["median", "count"]).reset_index()
    dow_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    axes[0, 1].bar(dow_labels, dow_stats["median"], color="#4c51bf")
    axes[0, 1].set_title("Day-of-Week Median Recorded Value")
    axes[0, 1].set_ylabel("Median (mm)")

    sns.barplot(data=seasonal_stats, x="season", y="median_val", ax=axes[1, 0], color="#319795")
    axes[1, 0].set_title("Seasonal Median Recorded Value (Distorted by Winter 2024-25 Regime)")
    axes[1, 0].tick_params(axis="x", rotation=15)
    axes[1, 0].set_ylabel("Median (mm)")

    daily_plot = daily_stats.copy()
    daily_plot["date_dt"] = pd.to_datetime(daily_plot["date"])
    axes[1, 1].plot(daily_plot["date_dt"], daily_plot["median_val"], linewidth=0.9, color="#c53030")
    axes[1, 1].set_title("Daily Network Median Value Over Time")
    axes[1, 1].set_ylabel("Daily Median (mm)")

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "07_time_series_and_patterns.png", dpi=150)
    plt.close(fig)

    # Fig 8: Distribution shift investigation (Station medians across 2023, 2024, 2025 + Group A vs B monthly)
    grp_month = (
        df.groupby(["year_month", "station_regime_group"], as_index=False)
        .agg(median_val=(val_col, "median"), n_obs=("SlNo", "count"))
        .sort_values("year_month")
    )
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))
    sns.lineplot(
        data=grp_month,
        x="year_month",
        y="median_val",
        hue="station_regime_group",
        marker="o",
        ax=axes[0],
    )
    axes[0].set_title("Monthly Median: Group A (15 Stations) vs Group B (23 Stations)")
    axes[0].set_ylabel("Median Value (mm)")
    axes[0].tick_params(axis="x", rotation=60, labelsize=7)

    st_yr_med = station_year.pivot(index="Station", columns="year", values="median_val").dropna()
    axes[1].scatter(st_yr_med[2024], st_yr_med[2025], alpha=0.85, color="#2b6cb0")
    for st_name, row in st_yr_med.iterrows():
        if row[2024] > 50 or row[2025] > 50:
            axes[1].annotate(st_name[:12], (row[2024], row[2025]), fontsize=7, alpha=0.8)
    axes[1].set_title("Station Median Comparison: 2024 vs 2025")
    axes[1].set_xlabel("2024 Median (mm)")
    axes[1].set_ylabel("2025 Median (mm)")

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "08_distribution_shift_investigation.png", dpi=150)
    plt.close(fig)

    print("=== PHASE 2 EDA COMPLETE ===")
    print(f"Overall stats: count={overall_stats['count']:,}, mean={overall_stats['mean']:.2f}, "
          f"median={overall_stats['median']:.2f}, std={overall_stats['std']:.2f}, "
          f"IQR={overall_stats['iqr']:.2f}, skew={overall_stats['skewness']:.3f}")
    print(f"Group A (>50mm overall median): {len(group_a_stations)} stations")
    print(f"Group B (<=50mm overall median): {len(group_b_stations)} stations")
    print(f"Saved summaries to {METRICS_DIR} and 8 figures to {FIGURES_DIR}")


if __name__ == "__main__":
    run_eda()
