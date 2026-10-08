/**
 * MethodPage.tsx - Pipeline and formula documentation page.
 */
import React from 'react';

export const MethodPage: React.FC = () => (
  <div className="section">
    <div className="container stack stack--12">
      <div className="section-header">
        <div className="section-header__eyebrow">How it works</div>
        <h1 className="section-header__title">Pipeline and Method</h1>
        <p className="section-header__body">
          A five-stage pipeline processes each field photograph from raw pixels to an agronomic advisory.
        </p>
      </div>

      {[
        {
          step: '01',
          title: 'Camera calibration',
          body: `A standard ID-1 card (8.56 × 5.398 cm) is detected using Canny edge detection and contour approximation.
The software selects the quadrilateral with the correct aspect ratio, then estimates a RANSAC homography to produce a top-down
rectified view. The pixel-per-cm scale factor is derived from the warped card width.
Illumination is normalised with a gray-world algorithm before detection.`,
          note: 'Failure path: if the card is not found, the pipeline continues without scale calibration and reports "card not detected".',
        },
        {
          step: '02',
          title: 'Residue segmentation',
          body: `A U-Net with a ResNet-50 encoder (ImageNet pre-trained) classifies each pixel as residue or background.
Loss: L_seg = 0.5 × BCE + 0.5 × Dice.
Trained on augmented field images (flip, rotate, colour jitter, blur).
In demo mode (no trained weights), a colour-and-texture heuristic (yellowish-tan HSV range) is used instead.
Soil Cover Ratio (SCR) = residue pixels / total pixels.`,
          note: 'Known gap: no real residue ground-truth labels exist. CropAndWeed contains crop/weed, not stubble annotations.',
        },
        {
          step: '03',
          title: 'Spectral reconstruction',
          body: `A Pix2Pix-style cGAN reconstructs a 31-band reflectance cube (400–1000 nm in 20 nm steps) from the RGB input.
Moisture content (MC) is estimated from the 960–980 nm water-absorption region.
970 nm is not a band centre; it is estimated by linear interpolation between 960 nm and 980 nm.
Lignin-to-Cellulose Ratio (LCR) is estimated from the 680 nm band.
680 nm is a band centre and is used directly.`,
          note: 'Domain shift: model trained on Agro-HSR (sweet potato). Outputs for crop residue are domain-shifted estimates. Labelled Simulated throughout.',
        },
        {
          step: '04',
          title: 'Pyrolysis yield estimation',
          body: `
V_biomass = A_field × SCR × h_stubble          [m³]
M_dry     = V_biomass × ρ_crop × (1 − MC)     [kg]
Y_biochar = M_dry × (α × LCR + β × (1 − MC))  [kg]
          α = 0.42,  β = 0.18  (paper coefficients)

N-offset% = ω × ln(Y + 1) × 100,  capped at 60%
P-offset% = ψ × Y × 100,          capped at 50%
          ω = 0.25,  ψ = 0.08  (no stated derivation — configurable)

Uncertainty: Monte Carlo propagation with ±20% height, ±10% MC, ±10% LCR. Low/central/high = 10th/50th/90th percentiles.`,
          note: 'ω and ψ offsets are illustrative estimates. Caps and the ×100 factor are explicit configuration values.',
        },
        {
          step: '05',
          title: 'Agronomic advisory',
          body: `The LCR > 1.4 rule is enforced deterministically in Python code:
if LCR > 1.4 → high C:N flag → nitrogen-fixing legumes (chickpea/gram, soybean) required.
The Gemini 2.5 Flash model then explains and elaborates on the recommendation.
Gemini is given the rule as a constraint — it does not decide the rule.
Structured JSON response: recommended_crop, reasoning, fertilizer_plan, soil_impact, caveats.
If the Gemini call fails, a template advisory is returned and labelled "Generated without AI (fallback)".`,
          note: 'This module is decision support, not validated agronomy. Every response includes this caveat.',
        },
      ].map(({ step, title, body, note }) => (
        <div key={step} className="stack stack--4">
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 'var(--sp-4)' }}>
            <span style={{ fontFamily: 'var(--font-serif)', fontSize: 'var(--text-4xl)', color: 'var(--border)', lineHeight: 1 }}>
              {step}
            </span>
            <h2 style={{ fontSize: 'var(--text-2xl)' }}>{title}</h2>
          </div>
          <div className="card">
            <pre style={{
              fontFamily: 'var(--font-sans)',
              fontSize: 'var(--text-sm)',
              whiteSpace: 'pre-wrap',
              lineHeight: 1.7,
              color: 'var(--text-primary)',
            }}>
              {body.trim()}
            </pre>
            {note && (
              <div className="notice notice--simulated" style={{ marginTop: 'var(--sp-4)' }}>
                {note}
              </div>
            )}
          </div>
          <hr className="divider" />
        </div>
      ))}
    </div>
  </div>
);
