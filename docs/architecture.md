# Architecture & Pipeline Specification

This document details the software architecture, mathematical formulations, and engineering design of the Agri-Residue Biochar & Crop Management Platform.

---

## 1. High-Level Architecture Diagram

```mermaid
graph TD
    A[Field Photograph (Smartphone RGB)] --> B[Stage 1: Calibration & Rectification]
    B -->|Homography Warp & Gray-World WB| C[Rectified Field Image]
    C --> D[Stage 2: Residue Segmentation]
    D -->|Mask & Pixel Counts| E[Surface Cover Ratio SCR]
    C --> F[Stage 3: Spectral Reconstruction]
    D -->|Residue ROI Mask| F
    F -->|31 Bands: 400-1000 nm| G[Spectral Features: R680, R970, MC, LCR]
    E & G --> H[Stage 4: Pyrolysis Yield Modeling]
    H -->|Dry Mass, Yield Range, Offsets| I[Biochar Estimates & C:N Flag]
    I & G --> J[Stage 5: Agronomic Advisory Engine]
    J -->|Gemini 2.5 Flash / Rule Fallback| K[Crop Rotation & Fertilizer Plan]
    K --> L[Interactive Web UI & Downloadable PDF Report]
```

---

## 2. Pipeline Stages & Formulations

### Stage 1: Geometric Calibration & Colour Rectification
- **Calibration Target**: Standard ID-1 card ($8.56\text{ cm} \times 5.398\text{ cm}$, aspect ratio $\approx 1.586$) placed in the field of view.
- **Card Detection**: Adaptive Gaussian thresholding $\rightarrow$ contour approximation $\rightarrow$ aspect ratio and polygon convexity filtering.
- **Homography Transformation**:
  $$\mathbf{x}' = \mathbf{H} \mathbf{x}$$
  Transforms camera perspective coordinates $\mathbf{x}$ to rectified top-down orthogonal coordinates $\mathbf{x}'$.
- **White Balance**: Gray World assumption:
  $$I_{c}^{\text{corr}}(x, y) = I_c(x, y) \cdot \frac{\frac{1}{3} \sum_{k \in \{R,G,B\}} \mu_k}{\mu_c}$$
- **Fallback**: If card is absent or obscured, image is processed unwarped with a prominent warning flag.

---

### Stage 2: Semantic Residue Segmentation
- **Goal**: Segment crop residue (stubble/straw) from bare soil, weeds, and shadows.
- **Model**: U-Net architecture with ImageNet-pretrained ResNet-50 encoder (MobileNetV2 as lightweight baseline).
- **Loss Function**:
  $$\mathcal{L}_{\text{seg}} = 0.5 \cdot \mathcal{L}_{\text{BCE}} + 0.5 \cdot \mathcal{L}_{\text{Dice}}$$
- **Metric Extraction**:
  $$\text{SCR} = \frac{N_{\text{residue}}}{N_{\text{total\_pixels}}}$$
- **Demo Heuristic**: In the absence of trained GPU weights, uses an adaptive colour-space heuristic (Excess Red Index $2R - G - B$ and HSV saturation gating) to ensure full interactive operation.

---

### Stage 3: Spectral Super-Resolution (RGB $\rightarrow$ Hyperspectral)
- **Spectral Bands**: 31 discrete bands from $400\text{ nm}$ to $1000\text{ nm}$ in $20\text{ nm}$ increments.
- **Interpolation at 970 nm**: Water absorption feature is estimated via linear interpolation between the $960\text{ nm}$ and $980\text{ nm}$ band centers:
  $$R_{970} = 0.5 \cdot (R_{960} + R_{980})$$
- **Biochemical Proxies**:
  - **Lignin Absorption**: $R_{680}$ (normalized relative reflectance at $680\text{ nm}$).
  - **Moisture Content (MC)**:
    $$\text{MC} = \text{clip}\left(0.55 \cdot (1.0 - R_{970}) + 0.05, 0.05, 0.60\right)$$
  - **Lignin-to-Cellulose Ratio (LCR)**:
    $$\text{LCR} = \frac{R_{680}}{\max(R_{970}, 0.01)} \times 0.95$$

---

### Stage 4: Pyrolysis Yield & Stoichiometric Modeling
- **Biomass Volume**:
  $$V_{\text{biomass}} = A \times \text{SCR} \times h_{\text{stub}} \quad [\text{m}^3]$$
- **Dry Mass**:
  $$M_{\text{dry}} = V_{\text{biomass}} \times \rho_{\text{bulk}} \times (1 - \text{MC}) \quad [\text{kg}]$$
- **Biochar Yield (Retort Pyrolysis)**:
  $$Y_{\text{biochar}} = M_{\text{dry}} \times \left(\alpha \cdot \text{LCR} + \beta \cdot (1 - \text{MC})\right) \quad [\text{kg}]$$
  where $\alpha = 0.42$ and $\beta = 0.18$.
- **Uncertainty Quantification**: 1,000-iteration Monte Carlo sampling incorporating:
  - $\pm 20\%$ error on stubble height $h_{\text{stub}}$
  - $\pm 10\%$ error on moisture content $\text{MC}$
  - $\pm 10\%$ error on LCR
  Yield is reported as [Low (P10), Central (P50), High (P90)].
- **Illustrative Soil Offsets**:
  $$\text{N\_offset} = \min(\omega \cdot \ln(Y_{\text{biochar}} + 1) \times 100, 35\%) \quad (\omega = 0.04)$$
  $$\text{P\_offset} = \min(\psi \cdot Y_{\text{biochar}} \times 100, 25\%) \quad (\psi = 0.02)$$

---

### Stage 5: Agronomic Rotation & Management Advisory Engine
- **Engine**: Google Gemini 2.5 Flash via structured prompt engineering.
- **Safety Interlock (C:N Ratio Guard)**:
  - If $\text{LCR} > 1.4$, high microbial nitrogen immobilization is guaranteed.
  - The engine **mandates a legume crop** (Chickpea, Lentil, Soybean, Moong) as the subsequent rotation crop to fix atmospheric nitrogen and prevent seedling chlorosis.
- **Deterministic Agronomic Fallback**:
  - Executes automatically if API key is absent, rate-limited, or offline.
  - Guarantees complete, deterministic recommendations without blocking UI or PDF generation.
