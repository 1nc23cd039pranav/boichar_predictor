"""
train_regression.py - Training script for empirical and ML regression models.

Predicts biochar yield from field features:
  Features:
    - Surface Cover Ratio (SCR)
    - Moisture Content (MC)
    - Stubble Height (h_stub)
    - Lignin-to-Cellulose Ratio (LCR, derived from 680 nm & 960-980 nm bands)
    - Field Area (m^2)
  Target:
    - Biochar yield (kg)

Algorithms:
  - Random Forest Regressor
  - Gradient Boosting Regressor (LightGBM/XGBoost/scikit-learn)
  - Comparison against empirical stoichiometry formula

NOTE: Without real laboratory retort pyrolysis data, operates in demo mode
      evaluating against self-consistent synthetic data.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import GLOBAL_SEED, CHECKPOINT_DIR
from app.services.pyrolysis import compute_yield


def train_regression(n_samples: int = 1000, seed: int = GLOBAL_SEED):
    try:
        from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
        from sklearn.metrics import mean_absolute_error, r2_score
        from sklearn.model_selection import train_test_split
    except ImportError:
        print("[ERROR] scikit-learn is required. Install scikit-learn to train regression models.")
        return

    print(f"Generating {n_samples} self-consistent training points (seed={seed})...")
    rng = np.random.default_rng(seed)

    crops = ["wheat", "rice", "maize"]
    crop_map = {"wheat": 0, "rice": 1, "maize": 2}

    X = []
    y = []

    for _ in range(n_samples):
        crop = rng.choice(crops)
        scr = float(rng.uniform(0.05, 0.95))
        mc = float(rng.uniform(0.05, 0.45))
        lcr = float(rng.uniform(0.6, 2.2))
        area = float(rng.uniform(100.0, 5000.0))
        height = float(rng.uniform(0.04, 0.15))

        res = compute_yield(crop=crop, scr=scr, mc=mc, lcr=lcr, area_m2=area, height_m=height)
        true_yield = res.biochar_yield.central

        # Feature vector: [crop_id, scr, mc, lcr, area, height]
        X.append([crop_map[crop], scr, mc, lcr, area, height])
        y.append(true_yield)

    X = np.array(X, dtype=np.float32)
    y = np.array(y, dtype=np.float32)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=seed)

    # Train Random Forest
    rf = RandomForestRegressor(n_estimators=100, random_state=seed)
    rf.fit(X_train, y_train)
    rf_preds = rf.predict(X_test)
    rf_r2 = r2_score(y_test, rf_preds)
    rf_mae = mean_absolute_error(y_test, rf_preds)

    # Train Gradient Boosting
    gbr = GradientBoostingRegressor(n_estimators=100, random_state=seed)
    gbr.fit(X_train, y_train)
    gbr_preds = gbr.predict(X_test)
    gbr_r2 = r2_score(y_test, gbr_preds)
    gbr_mae = mean_absolute_error(y_test, gbr_preds)

    print("--- Regression Training Results (Self-Consistency) ---")
    print(f"Random Forest     : R2 = {rf_r2:.4f}, MAE = {rf_mae:.2f} kg")
    print(f"Gradient Boosting : R2 = {gbr_r2:.4f}, MAE = {gbr_mae:.2f} kg")
    print("NOTE: Ground truth generated via empirical stoichiometry (circular evaluation).")
    print("      Does not substitute for retort biochar laboratory measurements.")

    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    out_file = CHECKPOINT_DIR / "regression_summary.txt"
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(f"Random Forest R2: {rf_r2:.4f}, MAE: {rf_mae:.2f}\n")
        f.write(f"Gradient Boosting R2: {gbr_r2:.4f}, MAE: {gbr_mae:.2f}\n")
    print(f"[OK] Summary saved to {out_file}")


def main():
    parser = argparse.ArgumentParser(description="Train biochar yield regression models")
    parser.add_argument("--samples", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=GLOBAL_SEED)
    args = parser.parse_args()

    train_regression(n_samples=args.samples, seed=args.seed)


if __name__ == "__main__":
    main()
