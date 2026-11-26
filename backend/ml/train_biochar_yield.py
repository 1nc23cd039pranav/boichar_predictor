"""
train_biochar_yield.py - Phase 5: Experimental Biochar Yield ML Pipeline (Linear, RF, XGBoost + SHAP).

SCIENTIFIC INTEGRITY POLICY:
  - Evaluates ML regression strictly on verified experimental laboratory CSV data
    placed at `backend/data/lab/biochar_experiments.csv`.
  - Uses GroupKFold (grouped by feedstock_type when multiple feedstocks exist) to
    prevent cross-split data leakage, reporting MAE, RMSE, and R².
  - Never fabricates laboratory measurements or reports circular synthetic
    formula R² as real experimental accuracy.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold, KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
LAB_CSV = ROOT / "data" / "lab" / "biochar_experiments.csv"
CHECKPOINT_DIR = ROOT.parent / "checkpoints"
MODEL_OUT = CHECKPOINT_DIR / "biochar_yield_xgb.joblib"
EVAL_OUT = CHECKPOINT_DIR / "biochar_yield_eval.json"

REQUIRED_COLUMNS = [
    "feedstock_type",
    "dry_mass_kg",
    "moisture_pct",
    "ash_pct",
    "volatile_matter_pct",
    "fixed_carbon_pct",
    "carbon_pct",
    "temperature_c",
    "residence_time_min",
    "heating_rate_c_min",
    "biochar_yield_pct",
]

NUMERIC_FEATURES = [
    "dry_mass_kg",
    "moisture_pct",
    "ash_pct",
    "volatile_matter_pct",
    "fixed_carbon_pct",
    "carbon_pct",
    "temperature_c",
    "residence_time_min",
    "heating_rate_c_min",
]
CATEGORICAL_FEATURES = ["feedstock_type"]


def run_training() -> dict:
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    if not LAB_CSV.exists():
        status = {
            "status": "awaiting_experimental_dataset",
            "expected_csv_path": str(LAB_CSV),
            "required_columns": REQUIRED_COLUMNS,
            "trained": False,
            "metrics": None,
            "note": (
                "No experimental laboratory pyrolysis CSV found locally. "
                "The serving API provides an explicitly labelled mathematical baseline "
                "until verified laboratory measurements are supplied."
            ),
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }
        EVAL_OUT.write_text(json.dumps(status, indent=2), encoding="utf-8")
        return status

    df = pd.read_csv(LAB_CSV)
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns in {LAB_CSV}: {missing_cols}")
    df = df.dropna(subset=["biochar_yield_pct"]).reset_index(drop=True)
    if len(df) < 10:
        raise ValueError(f"At least 10 valid experimental rows needed, found {len(df)}")

    X = df[CATEGORICAL_FEATURES + NUMERIC_FEATURES]
    y = df["biochar_yield_pct"].astype(float).to_numpy()
    groups = df["feedstock_type"].astype(str).to_numpy()

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), NUMERIC_FEATURES),
            ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")), ("ohe", OneHotEncoder(handle_unknown="ignore"))]), CATEGORICAL_FEATURES),
        ]
    )

    from xgboost import XGBRegressor
    candidates = {
        "linear_regression": LinearRegression(),
        "random_forest": RandomForestRegressor(n_estimators=200, random_state=42),
        "xgboost": XGBRegressor(n_estimators=200, max_depth=4, learning_rate=0.06, random_state=42),
    }

    unique_groups = len(np.unique(groups))
    cv = GroupKFold(n_splits=min(5, unique_groups)) if unique_groups >= 3 else KFold(n_splits=min(5, len(df)), shuffle=True, random_state=42)

    results = {}
    best_name, best_rmse, best_pipe = None, float("inf"), None
    for name, est in candidates.items():
        pipe = Pipeline([("prep", preprocessor), ("model", est)])
        oof_preds = np.zeros_like(y, dtype=float)
        splits = cv.split(X, y, groups) if unique_groups >= 3 else cv.split(X, y)
        for tr_idx, va_idx in splits:
            pipe.fit(X.iloc[tr_idx], y[tr_idx])
            oof_preds[va_idx] = pipe.predict(X.iloc[va_idx])
        mae = float(mean_absolute_error(y, oof_preds))
        rmse = float(root_mean_squared_error(y, oof_preds))
        r2 = float(r2_score(y, oof_preds))
        results[name] = {"mae": round(mae, 4), "rmse": round(rmse, 4), "r2": round(r2, 4)}
        if rmse < best_rmse:
            best_rmse = rmse
            best_name = name
            best_pipe = pipe

    assert best_pipe is not None and best_name is not None
    best_pipe.fit(X, y)
    joblib.dump(
        {
            "pipeline": best_pipe,
            "model_name": best_name,
            "numeric_features": NUMERIC_FEATURES,
            "categorical_features": CATEGORICAL_FEATURES,
            "feature_ranges": {c: [float(df[c].min()), float(df[c].max())] for c in NUMERIC_FEATURES if df[c].notna().any()},
            "trained_at": datetime.now(timezone.utc).isoformat(),
        },
        MODEL_OUT,
    )

    # SHAP summary feature importance from tree model when supported
    shap_summary = {}
    try:
        import shap
        prep = best_pipe.named_steps["prep"]
        model = best_pipe.named_steps["model"]
        X_tr = prep.transform(X)
        if hasattr(X_tr, "toarray"):
            X_tr = X_tr.toarray()
        feat_names = list(prep.get_feature_names_out())
        explainer = shap.TreeExplainer(model) if best_name in {"random_forest", "xgboost"} else shap.LinearExplainer(model, X_tr)
        vals = explainer.shap_values(X_tr)
        mean_abs = np.abs(vals).mean(axis=0)
        shap_summary = {n: round(float(v), 4) for n, v in sorted(zip(feat_names, mean_abs), key=lambda kv: kv[1], reverse=True)[:10]}
    except Exception:
        pass

    payload = {
        "status": "evaluated_on_lab_dataset",
        "trained": True,
        "dataset": str(LAB_CSV),
        "n_rows": int(len(df)),
        "cv_strategy": "GroupKFold(feedstock_type)" if unique_groups >= 3 else "KFold",
        "selected_model": best_name,
        "metrics": results,
        "shap_global_importance": shap_summary,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    EVAL_OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    print(json.dumps(run_training(), indent=2))
