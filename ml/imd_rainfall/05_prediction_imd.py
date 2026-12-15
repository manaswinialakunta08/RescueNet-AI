"""Stage 5 (Dataset 5): Reproducible Next-Day IMD District Rainfall Prediction Pipeline.

Loads ExtraTrees_Tuned artifacts trained on 33 verified Telangana districts (2005-2025 IMD 0.25-deg)
and validates chronological 30-day district history before generating next-day forecasts.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_IMD_DIR = PROJECT_ROOT / "ml" / "models" / "imd_rainfall"
PROC_IMD_DIR = PROJECT_ROOT / "data" / "processed" / "imd_rainfall"


@lru_cache(maxsize=1)
def load_artifacts() -> tuple[Any, dict, dict]:
    model_path = MODELS_IMD_DIR / "best_imd_model.joblib"
    meta_path = MODELS_IMD_DIR / "model_metadata.json"
    feat_path = MODELS_IMD_DIR / "feature_columns.json"
    if not (model_path.exists() and meta_path.exists() and feat_path.exists()):
        raise FileNotFoundError(f"Missing IMD model artifacts under {MODELS_IMD_DIR}")
    model = joblib.load(model_path)
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    feat_cfg = json.loads(feat_path.read_text(encoding="utf-8"))
    return model, metadata, feat_cfg


def classify_imd_24h_rainfall(mm_24h: float) -> str:
    """Official IMD Table 1.5 / 12.12 24h rainfall classification (mm ending 08:30 IST)."""
    if mm_24h <= 0.0:
        return "No Rain"
    if mm_24h < 2.5:
        return "Very Light Rainfall"
    if mm_24h < 15.6:
        return "Light Rainfall"
    if mm_24h < 64.5:
        return "Moderate Rainfall"
    if mm_24h < 115.6:
        return "Heavy Rainfall"
    if mm_24h < 204.5:
        return "Very Heavy Rainfall"
    return "Extremely Heavy Rainfall"


def validate_and_build_features(
    district: str,
    daily_history_30d: list[dict],
    state_context: dict | None = None,
    metadata: dict | None = None,
    feat_cfg: dict | None = None,
) -> tuple[pd.DataFrame, dict[str, Any], list[str]]:
    """Validate strictly consecutive 30-day IMD district history and construct ordered features."""
    if metadata is None or feat_cfg is None:
        _, metadata, feat_cfg = load_artifacts()

    known_districts = metadata.get("known_districts", [])
    if district not in known_districts:
        raise ValueError(f"Unknown Telangana district '{district}'. Expected one of {len(known_districts)} known districts.")

    if not daily_history_30d or len(daily_history_30d) < 30:
        raise ValueError(f"At least 30 consecutive daily records [t-29d .. t] are required; got {len(daily_history_30d or [])}.")

    df = pd.DataFrame(daily_history_30d).copy()
    if "date" not in df.columns or "rainfall_mean_mm" not in df.columns:
        raise ValueError("Each daily record must include 'date' (YYYY-MM-DD) and 'rainfall_mean_mm'.")

    df["obs_date"] = pd.to_datetime(df["date"], errors="coerce")
    if df["obs_date"].isna().any():
        raise ValueError("Invalid date format found in daily_history_30d; expected YYYY-MM-DD.")
    df = df.sort_values("obs_date").reset_index(drop=True)

    # Use last 30 consecutive days
    if len(df) > 30:
        df = df.iloc[-30:].reset_index(drop=True)

    diffs = df["obs_date"].diff().dropna().dt.days
    if not (diffs == 1).all():
        raise ValueError("Gaps or duplicate dates detected in the trailing 30-day window; strictly consecutive daily observations required.")

    rain_vals = pd.to_numeric(df["rainfall_mean_mm"], errors="coerce").to_numpy(dtype=float)
    if not np.all(np.isfinite(rain_vals)) or np.any(rain_vals < 0.0):
        raise ValueError("All rainfall_mean_mm values must be finite and >= 0.0 mm.")

    if "rainfall_max_mm" in df.columns and df["rainfall_max_mm"].notna().all():
        max_vals = pd.to_numeric(df["rainfall_max_mm"], errors="coerce").to_numpy(dtype=float)
        if not np.all(np.isfinite(max_vals)) or np.any(max_vals < 0.0):
            raise ValueError("All rainfall_max_mm values must be finite and >= 0.0 mm.")
        rain_max_curr = float(max_vals[-1])
    else:
        rain_max_curr = float(rain_vals[-1])

    warnings: list[str] = []
    if state_context is not None:
        state_mean_mm = float(state_context["state_mean_mm"])
        state_max_mm = float(state_context["state_max_mm"])
        state_diff_1d = float(state_context["state_diff_1d"])
        districts_rain_ge10mm = int(state_context["districts_rain_ge10mm"])
    else:
        state_mean_mm = float(rain_vals[-1])
        state_max_mm = float(rain_max_curr)
        state_diff_1d = float(rain_vals[-1] - rain_vals[-2])
        districts_rain_ge10mm = int(rain_vals[-1] >= 10.0)
        warnings.append(
            "State-wide daily context (state_mean_mm, state_max_mm, state_diff_1d, districts_rain_ge10mm) was omitted "
            "and proxied from the target district alone."
        )

    latest_date = pd.Timestamp(df["obs_date"].iloc[-1])
    if latest_date.year >= 2025:
        warnings.append(
            "2025 IMD RF25 annual file is the latest update; verify final vs provisional archival status with IMD Pune before operational citation."
        )
    if district in ("Hyderabad", "Narayanpet"):
        warnings.append(
            f"{district} is smaller than a 0.25-deg (~27 km) grid cell interior and uses the nearest Telangana grid cell center."
        )

    month = int(latest_date.month)
    dayofyear = int(latest_date.dayofyear)
    row_dict = {
        "rain_current_mm": float(rain_vals[-1]),
        "rain_max_cell_mm": float(rain_max_curr),
        "rain_lag_1d": float(rain_vals[-2]),
        "rain_lag_2d": float(rain_vals[-3]),
        "rain_lag_3d": float(rain_vals[-4]),
        "rain_lag_7d": float(rain_vals[-8]),
        "rain_diff_1d": float(rain_vals[-1] - rain_vals[-2]),
        "state_mean_mm": state_mean_mm,
        "state_max_mm": state_max_mm,
        "state_diff_1d": state_diff_1d,
        "districts_rain_ge10mm": districts_rain_ge10mm,
        "rain_roll_mean_3d": float(np.mean(rain_vals[-3:])),
        "rain_roll_max_3d": float(np.max(rain_vals[-3:])),
        "rain_roll_std_3d": float(np.std(rain_vals[-3:], ddof=1)),
        "rain_roll_mean_7d": float(np.mean(rain_vals[-7:])),
        "rain_roll_max_7d": float(np.max(rain_vals[-7:])),
        "rain_roll_std_7d": float(np.std(rain_vals[-7:], ddof=1)),
        "rain_roll_mean_14d": float(np.mean(rain_vals[-14:])),
        "rain_roll_max_14d": float(np.max(rain_vals[-14:])),
        "rain_roll_std_14d": float(np.std(rain_vals[-14:], ddof=1)),
        "rain_roll_mean_30d": float(np.mean(rain_vals[-30:])),
        "rain_roll_max_30d": float(np.max(rain_vals[-30:])),
        "rain_roll_std_30d": float(np.std(rain_vals[-30:], ddof=1)),
        "month": month,
        "dayofyear": dayofyear,
        "doy_sin": float(np.sin(2.0 * np.pi * dayofyear / 365.25)),
        "doy_cos": float(np.cos(2.0 * np.pi * dayofyear / 365.25)),
        "month_sin": float(np.sin(2.0 * np.pi * (month - 1) / 12.0)),
        "month_cos": float(np.cos(2.0 * np.pi * (month - 1) / 12.0)),
        "is_sw_monsoon_jun_sep": int(month in (6, 7, 8, 9)),
        "district": district,
    }
    ordered_cols = feat_cfg["feature_columns_in_order"]
    features_df = pd.DataFrame([{c: row_dict[c] for c in ordered_cols}], columns=ordered_cols)

    ctx_info = {
        "base_date": str(latest_date.date()),
        "target_date": str((latest_date + pd.Timedelta(days=1)).date()),
        "persistence_baseline_mm": float(rain_vals[-1]),
    }
    return features_df, ctx_info, warnings


def predict_next_day_imd(
    district: str,
    daily_history_30d: list[dict],
    state_context: dict | None = None,
) -> dict[str, Any]:
    model, metadata, feat_cfg = load_artifacts()
    features_df, ctx_info, warnings = validate_and_build_features(
        district=district,
        daily_history_30d=daily_history_30d,
        state_context=state_context,
        metadata=metadata,
        feat_cfg=feat_cfg,
    )
    pred_mm = float(max(0.0, model.predict(features_df)[0]))
    return {
        "component_name": "imd_gridded_rainfall",
        "readiness_status": "PARTIALLY READY",
        "approved_for_application": True,
        "district": district,
        "base_date": ctx_info["base_date"],
        "target_date": ctx_info["target_date"],
        "observation_window": "24h accumulated rainfall ending 0300 UTC (08:30 IST)",
        "unit": "mm/day",
        "model_name": metadata["selected_ml_model"],
        "predicted_next_day_rainfall_mm": round(pred_mm, 3),
        "predicted_imd_category": classify_imd_24h_rainfall(pred_mm),
        "persistence_baseline_mm": round(ctx_info["persistence_baseline_mm"], 3),
        "warnings": warnings,
        "scope_disclaimer": metadata["scope_disclaimer"],
    }


def _self_test() -> None:
    test_path = PROC_IMD_DIR / "imd_test.csv"
    daily_path = PROC_IMD_DIR / "imd_telangana_district_daily.csv"
    test_df = pd.read_csv(test_path)
    daily_df = pd.read_csv(daily_path)

    sample = test_df[test_df["rainfall_mean_mm"] > 10.0].iloc[0]
    dist = str(sample["district"])
    base_date = pd.Timestamp(sample["obs_date"])
    hist_df = daily_df[
        (daily_df["district"] == dist)
        & (pd.to_datetime(daily_df["date"]) >= base_date - pd.Timedelta(days=29))
        & (pd.to_datetime(daily_df["date"]) <= base_date)
    ].sort_values("date")

    state_ctx = {
        "state_mean_mm": float(sample["state_mean_mm"]),
        "state_max_mm": float(sample["state_max_mm"]),
        "state_diff_1d": float(sample["state_diff_1d"]),
        "districts_rain_ge10mm": int(sample["districts_rain_ge10mm"]),
    }
    res = predict_next_day_imd(
        district=dist,
        daily_history_30d=hist_df[["date", "rainfall_mean_mm", "rainfall_max_mm"]].to_dict(orient="records"),
        state_context=state_ctx,
    )

    model, _, feat_cfg = load_artifacts()
    direct_pred = float(max(0.0, model.predict(pd.DataFrame([sample])[feat_cfg["feature_columns_in_order"]])[0]))
    parity_diff = abs(res["predicted_next_day_rainfall_mm"] - round(direct_pred, 3))
    assert parity_diff <= 1e-3, f"Parity mismatch: {parity_diff}"
    print("=== IMD PREDICTION SELF-TEST PASSED ===")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    _self_test()
