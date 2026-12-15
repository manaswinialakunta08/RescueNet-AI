"""Phase 2: Detailed Investigation of Duplicate and Conflicting Station-Timestamp Records.

For both _006 and _007:
- Separates exact duplicates (identical across all non-SlNo columns) from conflicting
  (Station, timestamp) combinations.
- Quantifies affected rows, pairs, stations, and months.
- Examines differences between conflicting readings (exact integer offsets,
  mixed <5m vs >50m regimes, 950-1050m spikes, metadata differences, SlNo separation).
- Saves all conflicting rows to audit CSVs without discarding or arbitrarily averaging.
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
    AUDIT_WL_DIR,
    DATASETS,
    FIGURES_WL_DIR,
    REPORTS_WL_DIR,
    STANDARD_WL_COLUMN_MAP,
    TIMESTAMP_FORMAT,
)

sns.set_theme(style="whitegrid", context="notebook")


def investigate_conflicts(tag: str, raw_path: Path) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    raw_df = pd.read_csv(raw_path, low_memory=False)
    df = raw_df.rename(columns=STANDARD_WL_COLUMN_MAP).copy()
    df["station_clean"] = df["station"].astype(str).str.strip()
    df["timestamp"] = pd.to_datetime(df["timestamp_raw"], format=TIMESTAMP_FORMAT, errors="coerce")
    df["year_month"] = df["timestamp"].dt.to_period("M").astype(str)

    # Identify exact duplicates ignoring sl_no (using cleaned station whitespace check separately)
    non_id_cols = [c for c in df.columns if c not in ("sl_no", "station_clean", "timestamp", "year_month")]
    is_exact_dup_extra = df.duplicated(subset=non_id_cols, keep="first")

    # Repeated (station_clean, timestamp) after removing exact duplicates
    dedup = df.loc[~is_exact_dup_extra].copy()
    is_rep_after_dedup = dedup.duplicated(subset=["station_clean", "timestamp"], keep=False)
    conflicts = dedup.loc[is_rep_after_dedup].sort_values(["station_clean", "timestamp", "sl_no"]).copy()

    # Check if any metadata columns differ within conflicting pairs
    meta_cols = [
        "agency", "district", "tehsil", "river", "basin", "tributary",
        "latitude", "longitude", "is_discharge_data_available", "rl_of_zero_gauge", "mean_sea_level",
    ]
    meta_diff_counts = {}
    if len(conflicts) > 0:
        grp = conflicts.groupby(["station_clean", "timestamp"])
        for mc in meta_cols:
            n_multi = int((grp[mc].nunique(dropna=False) > 1).sum())
            if n_multi > 0:
                meta_diff_counts[mc] = n_multi

    # Pair-level characterization of conflicts
    pair_stats = (
        conflicts.groupby(["station_clean", "timestamp"], as_index=False)
        .agg(
            n_rows=("water_level_m", "size"),
            n_nonnull=("water_level_m", "count"),
            min_wl=("water_level_m", "min"),
            max_wl=("water_level_m", "max"),
            slno_min=("sl_no", "min"),
            slno_max=("sl_no", "max"),
            mean_sea_level=("mean_sea_level", "first"),
        )
    )
    pair_stats["diff"] = pair_stats["max_wl"] - pair_stats["min_wl"]
    pair_stats["slno_gap"] = pair_stats["slno_max"] - pair_stats["slno_min"]
    pair_stats["has_nan_vs_value"] = (pair_stats["n_nonnull"] > 0) & (pair_stats["n_nonnull"] < pair_stats["n_rows"])
    pair_stats["exact_integer_diff"] = (
        pair_stats["diff"].notna()
        & (pair_stats["diff"] > 0)
        & ((pair_stats["diff"] - pair_stats["diff"].round()).abs() < 1e-6)
    )
    pair_stats["mixed_lt5m_and_gt50m"] = (pair_stats["min_wl"] < 5.0) & (pair_stats["max_wl"] > 50.0)
    pair_stats["has_950_to_1050m"] = (pair_stats["max_wl"] >= 950.0) & (pair_stats["max_wl"] <= 1050.0)

    # Save full conflicting rows (before dedup, all raw occurrences matching conflicting keys) to audit CSV
    conflict_keys = pair_stats[["station_clean", "timestamp"]].drop_duplicates()
    all_conflict_rows = df.merge(conflict_keys, on=["station_clean", "timestamp"], how="inner")
    audit_path = AUDIT_WL_DIR / f"rwl_{tag}_conflicts_audit.csv"
    all_conflict_rows.to_csv(audit_path, index=False)

    # Station-level & month-level breakdown
    st_tot = dedup.groupby("station_clean", as_index=False).agg(dedup_rows=("sl_no", "count"))
    st_conf = pair_stats.groupby("station_clean", as_index=False).agg(
        conflict_pairs=("timestamp", "count"),
        median_diff=("diff", "median"),
        max_diff=("diff", "max"),
        exact_int_diff_pairs=("exact_integer_diff", "sum"),
        mixed_lt5_gt50_pairs=("mixed_lt5m_and_gt50m", "sum"),
    )
    st_merged = st_tot.merge(st_conf, on="station_clean", how="left").fillna(0)
    st_merged["conflict_pair_pct"] = (st_merged["conflict_pairs"] / st_merged["dedup_rows"] * 100.0).round(2)
    st_merged = st_merged.sort_values("conflict_pair_pct", ascending=False)
    st_merged.to_csv(REPORTS_WL_DIR / f"07_conflict_by_station_{tag}.csv", index=False)

    ym_tot = dedup.assign(ym=dedup["timestamp"].dt.to_period("M").astype(str)).groupby("ym", as_index=False).agg(dedup_rows=("sl_no", "count"))
    ym_conf = pair_stats.assign(ym=pair_stats["timestamp"].dt.to_period("M").astype(str)).groupby("ym", as_index=False).agg(conflict_pairs=("timestamp", "count"))
    ym_merged = ym_tot.merge(ym_conf, on="ym", how="left").fillna(0).sort_values("ym")
    ym_merged["conflict_pair_pct"] = (ym_merged["conflict_pairs"] / ym_merged["dedup_rows"] * 100.0).round(2)
    ym_merged.to_csv(REPORTS_WL_DIR / f"07_conflict_by_month_{tag}.csv", index=False)

    diff_s = pair_stats["diff"].dropna()
    summary = {
        "dataset_tag": tag,
        "raw_rows": int(len(df)),
        "exact_duplicates_removed_before_conflict_check": int(is_exact_dup_extra.sum()),
        "rows_after_exact_dedup": int(len(dedup)),
        "conflicting_pairs": int(len(pair_stats)),
        "conflicting_rows_after_dedup": int(len(conflicts)),
        "conflicting_rows_in_raw_incl_dups": int(len(all_conflict_rows)),
        "metadata_differences_within_conflicts": meta_diff_counts,
        "pair_characteristics": {
            "has_nan_vs_value_pairs": int(pair_stats["has_nan_vs_value"].sum()),
            "exact_integer_diff_pairs": int(pair_stats["exact_integer_diff"].sum()),
            "exact_integer_diff_pct": round(float(pair_stats["exact_integer_diff"].mean() * 100.0), 2) if len(pair_stats) else 0.0,
            "mixed_lt5m_and_gt50m_pairs": int(pair_stats["mixed_lt5m_and_gt50m"].sum()),
            "has_950_to_1050m_pairs": int(pair_stats["has_950_to_1050m"].sum()),
            "slno_adjacent_gap_eq_1_pairs": int((pair_stats["slno_gap"] == 1).sum()),
            "slno_median_gap": float(pair_stats["slno_gap"].median()) if len(pair_stats) else None,
        },
        "diff_stats_meters": {
            "count": int(len(diff_s)),
            "min": float(diff_s.min()) if len(diff_s) else None,
            "q25": float(diff_s.quantile(0.25)) if len(diff_s) else None,
            "median": float(diff_s.median()) if len(diff_s) else None,
            "mean": float(diff_s.mean()) if len(diff_s) else None,
            "q75": float(diff_s.quantile(0.75)) if len(diff_s) else None,
            "max": float(diff_s.max()) if len(diff_s) else None,
        },
        "audit_file": str(audit_path),
    }
    return summary, st_merged, ym_merged


def main() -> None:
    s6, st6, ym6 = investigate_conflicts("006", DATASETS["006"])
    s7, st7, ym7 = investigate_conflicts("007", DATASETS["007"])

    out = {
        "006": s6,
        "007": s7,
        "resolution_decision": (
            "Conflicting (station, timestamp) records share identical agency/station/datum metadata "
            "(zero metadata differences within conflicts) and exhibit frequent exact-integer offsets "
            "or mixed <5m vs >50m values. No reliable ground-truth selector exists in the data, so "
            "conflicting records are excluded from the modeling-ready dataset and preserved in audit CSVs."
        ),
    }
    with open(REPORTS_WL_DIR / "07_conflict_investigation.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    # Visualization
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))
    st_plot = st6.sort_values("conflict_pair_pct", ascending=True)
    axes[0].barh(st_plot["station_clean"], st_plot["conflict_pair_pct"], color="#e53e3e")
    axes[0].set_title("_006 Conflicting Timestamp Pair Rate by Station (%)")
    axes[0].set_xlabel("% of Deduplicated Rows in Conflict")

    x6 = np.arange(len(ym6))
    axes[1].plot(x6, ym6["conflict_pair_pct"], marker="o", label="Dataset 006 Conflict %", color="#2b6cb0")
    ym7_aligned = ym6[["ym"]].merge(ym7[["ym", "conflict_pair_pct"]], on="ym", how="left")
    axes[1].plot(x6, ym7_aligned["conflict_pair_pct"], marker="s", label="Dataset 007 Poduttur Conflict %", color="#dd6b20")
    axes[1].set_xticks(x6[::4])
    axes[1].set_xticklabels(ym6["ym"].iloc[::4], rotation=35, ha="right", fontsize=8)
    axes[1].set_title("Monthly Conflict Rate Over Time (2021-2025)")
    axes[1].set_ylabel("Conflicting Pairs (% of Dedup Rows)")
    axes[1].legend()

    fig.tight_layout()
    fig.savefig(FIGURES_WL_DIR / "08_conflict_analysis.png", dpi=150)
    plt.close(fig)

    for tag, s in [("006", s6), ("007", s7)]:
        print(f"\n=== CONFLICT INVESTIGATION: {tag} ===")
        print(f"Raw={s['raw_rows']:,} | Exact dups removed={s['exact_duplicates_removed_before_conflict_check']:,} | Dedup={s['rows_after_exact_dedup']:,}")
        print(f"Conflicting pairs={s['conflicting_pairs']:,} ({s['conflicting_rows_after_dedup']:,} dedup rows)")
        print(f"Metadata diffs within conflicts: {s['metadata_differences_within_conflicts']}")
        print(f"Pair characteristics: {s['pair_characteristics']}")
        print(f"Diff stats (m): {s['diff_stats_meters']}")


if __name__ == "__main__":
    main()
