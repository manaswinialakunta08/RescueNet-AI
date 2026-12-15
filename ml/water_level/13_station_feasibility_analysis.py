"""Phase 3 (Step 2): Station-Wise Modeling Feasibility Analysis (_006 & _007).

Evaluates per-station readiness for next-hour (t+1h) water-level forecasting
on rwl_006_processed.csv and rwl_007_processed.csv without modifying processed
files or training models.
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
from config import FIGURES_WL_DIR, PROCESSED_WL_DIR, REPORTS_WL_DIR

sns.set_theme(style="whitegrid", context="notebook")


def compute_station_feasibility(df: pd.DataFrame, group_col: str = "station") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute hourly continuity, gap counts, delta distributions, and usable forecasting counts."""
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values([group_col, "timestamp"]).reset_index(drop=True)

    # Exact t+1h target lookup within same station
    lookup_wl = df.set_index(["station", "timestamp"])["water_level_m"]
    lookup_clean = df.set_index(["station", "timestamp"])["is_clean_regime_candidate"]
    lookup_flat = df.set_index(["station", "timestamp"])["flag_flatline_ge_24h"]

    ts_next = df["timestamp"] + pd.Timedelta(hours=1)
    idx_next = df.set_index([df["station"], ts_next]).index
    df["has_target_1h"] = idx_next.map(lookup_wl).notna()
    df["target_1h_wl"] = idx_next.map(lookup_wl)
    df["target_1h_clean"] = idx_next.map(lookup_clean).fillna(False).astype(bool)
    df["target_1h_flatline24"] = idx_next.map(lookup_flat).fillna(False).astype(bool)
    df["next_1h_diff"] = df["target_1h_wl"] - df["water_level_m"]

    # Contiguous uninterrupted 1h run length ending at t (on exact 1h increments within station)
    is_1h_step = (df["station"] == df["station"].shift(1)) & (df["prev_obs_gap_hours"] == 1.0)
    block_id = (~is_1h_step).cumsum()
    df["contiguous_1h_run"] = df.groupby(block_id).cumcount() + 1

    # Also compute clean (non-flatline >=24h, no >10m jump, no >=950m) contiguous streak
    is_clean_1h_step = (
        is_1h_step
        & df["is_clean_regime_candidate"]
        & df["is_clean_regime_candidate"].shift(1).fillna(False)
    )
    clean_block_id = (~is_clean_1h_step).cumsum()
    df["clean_contiguous_1h_run"] = np.where(
        df["is_clean_regime_candidate"],
        df.groupby(clean_block_id).cumcount() + 1,
        0,
    )

    rows = []
    for key, sub in df.groupby(group_col, sort=False):
        span_hr = int(((sub["timestamp"].max() - sub["timestamp"].min()).total_seconds() / 3600.0) + 1)
        on_hour = int((~sub["flag_off_hour_timestamp"]).sum())
        n_1h_pairs = int(sub["has_target_1h"].sum())
        gaps_gt1h = int((sub["prev_obs_gap_hours"] > 1.0).sum())
        longest_1h = int(sub["contiguous_1h_run"].max())
        longest_clean_1h = int(sub["clean_contiguous_1h_run"].max())

        # Usable next-hour forecasting counts at two strictness levels
        usable_all_24h = int((sub["has_target_1h"] & (sub["contiguous_1h_run"] >= 24)).sum())
        usable_clean_6h = int((
            sub["has_target_1h"]
            & sub["target_1h_clean"]
            & (sub["clean_contiguous_1h_run"] >= 6)
            & (sub["next_1h_diff"].abs() <= 10.0)
        ).sum())
        usable_clean_24h = int((
            sub["has_target_1h"]
            & sub["target_1h_clean"]
            & (sub["clean_contiguous_1h_run"] >= 24)
            & (sub["next_1h_diff"].abs() <= 10.0)
        ).sum())

        d1 = sub["wl_diff_1h"].dropna()
        d1_clean = sub.loc[sub["is_clean_regime_candidate"] & (sub["wl_diff_1h"].abs() <= 10.0), "wl_diff_1h"].dropna()

        if usable_clean_24h >= 12000 and (usable_clean_24h / len(sub) >= 0.45):
            verdict = "High"
        elif usable_clean_24h >= 5000:
            verdict = "Moderate"
        else:
            verdict = "Low (Flatline/Regime Limited)"

        rows.append({
            group_col: key,
            "processed_rows": int(len(sub)),
            "on_hour_rows": on_hour,
            "span_hours": span_hr,
            "missing_hourly_slots": max(0, span_hr - on_hour),
            "gaps_gt_1h_count": gaps_gt1h,
            "valid_consecutive_1h_pairs": n_1h_pairs,
            "longest_continuous_1h_streak": longest_1h,
            "longest_clean_1h_streak": longest_clean_1h,
            "usable_1h_with_24h_history_all": usable_all_24h,
            "usable_clean_1h_with_6h_history": usable_clean_6h,
            "usable_clean_1h_with_24h_history": usable_clean_24h,
            "excluded_by_flags_or_gaps_24h": int(len(sub) - usable_clean_24h),
            "pct_usable_clean_24h": round(float(usable_clean_24h / len(sub) * 100.0), 2),
            "pct_flatline_ge24h": round(float(sub["flag_flatline_ge_24h"].mean() * 100.0), 2),
            "pct_lt_5m_regime": round(float(sub["flag_lt_5m_regime"].mean() * 100.0), 2),
            "diff_1h_raw_std": round(float(d1.std()), 4) if len(d1) else np.nan,
            "diff_1h_clean_std": round(float(d1_clean.std()), 4) if len(d1_clean) else np.nan,
            "diff_1h_clean_p99_abs": round(float(d1_clean.abs().quantile(0.99)), 4) if len(d1_clean) else np.nan,
            "diff_1h_clean_pct_zero": round(float((d1_clean == 0).mean() * 100.0), 2) if len(d1_clean) else np.nan,
            "feasibility_verdict": verdict,
        })

    return pd.DataFrame(rows).sort_values("usable_clean_1h_with_24h_history", ascending=False), df


