/**
 * MetricDashboard.tsx
 * 
 * Interactive metric dashboard with:
 * - Visual Circular SVG Gauges & Progress Bars (SCR, Moisture, LCR with C:N flag)
 * - Monte Carlo Confidence Interval Visualizer (P10 Low <-> P50 Central <-> P90 High)
 * - Interactive Real-Time "What-If" Scenario Simulator:
 *   Users can adjust Area, Stubble Height, SCR, and Moisture via sliders and see
 *   biomass, biochar yield, CO2 sequestration, and fertilizer offsets update instantly!
 */
import React, { useState } from 'react';
import type { PyrolysisResult, SegmentationResult, SpectralResult } from '../types/analysis';

interface Props {
  segmentation: SegmentationResult;
  spectral:     SpectralResult;
  pyrolysis:    PyrolysisResult;
  imageQuality?: {
    score: number;
    warnings: string[];
  };
}

export const MetricDashboard: React.FC<Props> = ({ segmentation, spectral, pyrolysis, imageQuality }) => {
  const { scr } = segmentation;
  const { moisture_content, lcr } = spectral;
  const { dry_mass_kg, biochar_yield, n_offset_pct, p_offset_pct, high_cn_flag, uncertainty_note } = pyrolysis;
  const yr = biochar_yield;

  // Simulator state initialized to measured results
  const [showSimulator, setShowSimulator] = useState(false);
  const [simArea, setSimArea] = useState<number>(100); // m²
  const [simHeight, setSimHeight] = useState<number>(8); // cm
  const [simScr, setSimScr] = useState<number>(Math.round(scr * 100)); // %
  const [simMc, setSimMc] = useState<number>(Math.round(moisture_content * 100)); // %
  const [simLcr, setSimLcr] = useState<number>(parseFloat(lcr.toFixed(2)));

  // Real-time stoichiometric simulation formulas
  const simBulkDensity = 65.0; // kg/m³
  const simVolume = simArea * (simScr / 100.0) * (simHeight / 100.0);
  const simDryMass = simVolume * simBulkDensity * (1.0 - simMc / 100.0);
  const simBiocharYield = simDryMass * (0.42 * simLcr + 0.18 * (1.0 - simMc / 100.0));
  // 1 kg biochar ~ 2.7 kg CO2 equivalent sequestered
  const simCo2e = simBiocharYield * 2.7;
  const simNOffset = Math.min(35.0, 0.04 * Math.log(simBiocharYield + 1) * 100);
  const simPOffset = Math.min(25.0, 0.02 * simBiocharYield * 100);
  const simHighCn = simLcr > 1.4;

  // Circular gauge SVG calculation
  const radius = 32;
  const circumference = 2 * Math.PI * radius;
  const scrOffset = circumference - (scr * circumference);

  return (
    <div className="stack stack--6">
      {/* Header */}
      <div className="cluster" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <h3 style={{ marginBottom: 'var(--sp-1)', fontSize: 'var(--text-xl)' }}>
            Biochemical & Pyrolysis Metrics
          </h3>
          <p style={{ fontSize: 'var(--text-sm)', color: 'var(--text-secondary)' }}>
            Multi-stage stoichiometric models based on smartphone spectral reconstruction and 1,000 Monte Carlo iterations.
          </p>
        </div>

        {/* Toggle Simulator Button */}
        <button
          type="button"
          className={`btn ${showSimulator ? 'btn--primary' : 'btn--outline'}`}
          onClick={() => setShowSimulator(v => !v)}
        >
          {showSimulator ? '✕ Close Field Simulator' : '🎛️ Interactive Field Simulator'}
        </button>
      </div>

      {/* Main Metric Cards Grid */}
      <div className="metrics-grid">
        {imageQuality && (
          <div className={`metric-card fade-in ${imageQuality.warnings.length ? 'metric-card--alert' : ''}`}>
            <div className="metric-card__header">
              <span className="metric-card__label">Photo Quality</span>
              <span className={`label ${imageQuality.warnings.length ? 'label--demo' : 'label--success'}`}>
                {imageQuality.warnings.length ? 'Retake advised' : 'Good'}
              </span>
            </div>
            <div className="metric-card__value">{Math.round(imageQuality.score * 100)}<span className="metric-card__unit">%</span></div>
            <div className="metric-card__range">
              {imageQuality.warnings[0] ?? 'Lighting, sharpness, and contrast are acceptable.'}
            </div>
          </div>
        )}
        {/* 1. SCR Card with Circular Gauge */}
        <div className="metric-card metric-card--gauge fade-in">
          <div className="metric-card__header">
            <span className="metric-card__label">Soil Cover Ratio (SCR)</span>
            <span className="label label--info">Estimated</span>
          </div>
          <div className="metric-card__body-gauge">
            <svg className="gauge-svg" width="76" height="76" viewBox="0 0 80 80">
              <circle
                className="gauge-bg"
                cx="40" cy="40" r={radius}
                strokeWidth="7"
              />
              <circle
                className="gauge-fill"
                cx="40" cy="40" r={radius}
                strokeWidth="7"
                strokeDasharray={circumference}
                strokeDashoffset={scrOffset}
                strokeLinecap="round"
              />
            </svg>
            <div>
              <div className="metric-card__value">
                {(scr * 100).toFixed(1)}<span className="metric-card__unit">%</span>
              </div>
              <div className="metric-card__range">Residue cover area</div>
            </div>
          </div>
          <div className="metric-progress-bar">
            <div className="metric-progress-bar__fill" style={{ width: `${Math.min(100, scr * 100)}%` }} />
          </div>
        </div>

        {/* 2. Moisture Content */}
        <div className="metric-card fade-in">
          <div className="metric-card__header">
            <span className="metric-card__label">Moisture Content (MC)</span>
            <span className="label label--info">Estimated</span>
          </div>
          <div className="metric-card__value">
            {(moisture_content * 100).toFixed(1)}<span className="metric-card__unit">%</span>
          </div>
          <div className="metric-card__range">960–980 nm water absorption band</div>
          <div className="metric-indicator-bar">
            <div
              className="metric-indicator-bar__pin"
              style={{ left: `${Math.min(100, Math.max(0, moisture_content * 200))}%` }}
              title={`Measured: ${(moisture_content * 100).toFixed(1)}%`}
            />
            <div className="metric-indicator-bar__labels">
              <span>Dry (&lt;15%)</span>
              <span>Optimal (15-25%)</span>
              <span>Wet (&gt;30%)</span>
            </div>
          </div>
        </div>

        {/* 3. LCR with C:N Safety Flag */}
        <div className={`metric-card fade-in ${high_cn_flag ? 'metric-card--alert' : ''}`}>
          <div className="metric-card__header">
            <span className="metric-card__label">Lignin:Cellulose Ratio</span>
            {high_cn_flag ? (
              <span className="label label--danger">High C:N Ratio</span>
            ) : (
              <span className="label label--success">Balanced C:N</span>
            )}
          </div>
          <div className="metric-card__value">
            {lcr.toFixed(2)}
          </div>
          <div className="metric-card__range">From 680 nm lignin reflectance marker</div>
          <div className="lcr-scale-bar">
            <div className="lcr-scale-bar__marker" style={{ left: '46.6%' }} title="C:N Threshold = 1.4" />
            <div
              className="lcr-scale-bar__pin"
              style={{ left: `${Math.min(100, Math.max(0, (lcr / 3.0) * 100))}%` }}
            />
          </div>
          <div className="lcr-scale-legend">
            <span>Legume Rotation (LCR &gt; 1.4)</span>
          </div>
        </div>

        {/* 4. Dry Biomass */}
        <div className="metric-card fade-in">
          <div className="metric-card__header">
            <span className="metric-card__label">Estimated Dry Biomass</span>
            <span className="label label--info">Simulated</span>
          </div>
          <div className="metric-card__value">
            {dry_mass_kg.toFixed(2)}<span className="metric-card__unit">kg</span>
          </div>
          <div className="metric-card__range">
            Volume × Bulk Density × (1 − MC)
          </div>
        </div>

        {/* 5. Biochar Yield Range (Monte Carlo) */}
        <div className="metric-card metric-card--highlight fade-in">
          <div className="metric-card__header">
            <span className="metric-card__label">Biochar Yield (Retort Pyrolysis)</span>
            <span className="label label--success">P50 Central</span>
          </div>

          <div className="metric-card fade-in">
            <div className="metric-card__header">
              <span className="metric-card__label">Climate Screening</span>
              <span className="label label--simulated">Estimated</span>
            </div>
            <div className="metric-card__range">
              Stable carbon estimate: <b>{pyrolysis.carbon_sequestered_kg_co2e.toFixed(2)} kg CO₂e</b>
            </div>
            <div className="metric-card__range">
              Avoided burning estimate: <b>{pyrolysis.avoided_burning_kg_co2e.toFixed(2)} kg CO₂e</b>
            </div>
            <div className="metric-card__range">{pyrolysis.impact_note}</div>
          </div>
          <div className="metric-card__value">
            {yr.central.toFixed(2)}<span className="metric-card__unit">kg</span>
          </div>
          {/* Confidence interval visualizer */}
          <div className="yield-range-bar">
            <div className="yield-range-bar__low">P10: <b>{yr.low.toFixed(2)} kg</b></div>
            <div className="yield-range-bar__track">
              <div className="yield-range-bar__fill" />
              <div className="yield-range-bar__dot" />
            </div>
            <div className="yield-range-bar__high">P90: <b>{yr.high.toFixed(2)} kg</b></div>
          </div>
          <div className="metric-card__range">1,000-iteration Monte Carlo uncertainty (±20% height, ±10% MC/LCR)</div>
        </div>

        {/* 6. Fertilizer Offsets */}
        <div className="metric-card fade-in">
          <div className="metric-card__header">
            <span className="metric-card__label">Chemical Fertilizer Offsets</span>
            <span className="label label--info">Illustrative</span>
          </div>
          <div className="cluster" style={{ gap: 'var(--sp-4)', marginTop: 'var(--sp-2)' }}>
            <div>
              <div style={{ fontSize: 'var(--text-2xl)', fontWeight: 600, color: 'var(--accent)' }}>
                {n_offset_pct.toFixed(1)}%
              </div>
              <div style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)' }}>Nitrogen (N)</div>
            </div>
            <div style={{ borderLeft: '1px solid var(--border-light)', paddingLeft: 'var(--sp-4)' }}>
              <div style={{ fontSize: 'var(--text-2xl)', fontWeight: 600, color: 'var(--warm-brown)' }}>
                {p_offset_pct.toFixed(1)}%
              </div>
              <div style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)' }}>Phosphorus (P)</div>
            </div>
          </div>
          <div className="metric-card__range" style={{ marginTop: 'var(--sp-2)' }}>
            Estimated soil nutrient retention & cation exchange capacity benefits
          </div>
        </div>
      </div>

      {/* Interactive What-If Field Scenario Simulator */}
      {showSimulator && (
        <div className="simulator-panel card fade-in">
          <div className="simulator-panel__header">
            <div>
              <span className="label label--success" style={{ marginBottom: 4 }}>Interactive Playground</span>
              <h4 style={{ fontSize: 'var(--text-xl)' }}>Field Scale & Biochar Scenario Simulator</h4>
              <p style={{ fontSize: 'var(--text-sm)', color: 'var(--text-secondary)' }}>
                Adjust field parameters below to dynamically simulate biochar production, carbon removal, and fertilizer savings at different farm scales in real time:
              </p>
            </div>
          </div>

          <div className="simulator-grid">
            {/* Controls */}
            <div className="simulator-controls stack stack--4">
              {/* Area Slider */}
              <div className="sim-slider-row">
                <div className="cluster" style={{ justifyContent: 'space-between' }}>
                  <label htmlFor="sim-area" className="sim-label">Plot Area: <b>{simArea} m²</b> ({(simArea / 10000).toFixed(2)} ha)</label>
                </div>
                <input
                  id="sim-area"
                  type="range"
                  className="slider"
                  min="10"
                  max="5000"
                  step="10"
                  value={simArea}
                  onChange={e => setSimArea(parseFloat(e.target.value))}
                />
              </div>

              {/* Stubble Height Slider */}
              <div className="sim-slider-row">
                <div className="cluster" style={{ justifyContent: 'space-between' }}>
                  <label htmlFor="sim-height" className="sim-label">Stubble Height: <b>{simHeight} cm</b></label>
                </div>
                <input
                  id="sim-height"
                  type="range"
                  className="slider"
                  min="4"
                  max="25"
                  step="0.5"
                  value={simHeight}
                  onChange={e => setSimHeight(parseFloat(e.target.value))}
                />
              </div>

              {/* SCR Slider */}
              <div className="sim-slider-row">
                <div className="cluster" style={{ justifyContent: 'space-between' }}>
                  <label htmlFor="sim-scr" className="sim-label">Surface Cover Ratio (SCR): <b>{simScr}%</b></label>
                </div>
                <input
                  id="sim-scr"
                  type="range"
                  className="slider"
                  min="5"
                  max="100"
                  step="1"
                  value={simScr}
                  onChange={e => setSimScr(parseFloat(e.target.value))}
                />
              </div>

              {/* Moisture Slider */}
              <div className="sim-slider-row">
                <div className="cluster" style={{ justifyContent: 'space-between' }}>
                  <label htmlFor="sim-mc" className="sim-label">Moisture Content: <b>{simMc}%</b></label>
                </div>
                <input
                  id="sim-mc"
                  type="range"
                  className="slider"
                  min="5"
                  max="45"
                  step="1"
                  value={simMc}
                  onChange={e => setSimMc(parseFloat(e.target.value))}
                />
              </div>

              {/* LCR Slider */}
              <div className="sim-slider-row">
                <div className="cluster" style={{ justifyContent: 'space-between' }}>
                  <label htmlFor="sim-lcr" className="sim-label">Lignin:Cellulose Ratio: <b>{simLcr.toFixed(2)}</b></label>
                </div>
                <input
                  id="sim-lcr"
                  type="range"
                  className="slider"
                  min="0.5"
                  max="2.8"
                  step="0.05"
                  value={simLcr}
                  onChange={e => setSimLcr(parseFloat(e.target.value))}
                />
              </div>
            </div>

            {/* Live Computed Results Showcase */}
            <div className="simulator-results">
              <div className="sim-result-card">
                <div className="sim-result-label">Simulated Dry Biomass</div>
                <div className="sim-result-value">{simDryMass.toFixed(1)} <span>kg</span></div>
              </div>

              <div className="sim-result-card sim-result-card--primary">
                <div className="sim-result-label">Forecasted Biochar Yield</div>
                <div className="sim-result-value">{simBiocharYield.toFixed(1)} <span>kg</span></div>
                <div className="sim-result-sub">Retort Pyrolysis ({((simBiocharYield / Math.max(1, simDryMass)) * 100).toFixed(1)}% conversion)</div>
              </div>

              <div className="sim-result-card">
                <div className="sim-result-label">CO₂e Climate Removal</div>
                <div className="sim-result-value" style={{ color: 'var(--success)' }}>
                  {simCo2e.toFixed(1)} <span>kg CO₂e</span>
                </div>
                <div className="sim-result-sub">Permanent recalcitrant soil carbon</div>
              </div>

              <div className="sim-result-card">
                <div className="sim-result-label">Fertilizer Offset Potential</div>
                <div className="sim-result-value" style={{ color: 'var(--accent)' }}>
                  N: {simNOffset.toFixed(1)}% · P: {simPOffset.toFixed(1)}%
                </div>
                <div className="sim-result-sub">
                  {simHighCn ? '⚠️ High C:N: Legume rotation recommended' : '✅ Balanced C:N: Standard rotation safe'}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Uncertainty disclosure */}
      <div className="notice notice--info" style={{ fontSize: 'var(--text-xs)' }}>
        <b>Monte Carlo Quantification:</b> {uncertainty_note}
      </div>
    </div>
  );
};
