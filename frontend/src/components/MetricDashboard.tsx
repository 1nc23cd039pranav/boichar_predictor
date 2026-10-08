/**
 * MetricDashboard.tsx
 * 
 * Shows SCR, dry mass, biochar yield (with low/central/high range),
 * moisture, LCR, N-offset, and P-offset.
 * Every card explicitly labels values as "Estimated" or "Simulated".
 */
import React from 'react';
import type { PyrolysisResult, SegmentationResult, SpectralResult } from '../types/analysis';

interface Props {
  segmentation: SegmentationResult;
  spectral:     SpectralResult;
  pyrolysis:    PyrolysisResult;
}

interface MetricCardProps {
  label:    string;
  value:    string;
  unit?:    string;
  sub?:     string;
  flag?:    boolean;
  flagText?: string;
}

const MetricCard: React.FC<MetricCardProps> = ({ label, value, unit, sub, flag, flagText }) => (
  <div className="metric-card fade-in">
    <div className="metric-card__label">{label}</div>
    <div className="metric-card__value">
      {value}
      {unit && <span className="metric-card__unit">{unit}</span>}
    </div>
    {sub && <div className="metric-card__range">{sub}</div>}
    <span className="label label--info" style={{ marginTop: 'var(--sp-2)', display: 'inline-block' }}>
      Estimated
    </span>
    {flag && (
      <div className="label label--danger" style={{ marginTop: 'var(--sp-2)', display: 'inline-block' }}>
        {flagText}
      </div>
    )}
  </div>
);

export const MetricDashboard: React.FC<Props> = ({ segmentation, spectral, pyrolysis }) => {
  const { scr } = segmentation;
  const { moisture_content, lcr } = spectral;
  const { dry_mass_kg, biochar_yield, n_offset_pct, p_offset_pct, high_cn_flag, uncertainty_note } = pyrolysis;
  const yr = biochar_yield;

  return (
    <div className="stack stack--6">
      <div>
        <h3 style={{ marginBottom: 'var(--sp-2)' }}>Field Metrics</h3>
        <div className="notice notice--info" style={{ marginBottom: 'var(--sp-4)' }}>
          All values are estimates derived from image analysis and predictive models.
          Validate with laboratory measurements before making agronomic decisions.
        </div>
      </div>

      <div className="metrics-grid">
        <MetricCard
          label="Soil Cover Ratio (SCR)"
          value={(scr * 100).toFixed(1)}
          unit="%"
          sub="Residue pixels / total pixels"
        />
        <MetricCard
          label="Moisture Content"
          value={(moisture_content * 100).toFixed(1)}
          unit="%"
          sub="From 960–980 nm water region"
        />
        <MetricCard
          label="Lignin:Cellulose Ratio"
          value={lcr.toFixed(2)}
          sub="From 680 nm lignin band"
          flag={high_cn_flag}
          flagText={high_cn_flag ? 'High C:N — see advisory' : ''}
        />
        <MetricCard
          label="Dry Biomass"
          value={dry_mass_kg.toFixed(2)}
          unit="kg"
          sub={`Area × SCR × height × ρ × (1–MC)`}
        />
        <MetricCard
          label="Biochar Yield"
          value={yr.central.toFixed(2)}
          unit="kg"
          sub={`Low: ${yr.low.toFixed(2)} · High: ${yr.high.toFixed(2)}`}
        />
        <MetricCard
          label="N-Fertiliser Offset"
          value={n_offset_pct.toFixed(1)}
          unit="%"
          sub="Illustrative — not an agronomic prescription"
        />
        <MetricCard
          label="P-Fertiliser Offset"
          value={p_offset_pct.toFixed(1)}
          unit="%"
          sub="Illustrative — not an agronomic prescription"
        />
      </div>

      <p style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)' }}>
        {uncertainty_note}
      </p>
    </div>
  );
};
