"""Phase 3: Detailed Investigation of Poduttur (_007) Measurement Shift.

Examines:
- Exact transition timestamps around November 2022 and any intermittent drops
- Before vs. after November 2022 statistical and distributional comparison
- Sub-regimes observed (< 20m, 20-450m, >= 450m) vs MeanSeaLevel (294.0) metadata
- Whether the shift can be unambiguously resolved from available data alone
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


def summarize_series(s: pd.Series) -> dict:
    if len(s) == 0:
        return {"count": 0}
    return {
        "count": int(len(s)),
        "min": float(s.min()),
        "q25": float(s.quantile(0.25)),
        "median": float(s.median()),
        "mean": float(s.mean()),
        "q75": float(s.quantile(0.75)),
        "max": float(s.max()),
        "std": float(s.std()),
        "iqr": float(s.quantile(0.75) - s.quantile(0.25)),
    }


def run_poduttur_shift_analysis() -> dict:
    df = pd.read_csv(INTERIM_WL_DIR / "rwl_007_provisional_cleaned.csv", low_memory=False)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)

    # Identify exact first timestamp >= 500m and major change-points (|ΔWL| > 100m)
    df["prev_wl"] = df["water_level_m"].shift(1)
    df["jump"] = df["water_level_m"] - df["prev_wl"]
    big_jumps = df.loc[df["jump"].abs() > 100.0, ["timestamp", "prev_wl", "water_level_m", "jump"]].copy()
    big_jumps["timestamp"] = big_jumps["timestamp"].astype(str)

    # Regime classification to understand multi-level behavior
    df["value_band"] = pd.cut(
        df["water_level_m"],
        bins=[-np.inf, 20.0, 450.0, np.inf],
        labels=["Low (<20 m)", "Mid (20-450 m)", "High (>450 m)"],
    )
    band_summary = (
        df.groupby("value_band", observed=False)["water_level_m"]
        .agg(["count", "min", "median", "mean", "max", "std"])
        .reset_index()
    )
    band_summary["pct_of_rows"] = (band_summary["count"] / len(df) * 100.0).round(2)

    # Before vs After 2022-11-01 comparison
    cutoff = pd.Timestamp("2022-11-01 00:00:00")
    pre = df.loc[df["timestamp"] < cutoff].copy()
    post = df.loc[df["timestamp"] >= cutoff].copy()

    # Find exact first occurrence of > 500m overall AND sustained Nov 2022 shift
    first_gt500 = df.loc[df["water_level_m"] > 500.0, "timestamp"].min()
    nov22_gt450 = df.loc[(df["timestamp"] >= "2022-11-01") & (df["water_level_m"] > 450.0), "timestamp"].min()
    around_nov22 = df.loc[
        (df["timestamp"] >= nov22_gt450 - pd.Timedelta(days=3))
        & (df["timestamp"] <= nov22_gt450 + pd.Timedelta(days=3))
    ]

    # Check post-Nov 2022 intermittent returns to < 20m or 20-450m
    post_band_counts = post["value_band"].value_counts().to_dict()
    pre_band_counts = pre["value_band"].value_counts().to_dict()

    # Check monthly band shares
    monthly_bands = (
        df.assign(ym=df["timestamp"].dt.to_period("M").astype(str))
        .groupby(["ym", "value_band"], observed=False)
        .size()
        .unstack(fill_value=0)
        .reset_index()
    )
    monthly_bands.to_csv(REPORTS_WL_DIR / "08_poduttur_monthly_bands.csv", index=False)
    big_jumps.to_csv(REPORTS_WL_DIR / "08_poduttur_major_jumps_gt100m.csv", index=False)

    summary = {
        "station": "Poduttur",
        "district": "RANGA REDDY",
        "basin_river_tributary": "Krishna / Krishna / Musi",
        "metadata_rl_of_zero_gauge": float(df["rl_of_zero_gauge"].iloc[0]),
        "metadata_mean_sea_level": float(df["mean_sea_level"].iloc[0]),
        "total_provisional_clean_rows": int(len(df)),
        "first_ts_gt_500m_isolated_spike": str(first_gt500),
        "sustained_nov2022_shift_ts": str(nov22_gt450),
        "n_major_jumps_gt_100m": int(len(big_jumps)),
        "pre_nov2022_stats": summarize_series(pre["water_level_m"]),
        "post_nov2022_stats": summarize_series(post["water_level_m"]),
        "pre_nov2022_bands": {str(k): int(v) for k, v in pre_band_counts.items()},
        "post_nov2022_bands": {str(k): int(v) for k, v in post_band_counts.items()},
        "overall_band_summary": band_summary.to_dict(orient="records"),
        "can_resolve_shift_with_available_data": False,
        "resolution_explanation": (
            "Although the primary step-change occurs sharply around November 2022 (from ~0.2-5.8m "
            "to ~538-544m), three distinct modes (<20m, 20-450m, >450m) appear, including intermittent "
            "reversions to 20-450m during 2023-2025 and 0.962m in Dec 2025. Moreover, metadata lists "
            "MeanSeaLevel=294.0m and RL_of_zeroGauge=0, neither of which explains ~539m vs ~309m vs <5m. "
            "Therefore, subtracting an assumed constant offset would fabricate unverified stage values. "
            "Records must retain explicit regime flags and be verified against Telangana SW gauge datum logs."
        ),
    }

    with open(REPORTS_WL_DIR / "08_poduttur_shift_analysis.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # Visualization
    fig, axes = plt.subplots(2, 2, figsize=(16, 9))
    palette = {"Low (<20 m)": "#38a169", "Mid (20-450 m)": "#805ad5", "High (>450 m)": "#dd6b20"}
    for band, sub in df.groupby("value_band", observed=False):
        axes[0, 0].scatter(sub["timestamp"], sub["water_level_m"], s=4, alpha=0.5, label=str(band), color=palette[str(band)])
    axes[0, 0].axvline(nov22_gt450, color="k", linestyle="--", lw=1, label=f"Nov 2022 shift ({nov22_gt450.date()})")
    axes[0, 0].set_title("Poduttur (_007) Full Time-Series by Value Regime (2021-2025)")
    axes[0, 0].set_ylabel("Water Level (m)")
    axes[0, 0].legend(fontsize=8, markerscale=3)

    axes[0, 1].plot(around_nov22["timestamp"], around_nov22["water_level_m"], marker="o", markersize=3, color="#c53030")
    axes[0, 1].set_title(f"Zoom Around Sustained Nov 2022 Shift ({nov22_gt450.date()})")
    axes[0, 1].set_ylabel("Water Level (m)")
    axes[0, 1].tick_params(axis="x", rotation=25)

    axes[1, 0].hist(pre["water_level_m"], bins=40, color="#38a169", edgecolor="white")
    axes[1, 0].set_title(f"Pre-Nov 2022 Distribution (n={len(pre):,}, med={pre['water_level_m'].median():.3f} m)")
    axes[1, 0].set_xlabel("Water Level (m)")
    axes[1, 0].set_ylabel("Count")

    axes[1, 1].hist(post["water_level_m"], bins=50, color="#dd6b20", edgecolor="white")
    axes[1, 1].set_title(f"Post-Nov 2022 Distribution (n={len(post):,}, med={post['water_level_m'].median():.3f} m)")
    axes[1, 1].set_xlabel("Water Level (m)")
    axes[1, 1].set_ylabel("Count")

    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "09_poduttur_shift_analysis.png", dpi=150)
    plt.close(fig)

    print("=== PHASE 3: PODUTTUR (_007) MEASUREMENT SHIFT ANALYSIS ===")
    print(f"First isolated >500m spike: {first_gt500} | Sustained Nov 2022 shift: {nov22_gt450} | Major jumps >100m: {len(big_jumps)}")
    print(f"Pre-Nov 2022:  {summary['pre_nov2022_stats']}")
    print(f"Post-Nov 2022: {summary['post_nov2022_stats']}")
    print(f"Post-Nov 2022 bands: {summary['post_nov2022_bands']}")
    print(f"Band breakdown:\n{band_summary.to_string(index=False)}")
    return summary


if __name__ == "__main__":
    run_poduttur_shift_analysis()
