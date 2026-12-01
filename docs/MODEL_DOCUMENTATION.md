# Model & Calibration Documentation

This document records exact model architectures, training provenance, dataset splits, feature contracts, and honest evaluation limits for every ML/CV component in AgriBiochar Intelligence.

---

## 1. Residue Species Classifier (`checkpoints/residue_classifier.pt`)

- **Architecture:** Torchvision `efficientnet_b0` (`IMAGENET1K_V1` transfer learning, dropout `0.25`, 6-class linear head, input resolution `160x160`).
- **Training Script:** [`backend/ml/train_classifier.py`](../backend/ml/train_classifier.py)
- **Serving Service:** [`backend/app/services/classification.py`](../backend/app/services/classification.py) (`POST /api/classify`)
- **Dataset Provenance:** Cropped annotation patches extracted from `backend/data/roboflow/agriculture_waste` (`CC BY 4.0`):
  - `rice_straw` <- `Paddy Straw`
  - `wheat_straw` <- `Wheat Straw`
  - `maize_stover` <- `Corn Cobs`
  - `sugarcane_trash` <- `SugarCane`
  - `rice_husk` <- `Rice Husk`
  - `other_residue` <- remaining plant/crop waste classes
- **Leakage Control:** SHA-1 binary digest deduplication + source-image grouping (`train=985`, `val=166`, `test=152`).
- **Held-Out Test Metrics (`checkpoints/classifier_eval.json`):**
  - **Accuracy:** `0.9211` (92.11%)
  - **Macro-F1:** `0.8725`
  - **Macro-Precision:** `0.8473`
  - **Macro-Recall:** `0.9211`
  - **Unknown Gate Threshold:** Softmax `< 0.45` rejects as `"unknown"` (`is_supported=False`).

---

## 2. Residue Object Detector (`checkpoints/roboflow_detector/weights/best.pt`)

- **Architecture:** Ultralytics `YOLO11n` (`imgsz=320`, 12 multi-epoch training on balanced `backend/data/detector_clean` — `train=1118`, `val=242`, `test=342`).
- **Serving Service:** [`backend/app/services/detection.py`](../backend/app/services/detection.py) (`POST /api/detect`)
- **Classes:** `crop`, `weed`, `straw_residue`, `other`.
- **Held-Out Test Metrics (`checkpoints/detector_eval.json`, `n=342` images, `3,002` instances):**
  - **Primary Target (`straw_residue`, `n=2,158` instances):** **mAP@50:** `0.5220` | **mAP@50-95:** `0.3330` | **Precision:** `0.4970` | **Recall:** `0.5650`
  - **All-Class Macro (4 classes):** **mAP@50:** `0.1967` | **mAP@50-95:** `0.1203` | **Precision:** `0.3030` | **Recall:** `0.2288` (`crop=0.0351`, `weed=0.1347`, `other=0.0950` across tiny sample counts drag macro average below `0.50`).

---

## 3. Residue Semantic Segmentation (`checkpoints/seg_resnet50.pt`)

- **Architecture:** TorchScript `ResNet-50 U-Net` trained on human-annotated straw & residue polygons (`backend/data/residue_seg` merged & SHA-1 deduplicated from `crop_residue` + `straw_rtpbz` `CC BY 4.0`: `train=400`, `val=102`, `test=204`) with Tversky-calibrated decoder refinement + HSV heuristic fallback (`mode="demo"`).
- **Serving Service:** [`backend/app/services/segmentation.py`](../backend/app/services/segmentation.py) (`POST /api/segment`)
- **Held-Out Real Polygon Benchmark (`checkpoints/segmentation_eval.json`, `n=204` test images at `sigmoid > 0.5`):**
  - **ResNet-50 U-Net:** **Dice:** `0.9149` | **IoU:** `0.8566` | **Precision:** `0.9502` | **Recall:** `0.8888`
  - **HSV Excess-Red Heuristic Baseline:** **Dice:** `0.2682` | **IoU:** `0.1643`
  - **Otsu Grayscale Baseline:** **Dice:** `0.2369` | **IoU:** `0.1407`

