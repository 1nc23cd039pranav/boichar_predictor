/**
 * AdminResearchPage.tsx - Phase 15: Research Evaluation Telemetry & RBAC Admin Console.
 */
import React, { useEffect, useState } from 'react';
import { API_BASE } from '../api/api';
import { useAuth } from '../context/useAuth';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Alert } from '../components/ui/Alert';
import { Skeleton } from '../components/ui/Skeleton';

interface ClassifierEval {
  model?: string;
  version?: string;
  dataset?: string;
  classes?: string[];
  splits?: { train: number; val: number; test: number };
  test_metrics?: {
    accuracy: number;
    macro_precision: number;
    macro_recall: number;
    macro_f1: number;
  };
  confusion_matrix?: number[][];
}

interface ResearchMetricsResponse {
  classifier: ClassifierEval;
  detector: { status?: string; metrics?: Record<string, number>; note?: string; limitation?: string };
  segmentation: { status?: string; mode?: string; metrics?: Record<string, number>; note?: string; limitation?: string };
  spectral?: {
    status?: string;
    metrics?: Record<string, number>;
    interpolation_970nm_benchmark?: Record<string, unknown>;
    domain_note?: string;
  };
  biochar_regression: {
    status?: string;
    dataset_doi?: string;
    n_rows?: number;
    selected_model?: string;
    metrics?: Record<string, { mae?: number; rmse?: number; r2?: number }>;
    crop_residue_subset?: { n_rows?: number; mae?: number; rmse?: number; r2?: number };
    group_kfold_metrics?: Record<string, { mae?: number; rmse?: number; r2?: number }>;
    shap_global_importance?: Record<string, number>;
    note?: string;
  };
}

interface AdminOverviewResponse {
  admin: { id: number; email: string };
  counts: Record<string, number>;
  users: Array<{ id: number; email: string; name: string; role: string; created_at: string }>;
  model_versions: Record<string, unknown>;
}

