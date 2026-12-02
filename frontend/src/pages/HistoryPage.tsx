/**
 * HistoryPage.tsx - Paginated, filterable analysis logs table with strict TypeScript types.
 */
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { API_BASE } from '../api/api';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Alert } from '../components/ui/Alert';
import { EmptyState } from '../components/ui/EmptyState';
import { Skeleton } from '../components/ui/Skeleton';

interface HistoryItem {
  id: number;
  created_at: string;
  crop: string;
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

const CROPS = ['', 'wheat', 'rice', 'maize', 'sugarcane', 'rice_husk', 'unknown'];

export const HistoryPage: React.FC = () => {
  const [data, setData] = useState<PaginatedAnalysesResponse | null>(null);
  const [page, setPage] = useState(1);
  const [crop, setCrop] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    const qs = new URLSearchParams({ page: String(page), per_page: '20' });
    if (crop) qs.set('crop', crop);

    const token = (() => {
      try {
        return localStorage.getItem('agri_token');
      } catch {
        return null;
      }
    })();
    fetch(`${API_BASE}/api/analyses/paginated?${qs}`, {
      cache: 'no-store',
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    })
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to fetch history (${res.status})`);
        return res.json() as Promise<PaginatedAnalysesResponse | HistoryItem[]>;
      })
      .then((raw) => {
        if (cancelled) return;
        // Handle either paginated object shape or legacy array shape cleanly
        if (Array.isArray(raw)) {
          const filtered = crop ? raw.filter((item) => item.crop === crop) : raw;
          setData({
            analyses: filtered,
            total: filtered.length,
            page: 1,
            per_page: filtered.length || 20,
            total_pages: 1,
          });
        } else {
          setData(raw);
        }
        setError('');
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Unable to load analysis history');
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [page, crop]);

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Research Records"
          title="Analysis History"
          description="Saved numeric field estimates persisted by the backend SQLite store."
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
              setLoading(true);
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
            title="No matching analyses"
            description="Adjust the crop filter above or run a new field analysis."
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
                          <Badge variant="secondary">{a.crop}</Badge>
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
                                const delRes = await fetch(`${API_BASE}/api/analyses/${a.id}`, { method: 'DELETE' });
                                if (!delRes.ok) throw new Error('Delete failed');
                                toast.success(`Removed analysis #${a.id}`);
                                setData((prev) =>
                                  prev
                                    ? { ...prev, analyses: prev.analyses.filter((x) => x.id !== a.id), total: Math.max(0, prev.total - 1) }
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
                    setLoading(true);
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
                    setLoading(true);
                    setPage((p) => p + 1);
                  }}
                >
                  Next →
                </Button>
              </div>
            )}
          </div>
        )}
      </Container>
    </div>
  );
};
