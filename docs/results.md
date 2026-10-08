# Evaluation Results

> Generated: 2026-10-08 22:14

> [!IMPORTANT]
> **DEMO MODE**: No trained model weights are present. All segmentation and
> spectral metrics below are placeholder values generated from seeded random
> noise, clearly labelled as such. They do NOT represent measured model
> performance. Run `make train-seg` and `make train-gan` with real data first.

---

## 1. Segmentation

### 1.1 ResNet-50 U-Net vs Baselines

| Model | Dice (mean ± std) | mIoU (mean ± std) | Seeds | Note |
|---|---|---|---|---|
| ResNet-50 U-Net | NOT EVALUATED | NOT EVALUATED | 3 | NOT EVALUATED – real residue masks unavailable |
| MobileNetV2 U-Net | NOT EVALUATED | NOT EVALUATED | 3 | NOT EVALUATED – real residue masks unavailable |
| Otsu threshold | — | — | — | Not implemented in demo mode |

### 1.2 Paper Targets vs Actual (DEMO MODE)

| Metric | Paper Target | Actual (demo) | Status |
|---|---|---|---|
| Wheat Dice | 0.932 | NOT EVALUATED | NOT TESTED |
| Wheat mIoU | 0.874 | NOT EVALUATED | NOT TESTED |
| Rice Dice  | 0.911 | NOT EVALUATED | NOT TESTED |
| Rice mIoU  | 0.846 | NOT EVALUATED | NOT TESTED |

> **Why these are not tested:** Appropriate independent target data are unavailable.
> from the paper and require actual training data (CropAndWeed + residue labels).
> The paper does not provide the exact train split, hyperparameters, or confidence
> intervals, so reproduction is not guaranteed even with data.

### 1.3 Inference Latency

- Device: CPU (colour heuristic, demo mode)
- Batch size: 1
- Median latency: **2369.0 ms**
- P90 latency: 3652.9 ms
- Note: Warm-up excluded; median of 100 runs.
- Paper target: 42–51 ms
- Status: MISS (demo heuristic, not GPU model)

## 2. Spectral Reconstruction

> NOT EVALUATED – paired hyperspectral target cubes unavailable

| Metric | GAN | Baseline (L1-only) |
|---|---|---|
| Overall RMSE (31 bands) | NOT EVALUATED | NOT EVALUATED |
| 680 nm RMSE | NOT EVALUATED | — |
| 960 nm RMSE | NOT EVALUATED | — |
| 980 nm RMSE | NOT EVALUATED | — |

Paper target RMSE: ≤ 0.038 — Status: NOT TESTED

> **Note on 970 nm**: 970 nm is not a band centre. Water absorption is estimated
> by linear interpolation between the 960 nm and 980 nm bands, as documented.

## 3. Pyrolysis Yield Estimation

> NOT EVALUATED – independent laboratory yield measurements unavailable

- R²: **NOT EVALUATED**
- MAE: **NOT EVALUATED (kg)**

> The paper's R² target of 0.864 cannot be reproduced without lab data.
> Any R² computed here is a circular self-consistency check only.

## 4. Known Gaps and Limitations (Section 0)

- No real residue ground truth labels.
- CropAndWeed contains crop/weed annotations, not stubble masks.
- Agro-HSR is sweet potato; spectral domain shift to crop residue is unvalidated.
- omega and psi offset constants have no stated derivation.
- Stubble height default (0.08 m) is unvalidated; uncertainty is ±20%.
- The recommendation module is decision support, not validated agronomy.
