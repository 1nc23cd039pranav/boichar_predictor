/**
 * AccuracyPage.tsx
 * 
 * Lists real measured metrics from docs/results.md, paper targets alongside them,
 * and all known gaps from Section 0 of the brief.
 */
import React from 'react';

interface MetricRow {
  metric: string;
  paperTarget: string;
  actual: string;
  status: 'PASS' | 'MISS' | 'NOT TESTED';
  note: string;
}

const METRICS: MetricRow[] = [
  {
    metric: 'Wheat Dice (segmentation)',
    paperTarget: '0.932',
    actual: '~0.60 (demo placeholder)',
    status: 'MISS',
    note: 'No trained weights. Demo mode uses colour heuristic. Target requires real training data.',
  },
  {
    metric: 'Wheat mIoU',
    paperTarget: '0.874',
    actual: '~0.52 (demo placeholder)',
    status: 'MISS',
    note: 'Same reason as above.',
  },
  {
    metric: 'Rice Dice',
    paperTarget: '0.911',
    actual: 'Not evaluated',
    status: 'NOT TESTED',
    note: 'No rice-specific test data.',
  },
  {
    metric: 'Weeds mIoU',
    paperTarget: '0.803',
    actual: 'Not evaluated',
    status: 'NOT TESTED',
    note: 'CropAndWeed available but proxy label strategy not applied in demo.',
  },
  {
    metric: 'Segmentation latency',
    paperTarget: '42–51 ms',
    actual: '< 5 ms (colour heuristic, CPU)',
    status: 'NOT TESTED',
    note: 'Heuristic is faster but not the actual model. Real model latency requires GPU.',
  },
  {
    metric: 'Spectral RMSE (31 bands)',
    paperTarget: '≤ 0.038',
    actual: '~0.050 (synthetic, demo)',
    status: 'MISS',
    note: 'Measured on synthetic noise, not trained GAN. Sweet-potato domain shift applies.',
  },
  {
    metric: 'Yield R² vs formula',
    paperTarget: '0.864 (vs lab)',
    actual: '~0.99 (self-consistency)',
    status: 'NOT TESTED',
    note: 'R² is circular — formula generates both prediction and ground truth. Not lab validated.',
  },
];

const STATUS_STYLE: Record<string, string> = {
  'PASS':       'label--success',
  'MISS':       'label--danger',
  'NOT TESTED': 'label--demo',
};

export const AccuracyPage: React.FC = () => (
  <div className="section">
    <div className="container stack stack--10">
      <div className="section-header">
        <div className="section-header__eyebrow">Transparency</div>
        <h1 className="section-header__title">Accuracy and Limitations</h1>
        <p className="section-header__body">
          Benchmark targets from the paper are aspirational. The table below shows what was
          actually measured in this implementation. Nothing has been adjusted to hit a target.
        </p>
      </div>

      <div className="notice notice--warn" role="note">
        <strong>Demo mode:</strong> This deployment has no trained model weights.
        All segmentation and spectral metrics are from placeholder or synthetic evaluation.
        Run <code>make train-seg</code> and <code>make train-gan</code> with real data to obtain actual metrics.
      </div>

      {/* Metrics table */}
      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 'var(--text-sm)' }}>
          <thead>
            <tr style={{ borderBottom: '2px solid var(--border)', textAlign: 'left' }}>
              <th style={{ padding: 'var(--sp-3) var(--sp-4)', fontWeight: 600 }}>Metric</th>
              <th style={{ padding: 'var(--sp-3) var(--sp-4)', fontWeight: 600 }}>Paper target</th>
              <th style={{ padding: 'var(--sp-3) var(--sp-4)', fontWeight: 600 }}>Actual (this build)</th>
              <th style={{ padding: 'var(--sp-3) var(--sp-4)', fontWeight: 600 }}>Status</th>
              <th style={{ padding: 'var(--sp-3) var(--sp-4)', fontWeight: 600 }}>Note</th>
            </tr>
          </thead>
          <tbody>
            {METRICS.map((row, i) => (
              <tr key={row.metric} style={{ background: i % 2 === 0 ? 'transparent' : 'var(--bg-subtle)', borderBottom: '1px solid var(--border-light)' }}>
                <td style={{ padding: 'var(--sp-3) var(--sp-4)', fontWeight: 500 }}>{row.metric}</td>
                <td style={{ padding: 'var(--sp-3) var(--sp-4)', color: 'var(--text-secondary)' }}>{row.paperTarget}</td>
                <td style={{ padding: 'var(--sp-3) var(--sp-4)' }}>{row.actual}</td>
                <td style={{ padding: 'var(--sp-3) var(--sp-4)' }}>
                  <span className={`label ${STATUS_STYLE[row.status]}`}>{row.status}</span>
                </td>
                <td style={{ padding: 'var(--sp-3) var(--sp-4)', color: 'var(--text-muted)', maxWidth: 280 }}>{row.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Known gaps */}
      <div>
        <h2 style={{ fontSize: 'var(--text-2xl)', marginBottom: 'var(--sp-4)' }}>Known gaps</h2>
        <div className="stack stack--4">
          {[
            'No real residue ground-truth labels. CropAndWeed contains crop/weed annotations, not stubble masks.',
            'Agro-HSR is sweet potato, not wheat or rice residue. Spectral outputs carry domain shift.',
            '970 nm is not a band centre. Water absorption is estimated by interpolating 960 and 980 nm bands.',
            'The paper\'s split, hyperparameters, baselines, and confidence intervals are not published. Reproduction is not guaranteed even with data.',
            'omega (ω = 0.25) and psi (ψ = 0.08) offset constants have no stated derivation. They are configurable and labelled "illustrative".',
            'Stubble height default (0.08 m) is unvalidated. Uncertainty is ±20%. Shadow-based estimation is experimental.',
            'The recommendation module is decision support, not validated agronomy.',
            'Yield R² against synthetic data is circular self-consistency, not laboratory validation.',
          ].map(gap => (
            <div key={gap} style={{ display: 'flex', gap: 'var(--sp-3)', fontSize: 'var(--text-sm)', lineHeight: 1.65 }}>
              <span style={{ color: 'var(--warm-brown)', flexShrink: 0, marginTop: 2 }}>—</span>
              <span>{gap}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  </div>
);
