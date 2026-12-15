"""Phase 3 (Step 6): Chronological Train / Validation / Test Splitting (_006 & _007).

Prepares non-shuffled, timestamp-grouped chronological splits (70% / 15% / 15%)
without training any models:
- For _006: global chronological split keeping identical timestamps together
  across all 26 stations.
- For _007 (Poduttur): explicitly demonstrates why a naive 2021-2025 split mixes
  incompatible pre-Nov 2022 (~0.54m) and post-Nov 2022 (~539m) datums, and
  constructs regime-isolated chronological splits on the consistent Post-Nov 2022
  regime (plus diagnostic stats for the smaller Pre-Nov 2022 regime).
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
TARGET_COL = "Target_Next_Hour_Water_Level"


def find_timestamp_cutoffs(timestamps: pd.Series, train_frac: float = 0.70, val_frac: float = 0.15) -> tuple[pd.Timestamp, pd.Timestamp]:
    ts_counts = timestamps.value_counts().sort_index()
    cum = ts_counts.cumsum()
    total = len(timestamps)
    c1 = cum[cum >= total * train_frac].index[0]
    c2 = cum[cum >= total * (train_frac + val_frac)].index[0]
    return pd.Timestamp(c1), pd.Timestamp(c2)


def split_stats(df: pd.DataFrame, total: int) -> dict:
    clean = df.loc[df["is_clean_modeling_candidate"]]
    return {
        "rows_all": int(len(df)),
        "pct_of_total": round(float(len(df) / total * 100.0), 2),
        "rows_clean_candidate": int(len(clean)),
        "unique_stations_all": int(df["station"].nunique()),
        "unique_stations_clean": int(clean["station"].nunique()),
        "min_ts": str(df["timestamp"].min()),
        "max_ts": str(df["timestamp"].max()),
        "target_all_median": round(float(df[TARGET_COL].median()), 3),
        "target_all_mean": round(float(df[TARGET_COL].mean()), 3),
        "target_all_q25": round(float(df[TARGET_COL].quantile(0.25)), 3),
        "target_all_q75": round(float(df[TARGET_COL].quantile(0.75)), 3),
        "target_clean_median": round(float(clean[TARGET_COL].median()), 3) if len(clean) else None,
        "target_clean_mean": round(float(clean[TARGET_COL].mean()), 3) if len(clean) else None,
    }


def make_chronological_splits(df: pd.DataFrame, prefix: str, save_csvs: bool = True) -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    df = df.sort_values(["timestamp", "station"]).reset_index(drop=True)
    c1, c2 = find_timestamp_cutoffs(df["timestamp"], 0.70, 0.15)
    tr = df.loc[df["timestamp"] <= c1].copy()
    va = df.loc[(df["timestamp"] > c1) & (df["timestamp"] <= c2)].copy()
    te = df.loc[df["timestamp"] > c2].copy()

    assert tr["timestamp"].max() < va["timestamp"].min()
    assert va["timestamp"].max() < te["timestamp"].min()

    if save_csvs:
        tr.to_csv(PROCESSED_WL_DIR / f"{prefix}_train.csv", index=False)
        va.to_csv(PROCESSED_WL_DIR / f"{prefix}_val.csv", index=False)
        te.to_csv(PROCESSED_WL_DIR / f"{prefix}_test.csv", index=False)

    n = len(df)
    info = {
        "total_rows": int(n),
        "train_max_cutoff": str(c1),
        "val_max_cutoff": str(c2),
        "train": split_stats(tr, n),
        "val": split_stats(va, n),
        "test": split_stats(te, n),
    }
    return info, tr, va, te


def main() -> None:
    df6 = pd.read_csv(PROCESSED_WL_DIR / "rwl_006_forecasting_features.csv", low_memory=False)
    df6["timestamp"] = pd.to_datetime(df6["timestamp"])
    info6, tr6, va6, te6 = make_chronological_splits(df6, "rwl_006", save_csvs=True)

    df7 = pd.read_csv(PROCESSED_WL_DIR / "rwl_007_forecasting_features.csv", low_memory=False)
    df7["timestamp"] = pd.to_datetime(df7["timestamp"])

    # Diagnostic global _007 split (NOT saved as primary modeling split due to regime mixing)
    info7_naive, _, _, _ = make_chronological_splits(df7, "rwl_007_naive_mixed", save_csvs=False)

    # Regime-isolated Post-Nov 2022 consistent regime (>450m MSL-scale stage)
    df7_post = df7.loc[(df7["flag_post_nov2022_period"]) & (df7["value_regime_band"] == "high_gt450m")].copy()
    info7_post, tr7p, va7p, te7p = make_chronological_splits(df7_post, "rwl_007_post_nov2022", save_csvs=True)

    # Regime-isolated Pre-Nov 2022 low-gauge regime (<20m) — summary check
    df7_pre = df7.loc[(~df7["flag_post_nov2022_period"]) & (df7["value_regime_band"] == "low_lt20m")].copy()
    info7_pre, _, _, _ = make_chronological_splits(df7_pre, "rwl_007_pre_nov2022", save_csvs=False)

    summary = {
        "006_global_chronological": info6,
        "007_naive_full_period_diagnostic_only": info7_naive,
        "007_post_nov2022_regime_splits": info7_post,
        "007_pre_nov2022_regime_diagnostic": info7_pre,
    }
    with open(REPORTS_WL_DIR / "16_chronological_split_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # Visualization
    fig, axes = plt.subplots(1, 2, figsize=(16, 5.5))
    for label, sub, col in [("Train (70%)", tr6, "#2b6cb0"), ("Val (15%)", va6, "#dd6b20"), ("Test (15%)", te6, "#2f855a")]:
        monthly = sub.assign(ym=sub["timestamp"].dt.to_period("M").dt.to_timestamp()).groupby("ym").size()
        axes[0].bar(monthly.index, monthly.values, width=22, color=col, alpha=0.85, label=label)
    axes[0].set_title("_006 Chronological Split Monthly Volume (26 Stations)")
    axes[0].set_ylabel("Forecasting Rows")
    axes[0].legend()

    for label, sub, col in [("Train (70%)", tr7p, "#2b6cb0"), ("Val (15%)", va7p, "#dd6b20"), ("Test (15%)", te7p, "#2f855a")]:
        axes[1].plot(sub["timestamp"], sub[TARGET_COL], ".", markersize=2, alpha=0.5, color=col, label=label)
    axes[1].set_title("_007 Poduttur Post-Nov 2022 Regime Chronological Split")
    axes[1].set_ylabel("Target Next-Hour Water Level (m)")
    axes[1].legend(markerscale=4)

    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "12_chronological_splits.png", dpi=150)
    plt.close(fig)

    print("=== CHRONOLOGICAL SPLIT SUMMARY ===")
    for name, inf in [
        ("_006 Global", info6),
        ("_007 Naive Mixed (Diagnostic)", info7_naive),
        ("_007 Post-Nov 2022 (>450m)", info7_post),
        ("_007 Pre-Nov 2022 (<20m)", info7_pre),
    ]:
        print(f"\n[{name}] total={inf['total_rows']:,}")
        for sp in ("train", "val", "test"):
            s = inf[sp]
            print(f"  {sp.upper():5s}: all={s['rows_all']:,} ({s['pct_of_total']}%), clean={s['rows_clean_candidate']:,} | "
                  f"{s['min_ts']} -> {s['max_ts']} | med={s['target_all_median']:.3f} (clean med={s['target_clean_median']})")


if __name__ == "__main__":
    main()
