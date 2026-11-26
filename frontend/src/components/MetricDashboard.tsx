/**
 * MetricDashboard.tsx - Clean aligned metric cards, SVG gauges & interactive simulator.
 */
import React, { useState } from 'react';
import type { PyrolysisResult, SegmentationResult, SpectralResult } from '../types/analysis';
import { Badge } from './ui/Badge';
import { Button } from './ui/Button';
import { Card } from './ui/Card';
import { Alert } from './ui/Alert';

export interface MetricDashboardProps {
  segmentation: SegmentationResult;
  spectral: SpectralResult;
  pyrolysis: PyrolysisResult;
  imageQuality?: {
    score: number;
    warnings: string[];
  };
}

export const MetricDashboard: React.FC<MetricDashboardProps> = ({
  segmentation,
  spectral,
  pyrolysis,
  imageQuality,
}) => {
  const { scr } = segmentation;
  const { moisture_content, lcr } = spectral;
  const { dry_mass_kg, biochar_yield, n_offset_pct, p_offset_pct, high_cn_flag, uncertainty_note } = pyrolysis;
  const yr = biochar_yield;

  const [showSimulator, setShowSimulator] = useState(false);
  const [simArea, setSimArea] = useState<number>(100);
  const [simHeight, setSimHeight] = useState<number>(8);
  const [simScr, setSimScr] = useState<number>(Math.round(scr * 100));
  const [simMc, setSimMc] = useState<number>(Math.round(moisture_content * 100));
  const [simLcr, setSimLcr] = useState<number>(parseFloat(lcr.toFixed(2)));

  // Mirror backend pyrolysis constants cleanly
  const simBulkDensity = 65.0;
  const simVolume = simArea * (simScr / 100.0) * (simHeight / 100.0);
  const simDryMass = simVolume * simBulkDensity * (1.0 - simMc / 100.0);
  const simBiocharYield = simDryMass * (0.42 * simLcr + 0.18 * (1.0 - simMc / 100.0));
  const simCo2e = simBiocharYield * 0.7 * 0.8 * (44.0 / 12.0);
  const simNOffset = Math.min(60.0, 0.25 * Math.log(simBiocharYield + 1) * 100);
  const simPOffset = Math.min(50.0, 0.08 * simBiocharYield * 100);
  const simHighCn = simLcr > 1.4;

  const radius = 32;
  const circumference = 2 * Math.PI * radius;
  const scrOffset = circumference - scr * circumference;

  return (
    <div className="stack stack--6">
      <div className="split-row">
        <div>
          <h3 style={{ marginBottom: 4 }}>Biochemical & Pyrolysis Metrics</h3>
          <p className="text-sm text-secondary">
            Estimated indicators from image cover, spectral synthesis, and 1,000-run Monte Carlo propagation.
          </p>
        </div>

        <Button
          type="button"
          variant={showSimulator ? 'primary' : 'outline'}
          onClick={() => setShowSimulator((v) => !v)}
        >
          {showSimulator ? 'Close Interactive Simulator' : 'Open Interactive Simulator'}
        </Button>
      </div>

      <div className="metrics-grid">
        {imageQuality && (
          <div className={`metric-card fade-in ${imageQuality.warnings.length ? 'metric-card--alert' : ''}`}>
            <div className="metric-card__header">
              <span className="metric-card__label">Photo Quality</span>
              <Badge variant={imageQuality.warnings.length ? 'warning' : 'success'}>
                {imageQuality.warnings.length ? 'Retake advised' : 'Good'}
              </Badge>
            </div>
            <div className="metric-card__value">
              {Math.round(imageQuality.score * 100)}
              <span className="metric-card__unit">%</span>
            </div>
            <div className="metric-card__range">
              {imageQuality.warnings[0] ?? 'Lighting, sharpness, and contrast are acceptable.'}
            </div>
          </div>
        )}

        {/* 1. SCR */}
        <div className="metric-card fade-in">
          <div className="metric-card__header">
            <span className="metric-card__label">Soil Cover Ratio</span>
            <Badge variant="info">Pixel Est.</Badge>
          </div>
          <div className="metric-card__body-gauge">
            <svg className="gauge-svg" width="76" height="76" viewBox="0 0 80 80" aria-hidden="true">
              <circle className="gauge-bg" cx="40" cy="40" r={radius} strokeWidth="7" />
              <circle
                className="gauge-fill"
                cx="40"
                cy="40"
                r={radius}
                strokeWidth="7"
                strokeDasharray={circumference}
                strokeDashoffset={scrOffset}
                strokeLinecap="round"
              />
            </svg>
            <div>
              <div className="metric-card__value">
                {(scr * 100).toFixed(1)}
                <span className="metric-card__unit">%</span>
              </div>
              <div className="metric-card__range">Image residue pixels</div>
            </div>
          </div>
          <div className="metric-progress-bar">
            <div className="metric-progress-bar__fill" style={{ width: `${Math.min(100, scr * 100)}%` }} />
          </div>
        </div>

        {/* 2. Moisture */}
        <div className="metric-card fade-in">
          <div className="metric-card__header">
            <span className="metric-card__label">Moisture (MC)</span>
            <Badge variant="simulated">Estimated</Badge>
          </div>
          <div className="metric-card__value">
            {(moisture_content * 100).toFixed(1)}
            <span className="metric-card__unit">%</span>
          </div>
          <div className="metric-card__range">960–980 nm water band proxy</div>
          <div className="metric-indicator-bar">
            <div
              className="metric-indicator-bar__pin"
              style={{ left: `${Math.min(100, Math.max(0, moisture_content * 200))}%` }}
            />
            <div className="metric-indicator-bar__labels">
              <span>Dry (&lt;15%)</span>
              <span>Mid (15–25%)</span>
              <span>Wet (&gt;30%)</span>
            </div>
          </div>
        </div>

        {/* 3. LCR */}
        <div className={`metric-card fade-in ${high_cn_flag ? 'metric-card--alert' : ''}`}>
          <div className="metric-card__header">
            <span className="metric-card__label">Lignin : Cellulose</span>
            <Badge variant={high_cn_flag ? 'danger' : 'success'}>
              {high_cn_flag ? 'High C:N' : 'Balanced C:N'}
            </Badge>
          </div>
          <div className="metric-card__value">{lcr.toFixed(2)}</div>
          <div className="metric-card__range">680 nm lignin marker proxy</div>
          <div className="lcr-scale-bar">
            <div className="lcr-scale-bar__marker" style={{ left: '46.6%' }} title="Threshold = 1.4" />
            <div
              className="lcr-scale-bar__pin"
              style={{ left: `${Math.min(100, Math.max(0, (lcr / 3.0) * 100))}%` }}
            />
          </div>
          <div className="lcr-scale-legend">Legume rotation flagged when LCR &gt; 1.4</div>
        </div>

        {/* 4. Dry Biomass */}
        <div className="metric-card fade-in">
          <div className="metric-card__header">
            <span className="metric-card__label">Estimated Dry Biomass</span>
            <Badge variant="simulated">Calculated</Badge>
          </div>
          <div className="metric-card__value">
            {dry_mass_kg.toFixed(2)}
            <span className="metric-card__unit">kg</span>
          </div>
          <div className="metric-card__range">Area × SCR × Height × Bulk Density × (1 − MC)</div>
        </div>

        {/* 5. Biochar Yield Range */}
        <div className="metric-card metric-card--highlight fade-in">
          <div className="metric-card__header">
            <span className="metric-card__label">Biochar Yield</span>
            <Badge variant="success">P50 Central</Badge>
          </div>
          <div className="metric-card__value">
            {yr.central.toFixed(2)}
            <span className="metric-card__unit">kg</span>
          </div>
          <div className="yield-range-bar">
            <div className="yield-range-bar__low">
              <span>Low (P10)</span>
              <strong>{yr.low.toFixed(2)} kg</strong>
            </div>
            <div className="yield-range-bar__track">
              <div className="yield-range-bar__fill" />
              <div className="yield-range-bar__dot" />
            </div>
            <div className="yield-range-bar__high">
              <span>High (P90)</span>
              <strong>{yr.high.toFixed(2)} kg</strong>
            </div>
          </div>
        </div>

        {/* 6. Climate Screening */}
        <div className="metric-card fade-in">
          <div className="metric-card__header">
            <span className="metric-card__label">Climate Screening</span>
            <Badge variant="simulated">Indicative</Badge>
          </div>
          <div className="metric-card__value">
            {pyrolysis.carbon_sequestered_kg_co2e.toFixed(2)}
            <span className="metric-card__unit">kg CO₂e</span>
          </div>
          <div className="metric-card__range">
            Avoided burning: <strong>{pyrolysis.avoided_burning_kg_co2e.toFixed(2)} kg CO₂e</strong>
          </div>
        </div>

        {/* 7. Fertilizer Offsets */}
        <div className="metric-card fade-in">
          <div className="metric-card__header">
            <span className="metric-card__label">Illustrative Offsets</span>
            <Badge variant="info">Unvalidated</Badge>
          </div>
          <div className="cluster" style={{ gap: 'var(--sp-5)', marginTop: 4 }}>
            <div>
              <div className="metric-card__value" style={{ fontSize: 'var(--text-2xl)', color: 'var(--accent)' }}>
                {n_offset_pct.toFixed(1)}%
              </div>
              <div className="text-xs text-muted">Nitrogen (N)</div>
            </div>
            <div style={{ borderLeft: '1px solid var(--border-light)', paddingLeft: 'var(--sp-4)' }}>
              <div className="metric-card__value" style={{ fontSize: 'var(--text-2xl)', color: 'var(--warm-brown)' }}>
                {p_offset_pct.toFixed(1)}%
              </div>
              <div className="text-xs text-muted">Phosphorus (P)</div>
            </div>
          </div>
          <div className="metric-card__range">Illustrative heuristic bounds; not a prescription.</div>
        </div>
      </div>

      {/* Interactive Scenario Playground */}
      {showSimulator && (
        <Card className="simulator-panel fade-in">
          <div className="simulator-panel__header">
            <Badge variant="success">Interactive Playground (Formula Simulation)</Badge>
            <h4 style={{ marginTop: 8 }}>Field Scale & Biochar What-If Simulator</h4>
            <p className="text-sm text-secondary">
              Explore how field scale, stubble height, cover, moisture, and LCR influence empirical yield outputs.
            </p>
          </div>

          <div className="simulator-grid">
            <div className="stack stack--4">
              <div className="sim-slider-row">
                <label htmlFor="sim-area" className="sim-label">
                  Plot Area: <strong>{simArea} m²</strong> ({(simArea / 10000).toFixed(2)} ha)
                </label>
                <input
                  id="sim-area"
                  type="range"
                  className="slider"
                  min="10"
                  max="5000"
                  step="10"
                  value={simArea}
                  onChange={(e) => setSimArea(parseFloat(e.target.value))}
                />
              </div>

              <div className="sim-slider-row">
                <label htmlFor="sim-height" className="sim-label">
                  Stubble Height: <strong>{simHeight} cm</strong>
                </label>
                <input
                  id="sim-height"
                  type="range"
                  className="slider"
                  min="4"
                  max="25"
                  step="0.5"
                  value={simHeight}
                  onChange={(e) => setSimHeight(parseFloat(e.target.value))}
                />
              </div>

              <div className="sim-slider-row">
                <label htmlFor="sim-scr" className="sim-label">
                  Soil Cover Ratio: <strong>{simScr}%</strong>
                </label>
                <input
                  id="sim-scr"
                  type="range"
                  className="slider"
                  min="5"
                  max="100"
                  step="1"
                  value={simScr}
                  onChange={(e) => setSimScr(parseFloat(e.target.value))}
                />
              </div>

              <div className="sim-slider-row">
                <label htmlFor="sim-mc" className="sim-label">
                  Moisture Content: <strong>{simMc}%</strong>
                </label>
                <input
                  id="sim-mc"
                  type="range"
                  className="slider"
                  min="5"
                  max="45"
                  step="1"
                  value={simMc}
                  onChange={(e) => setSimMc(parseFloat(e.target.value))}
                />
              </div>

              <div className="sim-slider-row">
                <label htmlFor="sim-lcr" className="sim-label">
                  Lignin : Cellulose Ratio: <strong>{simLcr.toFixed(2)}</strong>
                </label>
                <input
                  id="sim-lcr"
                  type="range"
                  className="slider"
                  min="0.5"
                  max="2.8"
                  step="0.05"
                  value={simLcr}
                  onChange={(e) => setSimLcr(parseFloat(e.target.value))}
                />
              </div>
            </div>

            <div className="simulator-results">
              <div className="sim-result-card">
                <div className="sim-result-label">Simulated Dry Biomass</div>
                <div className="sim-result-value">
                  {simDryMass.toFixed(1)} <span>kg</span>
                </div>
              </div>

              <div className="sim-result-card sim-result-card--primary">
                <div className="sim-result-label">Simulated Biochar</div>
                <div className="sim-result-value">
                  {simBiocharYield.toFixed(1)} <span>kg</span>
                </div>
                <div className="sim-result-sub">
                  {((simBiocharYield / Math.max(0.01, simDryMass)) * 100).toFixed(1)}% conversion
                </div>
              </div>

              <div className="sim-result-card">
                <div className="sim-result-label">Stable Carbon Proxy</div>
                <div className="sim-result-value">
                  {simCo2e.toFixed(1)} <span>kg CO₂e</span>
                </div>
              </div>

              <div className="sim-result-card">
                <div className="sim-result-label">Illustrative Offsets</div>
                <div className="sim-result-value" style={{ fontSize: 'var(--text-base)' }}>
                  N: {simNOffset.toFixed(1)}% · P: {simPOffset.toFixed(1)}%
                </div>
                <div className="sim-result-sub">
                  {simHighCn ? 'Legume rotation flagged (LCR > 1.4)' : 'Balanced C:N ratio'}
                </div>
              </div>
            </div>
          </div>
        </Card>
      )}

      <Alert variant="info" role="note">
        <strong>Monte Carlo Uncertainty:</strong> {uncertainty_note}
      </Alert>
    </div>
  );
};
