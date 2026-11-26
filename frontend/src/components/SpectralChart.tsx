/**
 * SpectralChart.tsx - Theme-aware lazy-loaded Plotly spectral curve chart.
 */
import React, { lazy, Suspense } from 'react';
import type { Data, Layout, Shape, Annotation } from 'plotly.js';
import type { SpectralBand } from '../types/analysis';
import { useTheme } from '../context/useTheme';
import { Card } from './ui/Card';
import { Badge } from './ui/Badge';
import { Alert } from './ui/Alert';
import { Skeleton } from './ui/Skeleton';

const Plot = lazy(() => import('react-plotly.js'));

export interface SpectralChartProps {
  bands: SpectralBand[];
  moisture_content: number;
  lcr: number;
}

export const SpectralChart: React.FC<SpectralChartProps> = ({ bands, moisture_content, lcr }) => {
  const { theme } = useTheme();
  const isDark = theme === 'dark';

  const wavelengths = bands.map((b) => b.wavelength_nm);
  const reflectances = bands.map((b) => b.reflectance);

  const r960 = bands.find((b) => b.wavelength_nm === 960)?.reflectance ?? 0;
  const r980 = bands.find((b) => b.wavelength_nm === 980)?.reflectance ?? 0;
  const r970 = (r960 + r980) / 2;

  const lineColor = isDark ? '#52a66d' : '#2f6240';
  const gridColor = isDark ? '#26322b' : '#e7e1d7';
  const textColor = isDark ? '#eef2ee' : '#19201b';

  const traces: Data[] = [
    {
      x: wavelengths,
      y: reflectances,
      type: 'scatter',
      mode: 'lines+markers',
      name: 'Estimated reflectance',
      line: { color: lineColor, width: 2.5 },
      marker: { color: lineColor, size: 5 },
      hovertemplate: '%{x} nm: %{y:.3f}<extra></extra>',
    },
    {
      x: [970],
      y: [r970],
      type: 'scatter',
      mode: 'markers',
      name: '970 nm (interpolated)',
      marker: { color: '#3b82f6', size: 9, symbol: 'diamond' },
      hovertemplate: '970 nm (interp.): %{y:.3f}<extra></extra>',
    },
  ];

  const shapes: Partial<Shape>[] = [
    {
      type: 'line',
      x0: 680,
      x1: 680,
      y0: 0,
      y1: 1,
      yref: 'paper',
      line: { color: '#d64545', width: 1.5, dash: 'dash' },
    },
    {
      type: 'rect',
      x0: 960,
      x1: 980,
      y0: 0,
      y1: 1,
      yref: 'paper',
      fillcolor: 'rgba(59,130,246,0.12)',
      line: { width: 0 },
    },
  ];

  const annotations: Partial<Annotation>[] = [
    {
      x: 680,
      y: 1.05,
      yref: 'paper',
      text: '680 nm (lignin)',
      showarrow: false,
      font: { size: 10, color: '#d64545' },
      xanchor: 'center',
    },
    {
      x: 970,
      y: 1.05,
      yref: 'paper',
      text: '960–980 nm (water)',
      showarrow: false,
      font: { size: 10, color: '#3b82f6' },
      xanchor: 'center',
    },
  ];

  const layout: Partial<Layout> = {
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',
    font: { family: 'DM Sans, system-ui, sans-serif', size: 12, color: textColor },
    margin: { l: 50, r: 20, t: 48, b: 56 },
    xaxis: {
      title: { text: 'Wavelength (nm)' },
      gridcolor: gridColor,
      range: [390, 1010],
      tickmode: 'linear',
      dtick: 100,
    },
    yaxis: {
      title: { text: 'Reflectance' },
      gridcolor: gridColor,
      range: [0, Math.max(0.5, ...reflectances) * 1.15],
    },
    shapes,
    annotations,
    legend: {
      orientation: 'h',
      x: 0,
      y: -0.22,
      font: { size: 11 },
    },
    showlegend: true,
    hovermode: 'x unified',
  };

  return (
    <Card className="stack stack--4">
      <div className="split-row">
        <div>
          <h3>Estimated Spectral Profile (400–1000 nm)</h3>
          <p className="text-xs text-muted">
            970 nm water dip is interpolated from 960 nm and 980 nm bands. Simulated estimate from RGB — not a spectrometer reading.
          </p>
        </div>

        <div className="cluster">
          <div className="metric-card" style={{ padding: 'var(--sp-3) var(--sp-4)' }}>
            <div className="metric-card__label">MC (moisture)</div>
            <div className="cluster" style={{ gap: 8 }}>
              <strong style={{ fontSize: 'var(--text-xl)' }}>{(moisture_content * 100).toFixed(1)}%</strong>
              <Badge variant="simulated">Est.</Badge>
            </div>
          </div>
          <div className="metric-card" style={{ padding: 'var(--sp-3) var(--sp-4)' }}>
            <div className="metric-card__label">LCR</div>
            <div className="cluster" style={{ gap: 8 }}>
              <strong style={{ fontSize: 'var(--text-xl)' }}>{lcr.toFixed(2)}</strong>
              <Badge variant="simulated">Est.</Badge>
            </div>
          </div>
        </div>
      </div>

      <Alert variant="simulated" role="note">
        Domain shift applies when Agro-HSR sweet-potato checkpoints or crop-adaptive RGB heuristics are active.
      </Alert>

      <Suspense fallback={<Skeleton height={280} label="Loading spectral chart" />}>
        <Plot
          data={traces}
          layout={layout}
          config={{ responsive: true, displayModeBar: false }}
          style={{ width: '100%', height: 290 }}
        />
      </Suspense>
    </Card>
  );
};
