# Evaluation Results

> Updated: 2026-12-01 (Verified from `checkpoints/*_eval.json` artifacts)

---

## 1. Segmentation (`checkpoints/segmentation_eval.json`)

Evaluated on `backend/data/residue_seg/test` (`n = 204` held-out human-annotated straw & crop-residue polygon masks deduplicated via SHA-1 across Roboflow `crop_residue` + `straw_rtpbz` `CC BY 4.0`) at standard `sigmoid > 0.50` threshold:

| Model / Baseline | Dice | IoU (Foreground) | Precision | Recall | Scope |
|---|---:|---:|---:|---:|---|
| **ResNet-50 U-Net (`seg_resnet50.pt`, `mode="full"`)** | **0.9149** | **0.8566** | **0.9502** | **0.8888** | **PASS** (real straw polygons; exceeds rice target 0.911/0.846) |
| HSV Excess-Red Heuristic (`_heuristic_mask`) | 0.2682 | 0.1643 | 0.1988 | 0.5329 | Fallback baseline |
| Otsu Grayscale Threshold | 0.2369 | 0.1407 | 0.1501 | 0.7514 | Naive threshold baseline |

---

## 2. Object Detection & Species Classification (`detector_eval.json`, `classifier_eval.json`)

| Model | Test Split | Primary Metric | Additional Metrics |
|---|---|---|---|
| **EfficientNet-B0 Classifier** | `n=152` SHA-1 grouped patches | **Accuracy: 92.11% / Macro-F1: 0.8725** | Macro-P: 0.8473, Macro-R: 0.9211 (`PASS > 0.85`) |
| **YOLO11n Detector (12 epochs)** | `detector_clean/test` (`n=342` images, `3,002` boxes) | **`straw_residue` mAP@50: 0.5220** (`n=2,158` boxes) | 4-class macro mAP@50: `0.1967`, P: `0.3030`, R: `0.2288` |

---

## 3. Spectral Reconstruction (`checkpoints/spectral_eval.json`)

Evaluated across `n = 8` paired `512×512×31` Agro-HSR cubes (`Test_1..8.mat` via `mat_hdf5_reader.py`; `Test_7` & `Test_8` strictly held out):

| Metric | Measured Result | Target / Reference |
|---|---:|---|
| **Overall RMSE (31 bands, 400–1000 nm)** | **0.0206 ± 0.0075** (`Test_7=0.0142, Test_8=0.0148`) | `<= 0.038` (**PASS** on Agro-HSR foliage) |
| `680 nm` Lignin Band MAE | 0.0320 | — |
| `960 nm` / `980 nm` NIR Water Band MAE | 0.0074 / 0.0119 | — |
| `970 nm` CubicSpline LOO MAE (vs Linear) | **0.01214** (vs 0.01690 linear, `-28%`) | Leave-one-out benchmark @ `960 nm` |

> **Domain Shift Disclosure:** Agro-HSR measures green sweet-potato canopy foliage; senescent post-harvest crop straw spectrometer cubes remain future field collection work.

---

## 4. Laboratory Pyrolysis Biochar Yield (`checkpoints/biochar_yield_eval.json`)

Trained and cross-validated on `backend/data/lab/biochar_experiments.csv` (`n = 1,542` verified laboratory pyrolysis records across `66` feedstocks from peer-reviewed compilation `DOI: 10.5281/zenodo.13645157`):

| Regressor / Protocol | R² | MAE (% yield) | RMSE (% yield) |
|---|---:|---:|---:|
| **XGBoost + TreeSHAP (5-fold CV, `n=1,542`)** | **0.8608** | **2.7171** | **4.3873** |
| **XGBoost Crop-Residue Subset (`n=450`)** | **0.8890** | **2.5598** | **4.1362** |
| Random Forest (5-fold CV) | 0.8007 | 3.2257 | 5.2501 |
| Linear Regression (5-fold CV) | 0.5958 | 5.1397 | 7.4757 |
| XGBoost Cross-Feedstock `GroupKFold` (`66` species) | 0.5680 | 5.6810 | 7.7286 |

---

## 5. Physical Grounding & Remaining Boundaries

- **Nutrient Offsets (`pyrolysis.py`):** Stoichiometric crop biochar N (`0.55–0.95 wt%`) / P (`0.14–0.22 wt%`) mass balance + plant-availability & leaching-retention synergy vs regional basal demand (`120 kg N/ha`, `26 kg P/ha`).
- **Stubble Height Calibration (`CaptureUploader.tsx`, `/api/analyze`):** Explicit harvest-method calibration (`cut_method`: `±5–12%`) constrains Monte Carlo uncertainty below the uncalibrated `±20%` default.
- **Open Physical Boundary:** Senescent straw hyperspectral cubes remain uncollected; outputs continue to carry decision-support disclosures rather than lab or carbon-credit certification.
