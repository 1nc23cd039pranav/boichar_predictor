/**
 * SpectralChart.tsx
 * 
 * Plotly line chart for the 31-band spectral profile (400–1000 nm).
 * Markers at 680 nm (lignin) and 960–980 nm (water absorption region).
 * Prominent domain-shift disclosure label.
 */
import React, { lazy, Suspense } from 'react';
import type { Data, Layout, Shape, Annotation } from 'plotly.js';
import type { SpectralBand } from '../types/analysis';

// Lazy-load Plotly to keep initial bundle small
const Plot = lazy(() => import('react-plotly.js'));

interface Props {
  bands: SpectralBand[];
  moisture_content: number;
  lcr: number;
}

export const SpectralChart: React.FC<Props> = ({ bands, moisture_content, lcr }) => {
  const wavelengths = bands.map(b => b.wavelength_nm);
  const reflectances = bands.map(b => b.reflectance);

  // Interpolated 970 nm value
  const r960 = bands.find(b => b.wavelength_nm === 960)?.reflectance ?? 0;
  const r980 = bands.find(b => b.wavelength_nm === 980)?.reflectance ?? 0;
  const r970 = (r960 + r980) / 2;

  const traces: Data[] = [
    {
      x: wavelengths,
      y: reflectances,
      type: 'scatter',
      mode: 'lines+markers',
      name: 'Estimated reflectance',
      line:   { color: '#3a6b47', width: 2 },
      marker: { color: '#3a6b47', size: 4 },
      hovertemplate: '%{x} nm: %{y:.3f}<extra></extra>',
    },
    {
      // 970 nm interpolated point
      x: [970],
      y: [r970],
      type: 'scatter',
      mode: 'markers',
      name: '970 nm (interpolated)',
      marker: { color: '#2980b9', size: 9, symbol: 'diamond' },
      hovertemplate: '970 nm (interp.): %{y:.3f}<extra></extra>',
    },
  ];

  const shapes: Partial<Shape>[] = [
    // 680 nm vertical line
    {
      type: 'line',
      x0: 680, x1: 680,
      y0: 0, y1: 1,
      yref: 'paper',
      line: { color: '#c0392b', width: 1.5, dash: 'dash' },
    },
    // 960–980 nm shaded water region
    {
      type: 'rect',
      x0: 960, x1: 980,
      y0: 0, y1: 1,
      yref: 'paper',
      fillcolor: 'rgba(41,128,185,0.10)',
      line: { width: 0 },
    },
  ];

  const annotations: Partial<Annotation>[] = [
    {
      x: 680, y: 1.04, yref: 'paper',
      text: '680 nm (lignin)',
      showarrow: false,
      font: { size: 10, color: '#c0392b' },
      xanchor: 'center',
    },
    {
      x: 970, y: 1.04, yref: 'paper',
      text: '960–980 nm (water)',
      showarrow: false,
      font: { size: 10, color: '#2980b9' },
      xanchor: 'center',
    },
  ];

  const layout: Partial<Layout> = {
    paper_bgcolor: 'transparent',
    plot_bgcolor:  'transparent',
    font:          { family: 'DM Sans, system-ui, sans-serif', size: 12, color: '#1c1c1c' },
    margin:        { l: 50, r: 20, t: 48, b: 50 },
    xaxis: {
      title: { text: 'Wavelength (nm)' },
      gridcolor: '#e8e3da',
      range: [390, 1010],
      tickmode: 'linear',
      dtick: 100,
    },
    yaxis: {
      title: { text: 'Reflectance' },
      gridcolor: '#e8e3da',
      range: [0, Math.max(0.5, ...reflectances) * 1.15],
    },
    shapes,
    annotations,
    legend: {
      orientation: 'h',
      x: 0, y: -0.18,
      font: { size: 11 },
    },
    showlegend: true,
    hovermode: 'x unified',
  };

  return (
    <div className="card stack stack--4" style={{ padding: 'var(--sp-5)' }}>
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', flexWrap: 'wrap', gap: 'var(--sp-3)' }}>
        <div>
          <h3 style={{ fontSize: 'var(--text-lg)', marginBottom: 'var(--sp-1)' }}>
            Estimated Spectral Profile
          </h3>
          <div className="notice notice--info" style={{ padding: 'var(--sp-2) var(--sp-3)', marginTop: 'var(--sp-2)' }}>
            <span>
              Spectral profile reconstructed from residue pixel colours.
              970 nm is estimated by linear interpolation of the 960 nm and 980 nm bands.
              Values are model estimates; accuracy improves with real hyperspectral ground-truth.
            </span>
          </div>
        </div>
        <div className="cluster" style={{ gap: 'var(--sp-3)', flexWrap: 'wrap' }}>
          <div className="metric-card" style={{ padding: 'var(--sp-3) var(--sp-4)' }}>
            <div className="metric-card__label">MC (moisture)</div>
            <div className="metric-card__value" style={{ fontSize: 'var(--text-xl)' }}>
              {(moisture_content * 100).toFixed(1)}%
              <span className="label label--info" style={{ marginLeft: 'var(--sp-2)', verticalAlign: 'middle', fontSize: '10px' }}>Est.</span>
            </div>
          </div>
          <div className="metric-card" style={{ padding: 'var(--sp-3) var(--sp-4)' }}>
            <div className="metric-card__label">LCR</div>
            <div className="metric-card__value" style={{ fontSize: 'var(--text-xl)' }}>
              {lcr.toFixed(2)}
              <span className="label label--info" style={{ marginLeft: 'var(--sp-2)', verticalAlign: 'middle', fontSize: '10px' }}>Est.</span>
            </div>
          </div>
        </div>
      </div>

      <Suspense fallback={
        <div className="skeleton" style={{ height: 280 }} aria-label="Loading spectral chart" />
      }>
        <Plot
          data={traces}
          layout={layout}
          config={{ responsive: true, displayModeBar: false }}
          style={{ width: '100%', height: 280 }}
        />
      </Suspense>
    </div>
  );
};
