/**
 * MethodPage.tsx - Pipeline & mathematical formula documentation.
 */
import React from 'react';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Alert } from '../components/ui/Alert';
import { Stack } from '../components/layout/Stack';

const STAGES = [
  {
    step: '01',
    title: 'Camera Calibration & Normalization',
    body: `Standard ID-1 card (8.56 × 5.398 cm) candidates are detected via Canny edges and quadrilateral contour filtering.
A RANSAC homography produces a rectified view and px/cm scale under Gray-World illumination normalization.`,
    note: 'If no card is detected, processing continues cleanly using entered field area with an explicit calibration warning.',
  },
  {
    step: '02',
    title: 'Residue Pixel Segmentation',
    body: `ResNet-50 U-Net (TorchScript, 256×256 input) or HSV straw thresholding classifies residue vs soil pixels.
Soil Cover Ratio (SCR) = residue pixels / total image pixels.`,
    note: 'Pixel cover fraction does not equal true ground area biomass without geometric scale calibration.',
  },
  {
    step: '03',
    title: 'Spectral Super-Resolution (400–1000 nm)',
    body: `LayerNorm SpectralGenerator (GAN) reconstructs 31 discrete reflectance bands in 20 nm steps from mean residue RGB.
Water absorption proxy is interpolated at 970 nm via natural CubicSpline across [940, 960, 980, 1000] nm; lignin absorption uses 680 nm.`,
    note: 'Benchmarked on Agro-HSR 512x512x31 foliage cubes (RMSE 0.0206); field-straw spectroscopy calibration still improves cross-domain transfer.',
  },
  {
    step: '04',
    title: 'Pyrolysis Stoichiometry, Lab XGBoost & Uncertainty',
    body: `V_biomass = A_field × SCR × h_stubble  [m³]
M_dry     = V_biomass × ρ_crop × (1 − MC)  [kg]
Y_biochar = M_dry × (0.42 × LCR + 0.18 × (1 − MC)) × temp_factor × kiln_factor  [kg]
N/P Offset% = 100 × (Dose × f_nutrient(crop) × η_avail / Regional_Demand), capped at 60% N / 50% P.

1,000 Monte Carlo draws (±5–12% calibrated cut method or ±20% default height, ±10% MC, ±10% LCR) yield P10/P50/P90 bounds.
Process yield prediction uses XGBoost + native TreeSHAP trained on 1,542 Zenodo laboratory runs (DOI: 10.5281/zenodo.13645157).`,
    note: 'Carbon sequestration and nutrient offset values are screening calculations, not certified credits or laboratory prescriptions.',
  },
  {
    step: '05',
    title: 'Crop Rotation Advisory & C:N Guardrail',
    body: `When LCR > 1.4, Python code deterministically flags high C:N nitrogen-immobilization risk and mandates a legume rotation option before LLM phrasing runs.`,
    note: 'Decision-support summary only; confirm crop and fertilizer plans with an agronomist.',
  },
];

export const MethodPage: React.FC = () => (
  <div className="page-content">
    <Container>
      <Stack gap={6}>
        <PageHeader
          eyebrow="How It Works"
          title="Pipeline & Mathematical Method"
          description="Five computational stages turn a field photograph and user parameters into transparent biomass, spectral proxy, and biochar estimates."
        />

        {STAGES.map(({ step, title, body, note }) => (
          <Card key={step} className="stack stack--4">
            <div className="cluster">
              <span
                className="font-mono"
                style={{ fontSize: 'var(--text-xl)', fontWeight: 700, color: 'var(--accent)' }}
              >
                {step}
              </span>
              <h2>{title}</h2>
            </div>
            <pre
              style={{
                fontFamily: 'var(--font-sans)',
                fontSize: 'var(--text-sm)',
                whiteSpace: 'pre-wrap',
                lineHeight: 1.7,
                color: 'var(--text-primary)',
              }}
            >
              {body}
            </pre>
            <Alert variant="simulated" role="note">
              {note}
            </Alert>
          </Card>
        ))}
      </Stack>
    </Container>
  </div>
);
