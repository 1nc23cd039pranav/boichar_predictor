/**
 * AccuracyPage.tsx - Transparent model accuracy & known gaps documentation.
 */
import React from 'react';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Badge, type BadgeVariant } from '../components/ui/Badge';
import { Alert } from '../components/ui/Alert';
import { Stack } from '../components/layout/Stack';

interface MetricRow {
  metric: string;
  paperTarget: string;
  actual: string;
  status: 'PASS' | 'MISS' | 'NOT TESTED';
  note: string;
}

const METRICS: MetricRow[] = [
  {
    metric: 'Residue Classifier (EfficientNet-B0)',
    paperTarget: '> 0.85 F1 (species ID)',
    actual: '92.11% Acc / 0.8725 Macro-F1',
    status: 'PASS',
    note: 'Evaluated on 152 held-out cropped patches from Roboflow Agriculture Waste (CC BY 4.0) with source-group deduplication.',
  },
  {
    metric: 'YOLO11n Object Detector',
    paperTarget: '> 0.50 mAP@50',
    actual: '0.0281 mAP@50 (Recall 0.1813)',
    status: 'MISS',
    note: 'Current host checkpoint is a 1-epoch CPU baseline on 10% training fraction; GPU multi-epoch retraining required.',
  },
  {
    metric: 'ResNet-50 U-Net Segmentation',
    paperTarget: '0.932 Dice / 0.874 mIoU',
    actual: '0.8076 Dice / 0.6785 IoU (synthetic)',
    status: 'MISS',
    note: 'Measured on 40 synthetic quadrant masks; real post-harvest field residue pixel masks are not yet available.',
  },
  {
    metric: 'Spectral RMSE (31 bands)',
    paperTarget: '≤ 0.038',
    actual: 'Not evaluated (domain shift)',
    status: 'NOT TESTED',
    note: 'Agro-HSR is sweet potato foliage; no ground-truth straw hyperspectral cube dataset is attached.',
  },
  {
    metric: 'Biochar Yield R² vs lab data',
    paperTarget: '0.864 (vs lab)',
    actual: 'Awaiting experimental CSV',
    status: 'NOT TESTED',
    note: 'XGBoost + SHAP pipeline is implemented cleanly and enters training mode once verified lab retort CSV rows are provided.',
  },
];

const STATUS_BADGE: Record<MetricRow['status'], BadgeVariant> = {
  PASS: 'success',
  MISS: 'danger',
  'NOT TESTED': 'warning',
};

export const AccuracyPage: React.FC = () => (
  <div className="page-content">
    <Container>
      <Stack gap={8}>
        <PageHeader
          eyebrow="Transparency"
          title="Accuracy & Scientific Limitations"
          description="Literature paper targets are aspirational benchmarks. This table summarizes what is actually evaluated in the current system."
        />

        <Alert variant="warning" role="note" title="Prototype Mode Disclosure:">
          No model outputs should be treated as laboratory measurements, certified carbon credits, or agronomic prescriptions without independent verification.
        </Alert>

        <Card>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Metric</th>
                  <th>Paper Target</th>
                  <th>Actual (Current Build)</th>
                  <th>Status</th>
                  <th>Note</th>
                </tr>
              </thead>
              <tbody>
                {METRICS.map((row) => (
                  <tr key={row.metric}>
                    <td style={{ fontWeight: 600 }}>{row.metric}</td>
                    <td className="text-secondary">{row.paperTarget}</td>
                    <td>{row.actual}</td>
                    <td>
                      <Badge variant={STATUS_BADGE[row.status]}>{row.status}</Badge>
                    </td>
                    <td className="text-xs text-muted" style={{ maxWidth: 300 }}>
                      {row.note}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="stack stack--4">
          <h2>Documented Gaps</h2>
          <ul style={{ paddingLeft: '1.25rem', lineHeight: 1.75 }} className="text-sm text-secondary">
            <li>CropAndWeed annotates living crops and weeds rather than post-harvest stubble or flat straw.</li>
            <li>Agro-HSR contains sweet-potato canopy spectra; cross-domain transfer to senescent residue is unvalidated.</li>
            <li>970 nm is interpolated between 960 nm and 980 nm rather than directly measured.</li>
            <li>Nitrogen (ω) and Phosphorus (ψ) offset coefficients are configurable screening heuristics.</li>
            <li>Stubble height defaults carry ±20% Monte Carlo propagation uncertainty.</li>
            <li>Synthetic R² measures self-consistency with empirical formulas rather than retort lab validation.</li>
          </ul>
        </Card>
      </Stack>
    </Container>
  </div>
);