def main() -> None:
    df6 = pd.read_csv(PROCESSED_WL_DIR / "rwl_006_processed.csv", low_memory=False)
    df7 = pd.read_csv(PROCESSED_WL_DIR / "rwl_007_processed.csv", low_memory=False)

    feas6, _ = compute_station_feasibility(df6, "station")
    feas6.to_csv(REPORTS_WL_DIR / "13_station_feasibility_006.csv", index=False)

    # For _007, evaluate overall AND split by pre-Nov 2022 vs post-Nov 2022 regime
    df7_reg = df7.copy()
    df7_reg["regime_segment"] = np.where(
        pd.to_datetime(df7_reg["timestamp"]) < pd.Timestamp("2022-11-12 17:00:00"),
        "Poduttur_Pre_2022_11_12",
        "Poduttur_Post_2022_11_12",
    )
    feas7_overall, _ = compute_station_feasibility(df7, "station")
    feas7_reg, _ = compute_station_feasibility(df7_reg, "regime_segment")
    feas7_overall.to_csv(REPORTS_WL_DIR / "13_station_feasibility_007.csv", index=False)
    feas7_reg.to_csv(REPORTS_WL_DIR / "13_regime_feasibility_007.csv", index=False)

    summary = {
        "006": {
            "total_processed_rows": int(len(df6)),
            "total_valid_1h_target_pairs": int(feas6["valid_consecutive_1h_pairs"].sum()),
            "total_usable_all_24h": int(feas6["usable_1h_with_24h_history_all"].sum()),
            "total_usable_clean_6h": int(feas6["usable_clean_1h_with_6h_history"].sum()),
            "total_usable_clean_24h": int(feas6["usable_clean_1h_with_24h_history"].sum()),
            "verdict_counts": feas6["feasibility_verdict"].value_counts().to_dict(),
        },
        "007_overall": feas7_overall.to_dict(orient="records"),
        "007_by_regime": feas7_reg.to_dict(orient="records"),
    }
    with open(REPORTS_WL_DIR / "13_feasibility_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # Visualization
    fig, axes = plt.subplots(1, 2, figsize=(17, 8), sharey=True)
    p = feas6.sort_values("usable_clean_1h_with_24h_history", ascending=True)
    y = np.arange(len(p))
    axes[0].barh(y - 0.18, p["valid_consecutive_1h_pairs"], height=0.35, color="#90cdf4", label="All Valid t+1h Pairs")
    axes[0].barh(y + 0.18, p["usable_clean_1h_with_24h_history"], height=0.35, color="#2b6cb0", label="Clean t+1h + 24h Contiguous History")
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(p["station"], fontsize=8)
    axes[0].set_title("_006 Usable Next-Hour Forecasting Records by Station")
    axes[0].set_xlabel("Record Count")
    axes[0].legend(fontsize=8)

    colors_v = [
        "#2f855a" if v == "High" else ("#d69e2e" if v == "Moderate" else "#c53030")
        for v in p["feasibility_verdict"]
    ]
    axes[1].barh(y, p["longest_clean_1h_streak"], color=colors_v)
    axes[1].set_title("Longest Uninterrupted Clean Hourly Streak\n(Green=High, Gold=Moderate, Red=Low)")
    axes[1].set_xlabel("Consecutive Clean Hours")

    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "11_station_feasibility.png", dpi=150)
    plt.close(fig)

    print("=== PHASE 3 FEASIBILITY: _006 ===")
    print(feas6[["station", "processed_rows", "valid_consecutive_1h_pairs", "usable_clean_1h_with_24h_history", "pct_usable_clean_24h", "longest_clean_1h_streak", "feasibility_verdict"]].to_string(index=False))
    print("\n=== PHASE 3 FEASIBILITY: _007 BY REGIME ===")
    print(feas7_reg[["regime_segment", "processed_rows", "valid_consecutive_1h_pairs", "usable_clean_1h_with_24h_history", "pct_usable_clean_24h", "longest_clean_1h_streak", "feasibility_verdict"]].to_string(index=False))


if __name__ == "__main__":
    main()
