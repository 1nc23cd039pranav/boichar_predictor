/**
 * DashboardPage.tsx - Strictly per-farmer database-driven activity dashboard across all modules.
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
  detected_crop_variety?: string | null;
  area_m2: number;
  dry_mass_kg: number;
  biochar_yield_kg: number;
  scr: number;
  mode: string;
}

interface ActivityItem {
  uid: string;
  id: number;
  module: string;
  module_label: string;
  title: string;
  summary: string;
  metric: string;
  created_at: string;
  route: string;
}

interface ActivityCounts {
  analyses?: number;
  fields?: number;
  biomass?: number;
  carbon?: number;
  simulations?: number;
  optimizations?: number;
  quality?: number;
  total?: number;
}

interface Stats {
  is_authenticated?: boolean;
  total_analyses: number;
  total_biomass_kg: number;
  total_biochar_kg: number;
  avg_confidence_score: number;
  avg_scr: number;
  crop_distribution: Record<string, number>;
  mode_distribution: Record<string, number>;
  module_distribution?: Record<string, number>;
  total_carbon_saved_kg: number;
  recent_analyses: RecentAnalysisRow[];
  analyses_this_week: number;
  analyses_this_month: number;
  activity_counts?: ActivityCounts;
  recent_activities?: ActivityItem[];
}

const CROP_COLORS = ['#2f6240', '#48885c', '#6aad7e', '#8fc99f', '#b5dfc0'];

export const DashboardPage: React.FC = () => {
  const { user, token, logout } = useAuth();
  const [fetchState, setFetchState] = useState<{
    token: string | null;
    data: Stats | null;
    error: string;
  }>({ token: null, data: null, error: '' });

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    fetch(`${API_BASE}/api/dashboard-stats`, {
      cache: 'no-store',
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((r) => {
        if (r.status === 401 || r.status === 403) {
          logout();
          throw new Error('Session expired. Please sign in again.');
        }
        if (!r.ok) throw new Error(`Request failed (${r.status})`);
        return r.json() as Promise<Stats>;
      })
      .then((d) => {
        if (!cancelled) {
          setFetchState({ token, data: d, error: '' });
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setFetchState({
            token,
            data: null,
            error: err instanceof Error ? err.message : 'Failed to load dashboard data',
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token, logout]);

  const loading = Boolean(token) && fetchState.token !== token;
  const stats = token && fetchState.token === token ? fetchState.data : null;
  const error = token && fetchState.token === token ? fetchState.error : '';

  if (!user || !token) {
    return (
      <div className="page-content">
        <Container>
          <PageHeader
            eyebrow="Farmer Workspace"
            title="My Farmer Dashboard"
            description="Sign in to view your own saved field analyses, registered plots, biomass/carbon runs, simulations, and history."
          />
          <EmptyState
            icon="🔐"
            title="Sign in to see your personal dashboard"
            description="Every farmer account keeps its own private farm analyses, field registry, and activity history in the database."
            action={
              <div className="cluster">
                <Link to="/login" className="btn btn--primary">
                  Sign in
                </Link>
                <Link to="/register" className="btn btn--outline">
                  Create Farmer Account
                </Link>
              </div>
            }
          />
        </Container>
      </div>
    );
  }

  const counts = stats?.activity_counts ?? {};
  const totalActions = counts.total ?? stats?.total_analyses ?? 0;
  const recentActivities = stats?.recent_activities ?? [];

  const cropData = stats
    ? Object.entries(stats.crop_distribution).map(([name, value]) => ({ name, value }))
    : [];
  const moduleData = stats?.module_distribution
    ? Object.entries(stats.module_distribution).map(([name, count]) => ({
        name: name.charAt(0).toUpperCase() + name.slice(1),
        count,
      }))
    : stats
      ? Object.entries(stats.mode_distribution).map(([name, count]) => ({ name, count }))
      : [];

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow={`Farmer Dashboard · ${user.name}${user.region ? ` (${user.region})` : ''}`}
          title="My Activity & Biochar Summary"
          description="Your personal metrics across Field Analysis, Maps, Biomass, Carbon, Simulator, Optimizer, and Quality."
          actions={
            <>
              <Link to="/analyze" className="btn btn--primary">
                New Analysis
              </Link>
              <Link to="/history" className="btn btn--outline">
                View Full History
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
                <div className="kpi-card__label">Total Actions Done</div>
                <div className="kpi-card__value">{totalActions}</div>
                <div className="kpi-card__sub">Across all saved modules</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-card__label">My Photo Analyses</div>
                <div className="kpi-card__value">{stats?.total_analyses ?? 0}</div>
                <div className="kpi-card__sub">+{stats?.analyses_this_week ?? 0} in last 7 days</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-card__label">Registered Fields</div>
                <div className="kpi-card__value">{counts.fields ?? 0}</div>
                <div className="kpi-card__sub">Plots tracked in Map Registry</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-card__label">Biomass &amp; Carbon Runs</div>
                <div className="kpi-card__value">{(counts.biomass ?? 0) + (counts.carbon ?? 0)}</div>
                <div className="kpi-card__sub">{counts.biomass ?? 0} biomass · {counts.carbon ?? 0} carbon</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-card__label">Simulations &amp; Optimizers</div>
                <div className="kpi-card__value">{(counts.simulations ?? 0) + (counts.optimizations ?? 0)}</div>
                <div className="kpi-card__sub">{counts.quality ?? 0} quality assessments</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-card__label">My Predicted Biochar</div>
                <div className="kpi-card__value">{((stats?.total_biochar_kg ?? 0) / 1000).toFixed(2)} t</div>
                <div className="kpi-card__sub">{((stats?.total_carbon_saved_kg ?? 0) / 1000).toFixed(2)} t screening CO₂e</div>
              </div>
            </div>

            {stats && totalActions > 0 ? (
              <div className="stack stack--6">
                <div className="charts-row">
                  <Card>
                    <h3 className="chart-card__title">My Crop Analyses</h3>
                    {cropData.length > 0 ? (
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
                    ) : (
                      <p className="text-sm text-secondary">Run a field photo analysis to chart your crop distribution.</p>
                    )}
                  </Card>

                  <Card>
                    <h3 className="chart-card__title">Activity Across Modules</h3>
                    <ResponsiveContainer width="100%" height={240}>
                      <BarChart data={moduleData}>
                        <XAxis dataKey="name" />
                        <YAxis allowDecimals={false} />
                        <Tooltip />
                        <Bar dataKey="count" fill="var(--accent)" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </Card>
                </div>

                {recentActivities.length > 0 && (
                  <Card>
                    <div className="split-row" style={{ marginBottom: 'var(--sp-4)' }}>
                      <h3>Everything You Have Done Yet (Recent)</h3>
                      <Link to="/history" className="btn btn--outline btn--sm">
                        Open Full History
                      </Link>
                    </div>
                    <div className="table-wrap">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>Module</th>
                            <th>Action / Record</th>
                            <th>Details</th>
                            <th>Result</th>
                            <th>When</th>
                            <th>Open</th>
                          </tr>
                        </thead>
                        <tbody>
                          {recentActivities.map((act) => (
                            <tr key={act.uid}>
                              <td>
                                <Badge variant="secondary">{act.module_label}</Badge>
                              </td>
                              <td><strong>{act.title}</strong></td>
                              <td className="text-sm text-secondary">{act.summary}</td>
                              <td><Badge variant="success">{act.metric}</Badge></td>
                              <td className="text-xs text-muted">{new Date(act.created_at).toLocaleString()}</td>
                              <td>
                                <Link to={act.route} className="btn btn--ghost btn--sm">
                                  Open
                                </Link>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </Card>
                )}

                {stats.recent_analyses.length > 0 && (
                  <Card>
                    <div className="split-row" style={{ marginBottom: 'var(--sp-4)' }}>
                      <h3>My Recent Photo Analyses</h3>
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
                              <td>#{row.id}</td>
                              <td>{new Date(row.created_at).toLocaleDateString()}</td>
                              <td>
                                <Badge variant="secondary">{row.detected_crop_variety || row.crop}</Badge>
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
                title="No personal activity recorded yet"
                description="Analyze a field photo, register a plot on the Map, or run Biomass / Carbon / Simulator tools to populate your dashboard."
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
