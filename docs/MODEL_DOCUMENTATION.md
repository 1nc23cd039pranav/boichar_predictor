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

- **Architecture:** Ultralytics `YOLO11n` (`imgsz=320`).
- **Serving Service:** [`backend/app/services/detection.py`](../backend/app/services/detection.py) (`POST /api/detect`)
- **Dataset:** `backend/data/roboflow_unified` (`crop`, `weed`, `straw_residue`, `other`).
- **Recorded 1-Epoch CPU Baseline (`checkpoints/detector_eval.json`):**
  - **mAP@50:** `0.0281` | **mAP@50-95:** `0.0167` | **Precision:** `0.0070` | **Recall:** `0.1813` (trained 1 epoch on `0.1` fraction). Explicitly flagged as experimental baseline requiring multi-epoch GPU training.

---

## 3. Residue Semantic Segmentation (`checkpoints/seg_resnet50.pt`)

- **Architecture:** TorchScript `ResNet-50 U-Net` + Excess-Red (`2R-G-B`) / HSV adaptive fallback (`mode="demo"`).
- **Serving Service:** [`backend/app/services/segmentation.py`](../backend/app/services/segmentation.py) (`POST /api/segment`)
- **Synthetic Benchmark (`checkpoints/segmentation_eval.json`, 40 quadrants in `backend/data/synthetic`):**
  - **Dice:** `0.8076` | **IoU:** `0.6785` | **Precision:** `0.7622` | **Recall:** `0.8600`
  - Explicitly documented as a synthetic pattern benchmark; real post-harvest field stubble pixel masks remain uncollected.

---

## 4. Spectral Reconstruction (`checkpoints/spectral_gan.pt`)

- **Output:** 31 reflectance bands (`400–1000 nm`, 20 nm spacing), linear interpolation at `970 nm`, $\text{MC}$ and $\text{LCR}$ calculation.
- **Limitation:** Pretrained on vegetative Agro-HSR (sweet potato canopy); crop-adaptive RGB heuristics report `mode="demo"`. Domain shift to senescent straw remains unvalidated.

---

## 5. Lab Biochar Yield Prediction & Explainability (`backend/ml/train_biochar_yield.py`)

- **Contract Path:** `backend/data/lab/biochar_experiments.csv`
- **Features:** `feedstock_type`, `dry_mass_kg`, `moisture_pct`, `ash_pct`, `volatile_matter_pct`, `fixed_carbon_pct`, `carbon_pct`, `temperature_c`, `residence_time_min`, `heating_rate_c_min` -> target `biochar_yield_pct`.
- **Current Checkpoint Status (`checkpoints/biochar_yield_eval.json`):** `"status": "awaiting_experimental_dataset"`.
- **Runtime Behavior:** [`backend/app/routers/modeling.py`](../backend/app/routers/modeling.py) (`POST /api/predict-biochar`) explicitly tags predictions as `source_type="mathematical_estimate"` with local sensitivity attribution deltas until a verified lab CSV populates `biochar_yield_xgb.joblib`.
