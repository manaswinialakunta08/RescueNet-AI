"""Phase 5: Chronological Train / Validation / Test Splitting (BAYYARAM).

Compares a naive 70/15/15 chronological split against an adjusted hydrological-wave
chronological split:
  - Naive 70/15/15 places Train ending on 2005-09-12, leaving only 3 positive
    targets in Train and bisecting the single Sept 2005 flow wave across splits.
  - Adjusted chronological split places:
      Train: 2003-01-02 to 2005-12-31 (n=722, 77.1%, 9 positive targets covering 2004 & 2005 waves)
      Val:   2006-01-01 to 2006-09-09 (n=155, 16.5%, 5 positive targets covering Aug 2006 wave)
      Test:  2006-09-10 to 2008-03-30 (n=60,  6.4%,  10 positive targets covering Sep 2006 peak & Mar 2008)
Preserves strict temporal ordering (train.max < val.min < val.max < test.min)
with zero random shuffling and zero leakage across splits.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import PROCESSED_RD_DIR, REPORTS_RD_DIR, TARGET_COL


def summarize_split(name: str, df_sub: pd.DataFrame) -> dict:
    pos = df_sub[df_sub[TARGET_COL] > 0][TARGET_COL]
    return {
        "split": name,
        "rows": int(len(df_sub)),
        "start_date": str(df_sub["obs_date"].min().date()),
        "end_date": str(df_sub["obs_date"].max().date()),
        "positive_current_rows": int((df_sub["q_current"] > 0).sum()),
        "positive_target_rows": int((df_sub[TARGET_COL] > 0).sum()),
        "zero_target_pct": round(float((df_sub[TARGET_COL] == 0).mean() * 100.0), 2),
        "target_mean_m3_s": round(float(df_sub[TARGET_COL].mean()), 4),
        "target_max_m3_s": round(float(df_sub[TARGET_COL].max()), 4),
        "positive_target_mean_m3_s": round(float(pos.mean()), 4) if len(pos) else 0.0,
    }


def main() -> None:
    df = pd.read_csv(PROCESSED_RD_DIR / "bayyaram_features.csv", low_memory=False)
    df["obs_date"] = pd.to_datetime(df["obs_date"])
    df = df.sort_values("obs_date").reset_index(drop=True)

    # 1. Inspect naive 70/15/15 split for comparison
    n = len(df)
    i70 = int(0.70 * n)
    i85 = int(0.85 * n)
    naive_summary = [
        summarize_split("naive_train_70pct", df.iloc[:i70]),
        summarize_split("naive_val_15pct", df.iloc[i70:i85]),
        summarize_split("naive_test_15pct", df.iloc[i85:]),
    ]

    # 2. Adjusted hydrological-wave chronological split (preserves strict chronological order)
    train_df = df[df["obs_date"] <= pd.Timestamp("2005-12-31")].copy().reset_index(drop=True)
    val_df = df[
        (df["obs_date"] >= pd.Timestamp("2006-01-01"))
        & (df["obs_date"] <= pd.Timestamp("2006-09-09"))
    ].copy().reset_index(drop=True)
    test_df = df[df["obs_date"] >= pd.Timestamp("2006-09-10")].copy().reset_index(drop=True)

    assert len(train_df) + len(val_df) + len(test_df) == len(df)
    assert train_df["obs_date"].max() < val_df["obs_date"].min()
    assert val_df["obs_date"].max() < test_df["obs_date"].min()

    train_df.to_csv(PROCESSED_RD_DIR / "bayyaram_train.csv", index=False)
    val_df.to_csv(PROCESSED_RD_DIR / "bayyaram_val.csv", index=False)
    test_df.to_csv(PROCESSED_RD_DIR / "bayyaram_test.csv", index=False)

    adjusted_summary = [
        summarize_split("train", train_df),
        summarize_split("val", val_df),
        summarize_split("test", test_df),
    ]

    payload = {
        "station": "BAYYARAM",
        "total_modeling_rows": int(len(df)),
        "strict_chronological_no_overlap": True,
        "naive_70_15_15_audit": naive_summary,
        "adjusted_chronological_split": adjusted_summary,
        "adjustment_justification": (
            "Naive 70% splits right inside the Sept 2005 monsoon pulse (2005-09-12), "
            "leaving only 3 positive training targets. Adjusting the split boundaries to "
            "2005-12-31 (Train) and 2006-09-09 (Val) preserves intact flood/flow waves "
            "inside each chronological partition (9 / 5 / 10 positive targets) without leakage."
        ),
    }
    with open(REPORTS_RD_DIR / "05_chronological_split_summary.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print("=== PHASE 5 CHRONOLOGICAL SPLIT COMPLETE ===")
    print("Naive 70/15/15 Split Audit:")
    print(pd.DataFrame(naive_summary).to_string(index=False))
    print("\nAdjusted Hydrological-Wave Chronological Split (Saved):")
    print(pd.DataFrame(adjusted_summary).to_string(index=False))


if __name__ == "__main__":
    main()
