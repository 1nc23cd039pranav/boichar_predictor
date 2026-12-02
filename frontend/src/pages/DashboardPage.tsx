/**
 * DashboardPage.tsx - Database-driven analytics dashboard (zero `any`, strict TS).
 */
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BarChart, Bar, PieChart, Pie, Cell, Tooltip, ResponsiveContainer, XAxis, YAxis } from 'recharts';
import { useAuth } from '../context/useAuth';
import { API_BASE } from '../api/api';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Alert } from '../components/ui/Alert';
import { EmptyState } from '../components/ui/EmptyState';
import { Skeleton } from '../components/ui/Skeleton';

interface RecentAnalysisRow {
  id: number;
  created_at: string;
  crop: string;
  area_m2: number;
  dry_mass_kg: number;
  biochar_yield_kg: number;
  scr: number;
  mode: string;
}

interface Stats {
  total_analyses: number;
  total_biomass_kg: number;
  total_biochar_kg: number;
  avg_confidence_score: number;
  avg_scr: number;
  crop_distribution: Record<string, number>;
  mode_distribution: Record<string, number>;
  total_carbon_saved_kg: number;
  recent_analyses: RecentAnalysisRow[];
  analyses_this_week: number;
  analyses_this_month: number;
}

const CROP_COLORS = ['#2f6240', '#48885c', '#6aad7e', '#8fc99f', '#b5dfc0'];

export const DashboardPage: React.FC = () => {
  const { user, token } = useAuth();
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    fetch(`${API_BASE}/api/dashboard-stats`, {
      cache: 'no-store',
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    })
      .then((r) => {
        if (!r.ok) throw new Error(`Request failed (${r.status})`);
        return r.json() as Promise<Stats>;
      })
      .then((d) => {
        if (!cancelled) {
          setStats(d);
          setLoading(false);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load dashboard data');
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  const cropData = stats
    ? Object.entries(stats.crop_distribution).map(([name, value]) => ({ name, value }))
    : [];
  const modeData = stats
    ? Object.entries(stats.mode_distribution).map(([name, count]) => ({ name, count }))
    : [];

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow={`Signed in as ${user?.name || 'User'}`}
          title="Research Dashboard"
          description="Aggregated analysis metrics persisted in the database."
          actions={
            <>
              <Link to="/analyze" className="btn btn--primary">
                New Analysis
              </Link>
              <Link to="/history" className="btn btn--outline">
                View History
              </Link>
            </>
          }
        />

        {loading ? (
          <div className="kpi-grid">
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <Skeleton key={n} height={116} label="Loading dashboard metrics" />
            ))}
          </div>
        ) : error ? (
          <Alert variant="danger" role="alert" title="Could not load dashboard:">
            {error}
          </Alert>
        ) : (
          <>
            <div className="kpi-grid">
              <div className="kpi-card">
                <div className="kpi-card__label">Total Analyses</div>
                <div className="kpi-card__value">{stats?.total_analyses ?? 0}</div>
                <div className="kpi-card__sub">+{stats?.analyses_this_week ?? 0} in last 7 days</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-card__label">Estimated Dry Biomass</div>
                <div className="kpi-card__value">{((stats?.total_biomass_kg ?? 0) / 1000).toFixed(2)} t</div>
                <div className="kpi-card__sub">Cumulative dry feedstock</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-card__label">Predicted Biochar</div>
                <div className="kpi-card__value">{((stats?.total_biochar_kg ?? 0) / 1000).toFixed(2)} t</div>
                <div className="kpi-card__sub">Central formula estimates</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-card__label">Screening Carbon</div>
                <div className="kpi-card__value">{((stats?.total_carbon_saved_kg ?? 0) / 1000).toFixed(2)} t</div>
                <div className="kpi-card__sub">Indicative CO₂e screening</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-card__label">Mode Confidence Index</div>
                <div className="kpi-card__value">{((stats?.avg_confidence_score ?? 0) * 100).toFixed(0)}%</div>
                <div className="kpi-card__sub">Weighted by full vs demo runs</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-card__label">Monthly Runs</div>
                <div className="kpi-card__value">{stats?.analyses_this_month ?? 0}</div>
                <div className="kpi-card__sub">Analyses in past 30 days</div>
              </div>
            </div>

            {stats && stats.total_analyses > 0 ? (
              <div className="stack stack--6">
                <div className="charts-row">
                  <Card>
                    <h3 className="chart-card__title">Crop Distribution</h3>
                    <ResponsiveContainer width="100%" height={240}>
                      <PieChart>
                        <Pie
                          data={cropData}
                          dataKey="value"
                          nameKey="name"
                          cx="50%"
                          cy="50%"
                          outerRadius={82}
                          label={(entry) => `${entry.name} ${(((entry.percent ?? 0) * 100)).toFixed(0)}%`}
                        >
                          {cropData.map((_, i) => (
                            <Cell key={i} fill={CROP_COLORS[i % CROP_COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip />
                      </PieChart>
                    </ResponsiveContainer>
                  </Card>

                  <Card>
                    <h3 className="chart-card__title">Execution Modes</h3>
                    <ResponsiveContainer width="100%" height={240}>
                      <BarChart data={modeData}>
                        <XAxis dataKey="name" />
                        <YAxis allowDecimals={false} />
                        <Tooltip />
                        <Bar dataKey="count" fill="var(--accent)" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </Card>
                </div>

                {stats.recent_analyses.length > 0 && (
                  <Card>
                    <div className="split-row" style={{ marginBottom: 'var(--sp-4)' }}>
                      <h3>Recent Analyses</h3>
                      <Link to="/history" className="btn btn--outline btn--sm">
                        View all
                      </Link>
                    </div>
                    <div className="table-wrap">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>#</th>
                            <th>Date</th>
                            <th>Crop</th>
                            <th>Area (m²)</th>
                            <th>Biomass (kg)</th>
                            <th>Biochar (kg)</th>
                            <th>Mode</th>
                          </tr>
                        </thead>
                        <tbody>
                          {stats.recent_analyses.map((row) => (
                            <tr key={row.id}>
                              <td>{row.id}</td>
                              <td>{new Date(row.created_at).toLocaleDateString()}</td>
                              <td>
                                <Badge variant="secondary">{row.crop}</Badge>
                              </td>
                              <td>{row.area_m2?.toFixed(1)}</td>
                              <td>{row.dry_mass_kg?.toFixed(2)}</td>
                              <td>{row.biochar_yield_kg?.toFixed(2)}</td>
                              <td>
                                <Badge variant={row.mode === 'full' ? 'success' : 'warning'}>{row.mode}</Badge>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </Card>
                )}
              </div>
            ) : (
              <EmptyState
                icon="🔬"
                title="No analyses recorded yet"
                description="Run your first field analysis to populate database-backed summary charts and records."
                action={
                  <Link to="/analyze" className="btn btn--primary">
                    Start Field Analysis
                  </Link>
                }
              />
            )}
          </>
        )}
      </Container>
    </div>
  );
};
