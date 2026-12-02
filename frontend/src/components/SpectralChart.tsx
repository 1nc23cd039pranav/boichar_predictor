/**
 * SpectralChart.tsx - Theme-aware Recharts 31-band (400-1000 nm) spectral reflectance chart.
 */
import React from 'react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  ReferenceArea,
  ReferenceDot,
  Legend,
} from 'recharts';
import type { SpectralBand } from '../types/analysis';
import { useTheme } from '../context/useTheme';
import { Card } from './ui/Card';
import { Badge } from './ui/Badge';
import { Alert } from './ui/Alert';

export interface SpectralChartProps {
  bands: SpectralBand[];
  moisture_content: number;
  lcr: number;
}

export const SpectralChart: React.FC<SpectralChartProps> = ({ bands, moisture_content, lcr }) => {
  const { theme } = useTheme();
  const isDark = theme === 'dark';

  const r960 = bands.find((b) => b.wavelength_nm === 960)?.reflectance ?? 0;
  const r980 = bands.find((b) => b.wavelength_nm === 980)?.reflectance ?? 0;
  const r970 = Number(((r960 + r980) / 2).toFixed(4));

  const lineColor = isDark ? '#52a66d' : '#2f6240';
  const gridColor = isDark ? '#26322b' : '#e7e1d7';
  const textColor = isDark ? '#eef2ee' : '#19201b';

  const maxY = Math.max(0.5, ...bands.map((b) => b.reflectance)) * 1.15;

  return (
    <Card className="stack stack--4">
      <div className="split-row">
        <div>
          <h3>Estimated Spectral Profile (400–1000 nm)</h3>
          <p className="text-xs text-muted">
            970 nm water dip ({r970.toFixed(3)}) is interpolated from 960 nm and 980 nm bands. Simulated estimate from RGB — not a spectrometer reading.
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

      <Alert variant="info" role="note">
        Spectral note: Domain shift applies when Agro-HSR sweet-potato checkpoints or crop-adaptive RGB calibration are active.
      </Alert>

      <div style={{ width: '100%', height: 290 }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={bands} margin={{ top: 20, right: 20, left: 4, bottom: 20 }}>
            <CartesianGrid stroke={gridColor} strokeDasharray="3 3" />
            <XAxis
              dataKey="wavelength_nm"
              type="number"
              domain={[390, 1010]}
              tick={{ fill: textColor, fontSize: 12 }}
              label={{ value: 'Wavelength (nm)', position: 'insideBottom', offset: -10, fill: textColor, fontSize: 12 }}
            />
            <YAxis
              domain={[0, Number(maxY.toFixed(2))]}
              tick={{ fill: textColor, fontSize: 12 }}
              label={{ value: 'Reflectance', angle: -90, position: 'insideLeft', fill: textColor, fontSize: 12 }}
            />
            <Tooltip
              formatter={(value) => [Number(value ?? 0).toFixed(3), 'Reflectance']}
              labelFormatter={(nm) => `${String(nm)} nm`}
              contentStyle={{
                backgroundColor: isDark ? '#141c17' : '#ffffff',
                borderColor: gridColor,
                color: textColor,
              }}
            />
            <Legend verticalAlign="top" height={32} />
            <ReferenceArea x1={960} x2={980} fill="rgba(59,130,246,0.14)" />
            <ReferenceLine
              x={680}
              stroke="#d64545"
              strokeDasharray="4 4"
              label={{ value: '680 nm lignin', position: 'top', fill: '#d64545', fontSize: 11 }}
            />
            <ReferenceDot
              x={970}
              y={r970}
              r={5}
              fill="#3b82f6"
              stroke="#ffffff"
              strokeWidth={1.5}
              label={{ value: '970 nm interp.', position: 'top', fill: '#3b82f6', fontSize: 11 }}
            />
            <Line
              type="monotone"
              dataKey="reflectance"
              name="Estimated reflectance (400–1000 nm)"
              stroke={lineColor}
              strokeWidth={2.5}
              dot={{ r: 3, fill: lineColor }}
              activeDot={{ r: 5 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
};
