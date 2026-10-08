# Data Card — Agri-Residue Biochar Platform

## 1. Datasets Used

### 1.1 CropAndWeed Dataset
- **Primary Source**: Steffen et al., *CropAndWeed: A Dataset for In-Field Visual Phenotyping and Plant Detection*.
- **Domain**: RGB field imagery with bounding boxes and semantic masks for crops and weeds.
- **Role in Project**: Used as the surrogate dataset for training semantic segmentation models (ResNet-50 U-Net and MobileNetV2 U-Net).
- **Critical Limitation & Gap**: CropAndWeed annotates standing green crops and weed classes, **not post-harvest stubble or flat crop residue**. In this project, residue segmentation is approximated or run via colour-heuristic thresholding in demo mode. True residue ground truth does not exist in the public domain for these target crops.

### 1.2 Agro-HSR (Hyperspectral Reflectance) Dataset
- **Primary Source**: Public agricultural hyperspectral dataset (sweet potato canopy reflectance, 400–1000 nm).
- **Domain**: Paired RGB and 31-band hyperspectral cubes (20 nm intervals).
- **Role in Project**: Serves as the training target for the RGB-to-Spectral GAN (spectral super-resolution).
- **Critical Limitation & Gap**: **Spectral Domain Shift**. Sweet potato canopy is living, hydrated green vegetative matter (strong chlorophyll absorption at 680 nm, steep red edge, cellular water content). Crop residue (stubble, straw) consists of senescent, desiccated lignocellulosic plant material with flattened red edges and elevated lignin/cellulose absorptions. Using sweet potato spectra to reconstruct stubble spectra is an unvalidated domain shift, explicitly noted in all reports.

---

## 2. Lab Measurements & Synthetic Replacements

Because physical laboratory equipment (spectroradiometer, drying ovens, retort biochar pyrolysis furnace, elemental analyzers) does not exist for this software implementation:

| Physical Measurement | Replacement Approach | Reliability Status | Label in System |
|---|---|---|---|
| Retort Biochar Yield (kg) | Empirical formula based on dry mass and LCR: $Y = M_{\text{dry}} \times (0.42 \times \text{LCR} + 0.18 \times (1 - \text{MC}))$ | Empirical stoichiometry model | **Estimated / Simulated** |
| Laboratory Moisture Content (MC) | Spectral proxy via $R_{970}$ absorption band (interpolated from 960 & 980 nm) | Heuristic inverse relation | **Estimated** |
| Lignin-to-Cellulose Ratio (LCR) | Spectral band ratio: $R_{680} / R_{970}$ normalized | Heuristic proxy | **Estimated** |
| 31-band Reflectance Curve | Seeded synthetic baseline or conditional GAN generator | Synthetic / Modeled | **Simulated Spectrum** |
| Stubble Height ($h_{\text{stub}}$) | Combine harvester default ($0.08\text{ m}$ for wheat, $0.10\text{ m}$ for rice, $0.12\text{ m}$ for maize) | User input / Default with $\pm 20\%$ uncertainty | **Estimated Height** |
| Nitrogen & Phosphorus Offsets | Empirical logarithmic and linear factors ($\omega=0.04$, $\psi=0.02$) | Illustrative agronomic heuristic | **Illustrative Offset** |

---

## 3. Data Download & Preparation Instructions

### CropAndWeed Download:
1. Download CropAndWeed images and labels from the official repository.
2. Place RGB images into `data/crop_and_weed/images/` and masks into `data/crop_and_weed/masks/`.
3. Run training:
   ```bash
   python backend/ml/train_seg.py --data-dir data/crop_and_weed
   ```

### Agro-HSR Download:
1. Download Agro-HSR hyperspectral cubes.
2. Extract reflectance data into `data/agro_hsr/`.
3. Run GAN training:
   ```bash
   python backend/ml/train_gan.py --data-dir data/agro_hsr
   ```
