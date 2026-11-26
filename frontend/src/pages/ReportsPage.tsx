/**
 * ReportsPage.tsx - Phase 14: Exportable CSV, Print View & Analysis Summary Hub.
 */
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { API_BASE } from '../api/api';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';

interface AnalysisLogRow {
  id: number;
  created_at: string;
  crop: string;
  area_m2: number;
  scr: number;
  dry_mass_kg: number;
  biochar_yield_kg: number;
  moisture_content: number;
  n_offset_pct: number;
  p_offset_pct: number;
  mode: string;
}

export const ReportsPage: React.FC = () => {
  const [logs, setLogs] = useState<AnalysisLogRow[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API_BASE}/api/analyses`)
      .then((res) => (res.ok ? (res.json() as Promise<AnalysisLogRow[]>) : []))
      .then((data) => {
        setLogs(Array.isArray(data) ? data : []);
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, []);

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Reporting & Data Export / Phase 14"
          title="Research & Production Reports"
          description="Download structured CSV telemetry tables, generate vector PDF field reports, or print curated project summaries."
          actions={
            <div className="cluster no-print">
              <a className="btn btn--primary" href={`${API_BASE}/api/reports/csv`} download="agribiochar_analyses.csv">
                Export Analyses CSV
              </a>
              <Button type="button" variant="outline" onClick={() => window.print()}>
                Print Summary View
              </Button>
            </div>
          }
        />

        <Card className="stack stack--4">
          <div className="split-row">
            <div>
              <h2 className="card__title">Recent Recorded Field Runs</h2>
              <p className="text-sm text-secondary">
                To generate a multi-section visual PDF (calibration, RGB overlay, spectral curve, and advisory), run or open an image analysis in the Field Analyzer.
              </p>
            </div>
            <Link to="/analyze" className="btn btn--outline btn--sm no-print">
              Open Field Analyzer
            </Link>
          </div>

          {loading ? (
            <p className="text-sm text-muted">Loading recorded analyses…</p>
          ) : logs.length === 0 ? (
            <p className="text-sm text-muted">No analysis runs recorded yet. Submit a field image on the Analyze page first.</p>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Timestamp</th>
                    <th>Crop</th>
                    <th>SCR</th>
                    <th>Dry Biomass (kg)</th>
                    <th>Biochar Yield (kg)</th>
                    <th>N Offset</th>
                    <th>Pipeline</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.map((row) => (
                    <tr key={row.id}>
                      <td>#{row.id}</td>
                      <td>{new Date(row.created_at).toLocaleString()}</td>
                      <td>{row.crop}</td>
                      <td>{((row.scr ?? 0) * 100).toFixed(1)}%</td>
                      <td>{row.dry_mass_kg.toFixed(1)}</td>
                      <td>{row.biochar_yield_kg.toFixed(1)}</td>
                      <td>{row.n_offset_pct.toFixed(1)}%</td>
                      <td><Badge variant={row.mode === 'full' ? 'success' : 'warning'}>{row.mode}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </Container>
    </div>
  );
};