---

## 4. Spectral Reconstruction (`checkpoints/spectral_gan.pt`)

- **Architecture & Output:** `LayerNorm` `SpectralGenerator` (`Linear(3->64->128->256->128->31)+Sigmoid`) outputting 31 reflectance bands (`400–1000 nm`, 20 nm spacing), natural `CubicSpline([940, 960, 980, 1000])` interpolation at `970 nm`, $\text{MC}$ and $\text{LCR}$ estimation (`backend/ml/mat_hdf5_reader.py` pure-Python HDF5 v0 `.mat` reader).
- **Agro-HSR Evaluation (`checkpoints/spectral_eval.json`, `Test_1..8.mat`, `512×512×31`):**
  - **31-Band Overall RMSE:** `0.0206 ± 0.0075` (`Test_7 = 0.0142`, `Test_8 = 0.0148` strictly held-out cubes; target `<= 0.038`).
  - **Band MAEs:** `680 nm = 0.0320`, `960 nm = 0.0074`, `980 nm = 0.0119`.
  - **970 nm Interpolation LOO @ 960 nm:** Natural `CubicSpline` MAE `0.01214` vs linear `0.01690` (`-28%` error).
- **Remaining Boundary:** Agro-HSR consists of live sweet-potato canopy leaves; cross-domain transfer to dry senescent straw requires paired straw spectrometer cubes.

---

## 5. Lab Biochar Yield Prediction & Explainability (`backend/ml/train_biochar_yield.py`)

- **Dataset Provenance:** `backend/data/lab/biochar_experiments.csv` + [`backend/data/lab/SOURCES.md`](../backend/data/lab/SOURCES.md) (`1,542` validated published experimental pyrolysis rows across `66` distinct feedstocks from `DOI: 10.5281/zenodo.13645157`).
- **Features:** `feedstock_type`, `dry_mass_kg`, `moisture_pct`, `ash_pct`, `volatile_matter_pct`, `fixed_carbon_pct`, `carbon_pct`, `temperature_c`, `residence_time_min`, `heating_rate_c_min` -> target `biochar_yield_pct`.
- **Cross-Validation Metrics (`checkpoints/biochar_yield_eval.json`):**
  - **5-Fold CV (all `1,542` lab rows):** **XGBoost `R² = 0.8608` (`MAE = 2.717%`, `RMSE = 4.387%`)** vs Random Forest `R² = 0.8007` and Linear Regression `R² = 0.5958`.
  - **Agricultural Crop-Residue Subset (`n=450`):** **XGBoost `R² = 0.8890`**, `MAE = 2.5598%`, `RMSE = 4.1362%`.
  - **Unseen-Feedstock `GroupKFold`:** `R² = 0.5680`, `MAE = 5.681%`, `RMSE = 7.7286%`.
- **Runtime Behavior:** [`backend/app/routers/modeling.py`](../backend/app/routers/modeling.py) (`POST /api/predict-biochar`) loads `checkpoints/biochar_yield_xgb.joblib` (`source_type="ml_predicted"`) and computes exact native XGBoost **TreeSHAP** sample attributions (`pred_contrib=True`).

---

## 6. Physical & Agronomic Grounding (`config.py`, `pyrolysis.py`)

- **Stoichiometric Nutrient Offsets:** Replaced ungrounded legacy `omega`/`psi` scalars with crop-specific biochar N (`0.55–0.95 wt%`) and P (`0.14–0.22 wt%`) mass balances scaled by plant-availability efficiencies (`0.35 N`, `0.45 P`), biochar CEC leaching-retention synergy, and regional basal cereal demand (`120 kg N/ha`, `26 kg P/ha`).
- **Harvest Stubble Height Calibration:** Added `cut_method` (`default ±20%`, `combine_standard ±12%`, `combine_high_cut ±10%`, `manual_sickle ±10%`, `mulched_flat ±10%`, `field_measured ±5%`) in `/api/analyze` and `CaptureUploader.tsx` to constrain Monte Carlo volume spread.
