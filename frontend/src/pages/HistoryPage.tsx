/**
 * HistoryPage.tsx - Strictly per-farmer personal history across all modules + detailed photo analyses.
 */
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { API_BASE } from '../api/api';
import { useAuth } from '../context/useAuth';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Alert } from '../components/ui/Alert';
import { EmptyState } from '../components/ui/EmptyState';
import { Skeleton } from '../components/ui/Skeleton';
import { Tabs } from '../components/ui/Tabs';

interface HistoryItem {
  id: number;
  created_at: string;
  crop: string;
  detected_crop_variety?: string | null;
  area_m2: number;
  scr: number;
  dry_mass_kg: number;
  biochar_yield_kg: number;
  moisture_content: number;
  mode: string;
}

interface PaginatedAnalysesResponse {
  analyses: HistoryItem[];
  total: number;
  page: number;
  per_page: number;
  total_pages: number;
}

interface UnifiedActivityItem {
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

interface UnifiedHistoryResponse {
  counts: Record<string, number>;
  activities: UnifiedActivityItem[];
  total: number;
  page: number;
  per_page: number;
  total_pages: number;
}

const CROPS = ['', 'wheat', 'rice', 'maize', 'sugarcane', 'rice_husk', 'unknown'];

const MODULE_OPTIONS = [
  { value: 'all', label: 'All Activity' },
  { value: 'analysis', label: 'Field Analyses' },
  { value: 'field', label: 'Registered Fields' },
  { value: 'biomass', label: 'Biomass Estimates' },
  { value: 'carbon', label: 'Carbon Screening' },
  { value: 'simulation', label: 'Pyrolysis Simulations' },
  { value: 'optimization', label: 'Optimizations' },
  { value: 'quality', label: 'Quality Records' },
];

export const HistoryPage: React.FC = () => {
  const { user, token, logout } = useAuth();
  const [tab, setTab] = useState<'activity' | 'analyses'>('activity');

  const [moduleFilter, setModuleFilter] = useState('all');
  const [actPage, setActPage] = useState(1);
  const [actFetch, setActFetch] = useState<{
    key: string;
    data: UnifiedHistoryResponse | null;
    error: string;
  }>({ key: '', data: null, error: '' });

  const [page, setPage] = useState(1);
  const [crop, setCrop] = useState('');
  const [anaFetch, setAnaFetch] = useState<{
    key: string;
    data: PaginatedAnalysesResponse | null;
    error: string;
  }>({ key: '', data: null, error: '' });

  const actKey = token ? `${token}:${moduleFilter}:${actPage}` : '';
  const anaKey = token ? `${token}:${page}:${crop}` : '';

  useEffect(() => {
    if (!token || !actKey) return;
    let cancelled = false;
    const qs = new URLSearchParams({ module: moduleFilter, page: String(actPage), per_page: '20' });
    fetch(`${API_BASE}/api/my-history?${qs}`, {
      cache: 'no-store',
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => {
        if (res.status === 401 || res.status === 403) {
          logout();
          throw new Error('Session expired. Please sign in again.');
        }
        if (!res.ok) throw new Error(`Failed to fetch activity (${res.status})`);
        return res.json() as Promise<UnifiedHistoryResponse>;
      })
      .then((payload) => {
        if (!cancelled) {
          setActFetch({ key: actKey, data: payload, error: '' });
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setActFetch({
            key: actKey,
            data: null,
            error: err instanceof Error ? err.message : 'Unable to load activity history',
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token, actKey, moduleFilter, actPage, logout]);

  useEffect(() => {
    if (!token || !anaKey) return;
    let cancelled = false;
    const qs = new URLSearchParams({ page: String(page), per_page: '20' });
    if (crop) qs.set('crop', crop);

    fetch(`${API_BASE}/api/analyses/paginated?${qs}`, {
      cache: 'no-store',
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => {
        if (res.status === 401 || res.status === 403) {
          logout();
          throw new Error('Session expired. Please sign in again.');
        }
        if (!res.ok) throw new Error(`Failed to fetch history (${res.status})`);
        return res.json() as Promise<PaginatedAnalysesResponse | HistoryItem[]>;
      })
      .then((raw) => {
        if (cancelled) return;
        const normalized: PaginatedAnalysesResponse = Array.isArray(raw)
          ? (() => {
              const filtered = crop ? raw.filter((item) => item.crop === crop) : raw;
              return {
                analyses: filtered,
                total: filtered.length,
                page: 1,
                per_page: filtered.length || 20,
                total_pages: 1,
              };
            })()
          : raw;
        setAnaFetch({ key: anaKey, data: normalized, error: '' });
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setAnaFetch({
            key: anaKey,
            data: null,
            error: err instanceof Error ? err.message : 'Unable to load analysis history',
          });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [token, anaKey, page, crop, logout]);

  const actLoading = Boolean(token) && actFetch.key !== actKey;
  const actData = token && actFetch.key === actKey ? actFetch.data : null;
  const actError = token && actFetch.key === actKey ? actFetch.error : '';

  const loading = Boolean(token) && anaFetch.key !== anaKey;
  const data = token && anaFetch.key === anaKey ? anaFetch.data : null;
  const error = token && anaFetch.key === anaKey ? anaFetch.error : '';

  if (!user || !token) {
    return (
      <div className="page-content">
        <Container>
          <PageHeader
            eyebrow="Farmer Activity Ledger"
            title="My Activity History"
            description="Sign in to view all analyses, fields, simulations, calculations, and quality logs saved under your farmer account."
          />
          <EmptyState
            icon="🔐"
            title="Sign in to view your history"
            description="Every farmer account keeps its own private records in the database so you never see another user's work."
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

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow={`Farmer Records · ${user.name}`}
          title="My History"
          description="Everything you have run and saved across the platform, linked strictly to your farmer account."
          actions={
            <div className="cluster">
              <Link to="/reports" className="btn btn--outline">
                Export CSV / Reports
              </Link>
              <Link to="/analyze" className="btn btn--primary">
                New Analysis
              </Link>
            </div>
          }
        />

        <div style={{ marginBottom: 'var(--sp-5)' }}>
          <Tabs
            items={[
              { id: 'activity', label: `All My Activity (${actData?.counts?.total ?? 0})` },
              { id: 'analyses', label: `Photo Analyses (${data?.total ?? 0})` },
            ]}
            activeId={tab}
            onChange={(id) => setTab(id as 'activity' | 'analyses')}
            ariaLabel="History views"
          />
        </div>

        {tab === 'activity' ? (
          <div className="stack stack--4">
            <div className="filter-bar">
              <label className="field__label" htmlFor="module-filter">
                Filter by module:
              </label>
              <select
                id="module-filter"
                className="field__select"
                style={{ maxWidth: 240 }}
                value={moduleFilter}
                onChange={(e) => {
                  setModuleFilter(e.target.value);
                  setActPage(1);
                }}
              >
                {MODULE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
              <span className="text-sm text-secondary" style={{ marginLeft: 'auto' }}>
                {actData ? `${actData.total} records found` : 'Loading…'}
              </span>
            </div>

            {actLoading ? (
              <Skeleton height={280} label="Loading your activity" />
            ) : actError ? (
              <Alert variant="danger" role="alert" title="Activity unavailable:">
                {actError}
              </Alert>
            ) : !actData || actData.activities.length === 0 ? (
              <EmptyState
                icon="📋"
                title="No saved activity for this filter"
                description="Use Field Analyzer, Map Registry, Biomass, Carbon, Simulator, Optimizer, or Quality while signed in to save your work here."
                action={
                  <Link to="/analyze" className="btn btn--primary">
                    Analyze a Photo
                  </Link>
                }
              />
            ) : (
              <Card>
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Module</th>
                        <th>Title</th>
                        <th>Summary</th>
                        <th>Metric</th>
                        <th>Date</th>
                        <th>Open</th>
                      </tr>
                    </thead>
                    <tbody>
                      {actData.activities.map((item) => (
                        <tr key={item.uid}>
                          <td>
                            <Badge variant="secondary">{item.module_label}</Badge>
                          </td>
                          <td><strong>{item.title}</strong></td>
                          <td className="text-sm text-secondary">{item.summary}</td>
                          <td><Badge variant="success">{item.metric}</Badge></td>
                          <td className="text-xs text-muted">{new Date(item.created_at).toLocaleString()}</td>
                          <td>
                            <Link to={item.route} className="btn btn--ghost btn--sm">
                              Open
                            </Link>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {actData.total_pages > 1 && (
                  <div className="pagination" style={{ marginTop: 'var(--sp-4)' }}>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={actPage <= 1}
                      onClick={() => setActPage((p) => p - 1)}
                    >
                      ← Previous
                    </Button>
                    <span className="pagination__info">
                      Page {actPage} of {actData.total_pages}
                    </span>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={actPage >= actData.total_pages}
                      onClick={() => setActPage((p) => p + 1)}
                    >
                      Next →
                    </Button>
                  </div>
                )}
              </Card>
            )}
          </div>
        ) : (
          <div className="stack stack--4">
            <div className="filter-bar">
              <label className="field__label" htmlFor="crop-filter">
                Filter by crop:
              </label>
              <select
                id="crop-filter"
                className="field__select"
                style={{ maxWidth: 220 }}
                value={crop}
                onChange={(e) => {
                  setCrop(e.target.value);
                  setPage(1);
                }}
              >
                {CROPS.map((c) => (
                  <option key={c} value={c}>
                    {c ? c.replace('_', ' ') : 'All crops'}
                  </option>
                ))}
              </select>
              <span className="text-sm text-secondary" style={{ marginLeft: 'auto' }}>
                {data ? `${data.total} analyses found` : 'Loading count…'}
              </span>
            </div>

            {loading ? (
              <Skeleton height={280} label="Loading analysis history" />
            ) : error ? (
              <Alert variant="danger" role="alert" title="History unavailable:">
                {error}
              </Alert>
            ) : !data || data.analyses.length === 0 ? (
              <EmptyState
                icon="📋"
                title="No matching photo analyses"
                description="Adjust the crop filter above or run a new field photo analysis."
                action={
                  <Link to="/analyze" className="btn btn--primary">
                    Analyze a Photo
                  </Link>
                }
              />
            ) : (
              <div className="stack stack--4">
                <Card>
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Date</th>
                          <th>Crop</th>
                          <th>Area (m²)</th>
                          <th>SCR</th>
                          <th>Biomass (kg)</th>
                          <th>Biochar (kg)</th>
                          <th>MC (%)</th>
                          <th>Mode</th>
                          <th>Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.analyses.map((a) => (
                          <tr key={a.id}>
                            <td>#{a.id}</td>
                            <td>{new Date(a.created_at).toLocaleString()}</td>
                            <td>
                              <Badge variant="secondary">{a.detected_crop_variety || a.crop}</Badge>
                            </td>
                            <td>{a.area_m2?.toFixed(1)}</td>
                            <td>{((a.scr ?? 0) * 100).toFixed(1)}%</td>
                            <td>{a.dry_mass_kg?.toFixed(2)}</td>
                            <td>{a.biochar_yield_kg?.toFixed(2)}</td>
                            <td>{((a.moisture_content ?? 0) * 100).toFixed(1)}%</td>
                            <td>
                              <Badge variant={a.mode === 'full' ? 'success' : 'warning'}>{a.mode}</Badge>
                            </td>
                            <td>
                              <Button
                                type="button"
                                variant="danger"
                                size="sm"
                                onClick={async () => {
                                  try {
                                    const delRes = await fetch(`${API_BASE}/api/analyses/${a.id}`, {
                                      method: 'DELETE',
                                      headers: { Authorization: `Bearer ${token}` },
                                    });
                                    if (!delRes.ok) throw new Error('Delete failed');
                                    toast.success(`Removed analysis #${a.id}`);
                                    setAnaFetch((prev) =>
                                      prev.data
                                        ? {
                                            ...prev,
                                            data: {
                                              ...prev.data,
                                              analyses: prev.data.analyses.filter((x) => x.id !== a.id),
                                              total: Math.max(0, prev.data.total - 1),
                                            },
                                          }
                                        : prev
                                    );
                                  } catch (err) {
                                    toast.error(err instanceof Error ? err.message : 'Delete failed');
                                  }
                                }}
                              >
                                Delete
                              </Button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Card>

                {data.total_pages > 1 && (
                  <div className="pagination">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={page <= 1}
                      onClick={() => {
                        setPage((p) => p - 1);
                      }}
                    >
                      ← Previous
                    </Button>
                    <span className="pagination__info">
                      Page {page} of {data.total_pages}
                    </span>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={page >= data.total_pages}
                      onClick={() => {
                        setPage((p) => p + 1);
                      }}
                    >
                      Next →
                    </Button>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </Container>
    </div>
  );
};
