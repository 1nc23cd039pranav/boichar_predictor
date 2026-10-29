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
2. Run the repository's `cnw/setup.py` and place the extracted dataset under
   `backend/data/cropandweed/`.
3. Convert semantic masks into binary standing-vegetation masks:
   ```bash
   cd backend
   python ml/prepare_cropandweed.py --source-dir data/cropandweed
   ```
4. Run vegetation pretraining:
   ```bash
   python ml/train_seg.py --data-dir data/cropandweed_processed --epochs 30
   ```
The resulting `checkpoints/seg_resnet50.pt` is a CropAndWeed vegetation proxy
checkpoint. It is not trained on post-harvest residue and must not be reported
as residue-model validation.

### Agro-HSR Download:
1. Download the Kaggle dataset (the current version is approximately 8.25 GB):
   ```bash
   cd backend
   python -c "import kagglehub; print(kagglehub.dataset_download('rifatsayeed/agrohsr', output_dir='data/agro_hsr'))"
   ```
2. Verify paired files exist under `data/agro_hsr/Agro-HSR/Test_RGB/` and
   `data/agro_hsr/Agro-HSR/Test_Spec/`.
3. Run spectral training:
   ```bash
   python ml/train_gan.py --data-dir data/agro_hsr --epochs 40
   ```
The trainer reads each HDF5 MATLAB cube (`cube`, shape `31 × H × W`),
averages the cube spatially, and trains the RGB-to-31-band generator. It saves
the TorchScript model at `checkpoints/spectral_gan.pt`.

### ARAD_1K / NTIRE-style MAT cubes

ARAD_1K provides public 31-band cubes over approximately 400–700 nm. The
dataset requires registration through CodaLab; it is not downloaded by this
repository. NTIRE spectral-recovery data uses a similar MAT-cube workflow.
After extracting either dataset into a directory containing `.mat` files, run:

```bash
cd backend
python ml/train_gan.py \
  --dataset mat \
  --data-dir data/arad_1k \
  --output-name spectral_arad_400_700.pt \
  --epochs 40
```

The MAT adapter synthesizes RGB inputs from three approximate bands and trains
against the mean spectral signature of each cube. Because ARAD_1K covers
400–700 nm rather than the app's 400–1000 nm target, its checkpoint is saved
separately and is **not** loaded by the production API. It is a pretraining
artifact only; a wavelength-compatible fine-tuning set is required before
wiring it into the app.