export const AdminResearchPage: React.FC = () => {
  const { user, token } = useAuth();
  const [metrics, setMetrics] = useState<ResearchMetricsResponse | null>(null);
  const [overview, setOverview] = useState<AdminOverviewResponse | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const res = await fetch(`${API_BASE}/api/research/metrics`);
        if (!res.ok) {
          throw new Error(`Telemetry unavailable (${res.status})`);
        }
        if (active) {
          setMetrics((await res.json()) as ResearchMetricsResponse);
          setError('');
        }

        if (user?.role === 'admin' && token) {
          const adm = await fetch(`${API_BASE}/api/admin/overview`, {
            headers: { Authorization: `Bearer ${token}` },
          });
          if (adm.ok && active) setOverview((await adm.json()) as AdminOverviewResponse);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to reach backend telemetry endpoint.');
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [user, token]);

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Telemetry & Governance / Phase 15"
          title="Research Evaluation & Admin Console"
          description="Live held-out model benchmark artifacts, dataset status flags, and RBAC-protected platform telemetry."
        />

        {loading ? (
          <Skeleton height={300} label="Loading evaluation metrics" />
        ) : (
          <div className="stack stack--6">
            {error && (
              <Alert variant="warning" role="status" title="Backend telemetry offline:">
                {error}. Static benchmark summaries remain available on the Accuracy page.
              </Alert>
            )}
            {metrics && (
              <>
                <div className="metrics-grid">
                  <div className="metric-card">
                    <span className="metric-card__label">EfficientNet-B0 Classifier</span>
                    <strong className="metric-card__value">
                      {metrics.classifier.test_metrics ? `${(metrics.classifier.test_metrics.accuracy * 100).toFixed(1)}%` : 'N/A'}
                    </strong>
                    <span className="metric-card__note">
                      Macro-F1: {metrics.classifier.test_metrics?.macro_f1 ?? '—'} (n={metrics.classifier.splits?.test ?? 0} test patches)
                    </span>
                  </div>

                  <div className="metric-card">
                    <span className="metric-card__label">YOLO11n Object Detector</span>
                    <strong className="metric-card__value">
                      {metrics.detector.metrics?.mAP50 != null ? `${(metrics.detector.metrics.mAP50 * 100).toFixed(1)}% mAP50` : 'N/A'}
                    </strong>
                    <span className="metric-card__note">
                      Prec {metrics.detector.metrics?.precision ?? '—'} · Recall {metrics.detector.metrics?.recall ?? '—'}
                    </span>
                  </div>

                  <div className="metric-card">
                    <span className="metric-card__label">ResNet-50 U-Net Segmentation</span>
                    <strong className="metric-card__value">
                      {metrics.segmentation.metrics?.dice != null ? `Dice ${metrics.segmentation.metrics.dice}` : 'N/A'}
                    </strong>
                    <span className="metric-card__note">
                      IoU {metrics.segmentation.metrics?.iou ?? '—'} ({metrics.segmentation.status})
                    </span>
                  </div>

                  <div className="metric-card">
                    <span className="metric-card__label">Spectral GAN (Agro-HSR)</span>
                    <strong className="metric-card__value">
                      {metrics.spectral?.metrics?.overall_rmse_31bands != null
                        ? `RMSE ${metrics.spectral.metrics.overall_rmse_31bands}`
                        : 'N/A'}
                    </strong>
                    <span className="metric-card__note">
                      Target ≤ 0.038 · Sweet-potato canopy domain
                    </span>
                  </div>

                  <div className="metric-card">
                    <span className="metric-card__label">Lab Biochar XGBoost CV</span>
                    <strong className="metric-card__value">
                      {metrics.biochar_regression.metrics?.xgboost?.r2 != null
                        ? `R² ${metrics.biochar_regression.metrics.xgboost.r2}`
                        : metrics.biochar_regression.status ?? 'unknown'}
                    </strong>
                    <span className="metric-card__note">
                      {metrics.biochar_regression.n_rows
                        ? `n=${metrics.biochar_regression.n_rows} (Crop R² ${metrics.biochar_regression.crop_residue_subset?.r2 ?? '—'})`
                        : metrics.biochar_regression.note ?? 'Literature baseline active'}
                    </span>
                  </div>
                </div>

                {metrics.classifier.confusion_matrix && metrics.classifier.classes && (
                  <Card className="stack stack--3">
                    <div className="split-row">
                      <h2 className="card__title">Classifier Held-Out Test Confusion Matrix</h2>
                      <Badge variant="success">{metrics.classifier.version}</Badge>
                    </div>
                    <p className="text-xs text-muted">{metrics.classifier.dataset}</p>
                    <div className="table-wrap">
                      <table className="data-table cm-table">
                        <thead>
                          <tr>
                            <th>True \ Pred</th>
                            {metrics.classifier.classes.map((cls) => (
                              <th key={cls}>{cls}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {metrics.classifier.confusion_matrix.map((row, rIdx) => (
                            <tr key={rIdx}>
                              <th>{metrics.classifier.classes?.[rIdx] ?? rIdx}</th>
                              {row.map((val, cIdx) => (
                                <td key={cIdx} className={rIdx === cIdx && val > 0 ? 'scenario-best' : undefined}>
                                  {val}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </Card>
                )}
              </>
            )}

            {user?.role === 'admin' && overview ? (
              <Card className="stack stack--4">
                <div className="split-row">
                  <h2 className="card__title">RBAC Administrator Database Telemetry</h2>
                  <Badge variant="success">Admin: {overview.admin.email}</Badge>
                </div>

                <div className="metrics-grid">
                  {Object.entries(overview.counts).map(([key, val]) => (
                    <div key={key} className="metric-card">
                      <span className="metric-card__label" style={{ textTransform: 'capitalize' }}>{key}</span>
                      <strong className="metric-card__value">{val}</strong>
                    </div>
                  ))}
                </div>

                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Name</th>
                        <th>Email</th>
                        <th>Role</th>
                        <th>Joined</th>
                      </tr>
                    </thead>
                    <tbody>
                      {overview.users.map((u) => (
                        <tr key={u.id}>
                          <td>#{u.id}</td>
                          <td>{u.name}</td>
                          <td>{u.email}</td>
                          <td><Badge variant={u.role === 'admin' ? 'warning' : 'secondary'}>{u.role}</Badge></td>
                          <td>{new Date(u.created_at).toLocaleDateString()}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            ) : (
              <Alert variant="info" title="RBAC Admin Telemetry">
                Sign in with an account having role <code>admin</code> to inspect user management tables and database record counts.
              </Alert>
            )}
          </div>
        )}
      </Container>
    </div>
  );
};
