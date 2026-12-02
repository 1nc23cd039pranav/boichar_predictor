/**
 * AdminResearchPage.tsx - Dedicated /admin Administrator Panel:
 *   - Accessible directly via /admin URL (never linked on farmer UI/Footer/Login)
 *   - Strictly single-admin platform authentication
 *   - Cache-busted ('no-store') database-backed queries on every load/save
 *   - Full Registered Farmers Directory, Account Detail Inspector,
 *     Create/Edit/Suspend/Activate/Delete Farmers, Password Reset, CSV Export,
 *     Field Scans & Persistent Platform Settings
 */
import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { API_BASE } from '../api/api';
import { useAuth } from '../context/useAuth';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { FormField } from '../components/ui/FormField';
import { Skeleton } from '../components/ui/Skeleton';
import { Tabs, type TabItem } from '../components/ui/Tabs';

interface ManagedFarmer {
  id: number;
  email: string;
  phone?: string | null;
  name: string;
  role: string;
  organization?: string | null;
  region?: string | null;
  preferred_crop?: string | null;
  is_active: boolean;
  status?: string;
  created_at: string;
  updated_at?: string;
  fields_count: number;
  analyses_count?: number;
  total_area_ha: number;
  total_biomass_t: number;
  simulations_count: number;
  optimizations_count: number;
  quality_count: number;
}

interface FarmerDetailResponse {
  farmer: ManagedFarmer;
  fields: Array<{
    id: number;
    name: string;
    crop_type: string;
    area_ha: number;
    latitude: number;
    longitude: number;
    soil_type?: string | null;
    estimated_biomass_t: number;
    created_at: string;
  }>;
  analyses?: Array<{
    id: number;
    created_at: string;
    crop: string;
    detected_crop_variety?: string | null;
    scr: number;
    biochar_yield_kg: number;
  }>;
  simulations: Array<{
    id: number;
    name: string;
    feedstock_type: string;
    temperature_c: number;
    predicted_biochar_kg: number;
    created_at: string;
  }>;
  optimizations_count: number;
  quality_count: number;
}

interface UsersResponse {
  admin: { id: number; email: string };
  summary: {
    total_farmers: number;
    active_farmers: number;
    inactive_farmers: number;
    matching_count: number;
    regions: string[];
  };
  users: ManagedFarmer[];
  farmers: ManagedFarmer[];
}

interface AdminStatsResponse {
  admin: { id: number; email: string };
  counts: Record<string, number>;
  recent_analyses: Array<{
    id: number;
    user_id?: number | null;
    farmer_email?: string | null;
    created_at: string;
    crop: string;
    detected_crop_variety?: string | null;
    area_m2: number;
    scr: number;
    biochar_yield_kg: number;
    mode: string;
  }>;
  audit_logs: Array<{
    id: number;
    action: string;
    resource_type: string;
    detail: string;
    created_at: string;
  }>;
}

interface AdminSettingItem {
  key: string;
  value: string;
  description?: string | null;
  updated_at?: string | null;
}

interface AdminSettingsResponse {
  settings: Record<string, string>;
  items: AdminSettingItem[];
}

type AdminTab = 'farmers' | 'activity' | 'settings' | 'audit';

const ADMIN_TABS: TabItem<AdminTab>[] = [
  { id: 'farmers', label: 'Registered Farmers' },
  { id: 'activity', label: 'Field Scans' },
  { id: 'settings', label: 'Platform Settings' },
  { id: 'audit', label: 'Admin Audit Log' },
];

export const AdminResearchPage: React.FC = () => {
  const { user, token, adminLogin, logout } = useAuth();
  const isAdmin = user?.role === 'admin' && Boolean(token);

  // Admin sign-in state
  const [loginEmail, setLoginEmail] = useState('');
  const [loginPassword, setLoginPassword] = useState('');
  const [loginBusy, setLoginBusy] = useState(false);

  // Admin portal state
  const [activeTab, setActiveTab] = useState<AdminTab>('farmers');
  const [overview, setOverview] = useState<AdminStatsResponse | null>(null);
  const [farmersData, setFarmersData] = useState<UsersResponse | null>(null);
  const [settingsItems, setSettingsItems] = useState<AdminSettingItem[]>([]);
  const [settingsForm, setSettingsForm] = useState<Record<string, string>>({});
  const [settingsSaving, setSettingsSaving] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // Search & filter state
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'active' | 'inactive'>('all');
  const [regionFilter, setRegionFilter] = useState('');

  // Farmer details inspector drawer/modal state
  const [inspectDetail, setInspectDetail] = useState<FarmerDetailResponse | null>(null);
  const [inspectLoading, setInspectLoading] = useState(false);

  // Add/Edit modal state
  const [modalMode, setModalMode] = useState<'create' | 'edit' | null>(null);
  const [editingFarmer, setEditingFarmer] = useState<ManagedFarmer | null>(null);
  const [formName, setFormName] = useState('');
  const [formEmail, setFormEmail] = useState('');
  const [formPhone, setFormPhone] = useState('');
  const [formPassword, setFormPassword] = useState('');
  const [formOrg, setFormOrg] = useState('');
  const [formRegion, setFormRegion] = useState('');
  const [formCrop, setFormCrop] = useState('');
  const [formActive, setFormActive] = useState(true);
  const [saving, setSaving] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  const loadAdminData = useCallback(async () => {
    if (!isAdmin || !token) {
      setFarmersData(null);
      setOverview(null);
      setSettingsItems([]);
      return;
    }

    setLoading(true);
    setError('');
    try {
      const qs = new URLSearchParams({ status: statusFilter });
      if (search.trim()) qs.set('search', search.trim());
      if (regionFilter.trim()) qs.set('region', regionFilter.trim());

      const headers = { Authorization: `Bearer ${token}` };
      const [uRes, sRes, cfgRes] = await Promise.all([
        fetch(`${API_BASE}/api/admin/users?${qs.toString()}`, { cache: 'no-store', headers }),
        fetch(`${API_BASE}/api/admin/stats`, { cache: 'no-store', headers }),
        fetch(`${API_BASE}/api/admin/settings`, { cache: 'no-store', headers }),
      ]);

      if (uRes.status === 401 || uRes.status === 403 || sRes.status === 401 || sRes.status === 403) {
        toast.error('Administrator session expired. Please sign in again.');
        logout();
        return;
      }

      if (!uRes.ok) {
        const err = await uRes.json().catch(() => ({ detail: `HTTP ${uRes.status}` }));
        throw new Error(err.detail || 'Failed to load registered farmers');
      }
      setFarmersData((await uRes.json()) as UsersResponse);

      if (sRes.ok) {
        setOverview((await sRes.json()) as AdminStatsResponse);
      }

      if (cfgRes.ok) {
        const cfgPayload = (await cfgRes.json()) as AdminSettingsResponse;
        setSettingsItems(cfgPayload.items);
        setSettingsForm(cfgPayload.settings);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach admin database API.');
    } finally {
      setLoading(false);
    }
  }, [isAdmin, token, statusFilter, search, regionFilter, logout]);

  useEffect(() => {
    void Promise.resolve().then(() => loadAdminData());
  }, [loadAdminData]);

  const handleAdminSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!loginEmail.trim() || !loginPassword) {
      toast.error('Enter administrator email and password.');
      return;
    }
    setLoginBusy(true);
    try {
      await adminLogin(loginEmail, loginPassword);
      setLoginPassword('');
      toast.success('Signed in to Admin Panel.');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Administrator login failed.');
    } finally {
      setLoginBusy(false);
    }
  };

  const openInspectFarmer = async (farmerId: number) => {
    if (!token) return;
    setInspectLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/admin/users/${farmerId}`, {
        cache: 'no-store',
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Failed to load farmer details' }));
        throw new Error(err.detail || 'Failed to load farmer details');
      }
      setInspectDetail((await res.json()) as FarmerDetailResponse);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not load farmer details.');
    } finally {
      setInspectLoading(false);
    }
  };

  const openCreateModal = () => {
    setModalMode('create');
    setEditingFarmer(null);
    setFormName('');
    setFormEmail('');
    setFormPhone('');
    setFormPassword('');
    setFormOrg('');
    setFormRegion('');
    setFormCrop('');
    setFormActive(true);
  };

  const openEditModal = (f: ManagedFarmer) => {
    setInspectDetail(null);
    setModalMode('edit');
    setEditingFarmer(f);
    setFormName(f.name);
    setFormEmail(f.email);
    setFormPhone(f.phone || '');
    setFormPassword('');
    setFormOrg(f.organization || '');
    setFormRegion(f.region || '');
    setFormCrop(f.preferred_crop || '');
    setFormActive(f.is_active);
  };

  const handleSaveFarmer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    if (!formName.trim() || !formEmail.trim()) {
      toast.error('Name and email are required.');
      return;
    }
    if (modalMode === 'create' && formPassword.length < 6) {
      toast.error('Password must be at least 6 characters.');
      return;
    }
    if (modalMode === 'edit' && formPassword.trim() && formPassword.trim().length < 6) {
      toast.error('New password must be at least 6 characters.');
      return;
    }

    setSaving(true);
    try {
      if (modalMode === 'create') {
        const res = await fetch(`${API_BASE}/api/admin/users`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({
            name: formName.trim(),
            email: formEmail.trim().toLowerCase(),
            phone: formPhone.trim() || null,
            password: formPassword,
            organization: formOrg.trim() || null,
            region: formRegion.trim() || null,
            preferred_crop: formCrop.trim() || null,
          }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: 'Failed to create farmer' }));
          throw new Error(err.detail || 'Failed to create farmer');
        }
        toast.success('Farmer account saved to database.');
      } else if (modalMode === 'edit' && editingFarmer) {
        const res = await fetch(`${API_BASE}/api/admin/users/${editingFarmer.id}`, {
          method: 'PATCH',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({
            name: formName.trim(),
            email: formEmail.trim().toLowerCase(),
            phone: formPhone.trim(),
            organization: formOrg.trim(),
            region: formRegion.trim(),
            preferred_crop: formCrop.trim(),
            is_active: formActive,
            status: formActive ? 'active' : 'suspended',
            ...(formPassword.trim() ? { new_password: formPassword.trim() } : {}),
          }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: 'Failed to update farmer' }));
          throw new Error(err.detail || 'Failed to update farmer');
        }
        toast.success('Farmer changes persisted to database.');
      }
      setModalMode(null);
      await loadAdminData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Database save failed.');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleStatus = async (f: ManagedFarmer) => {
    if (!token) return;
    const nextActive = !f.is_active;
    try {
      const res = await fetch(`${API_BASE}/api/admin/users/${f.id}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          is_active: nextActive,
          status: nextActive ? 'active' : 'suspended',
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Status update failed' }));
        throw new Error(err.detail || 'Status update failed');
      }
      toast.success(nextActive ? `Reactivated ${f.name}` : `Suspended ${f.name}`);
      await loadAdminData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Unable to update status.');
    }
  };

  const handleDeleteFarmer = async (id: number) => {
    if (!token) return;
    try {
      const res = await fetch(`${API_BASE}/api/admin/users/${id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Delete failed' }));
        throw new Error(err.detail || 'Delete failed');
      }
      setConfirmDeleteId(null);
      setInspectDetail(null);
      toast.success(`Deleted farmer #${id}`);
      await loadAdminData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Unable to delete farmer.');
    }
  };

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setSettingsSaving(true);
    try {
      const res = await fetch(`${API_BASE}/api/admin/settings`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ settings: settingsForm }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Failed to save platform settings' }));
        throw new Error(err.detail || 'Failed to save platform settings');
      }
      const savedPayload = (await res.json()) as AdminSettingsResponse;
      setSettingsItems(savedPayload.items);
      setSettingsForm(savedPayload.settings);
      toast.success('Platform settings saved permanently to database.');
      await loadAdminData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Unable to save settings.');
    } finally {
      setSettingsSaving(false);
    }
  };

  const handleExportCsv = async () => {
    if (!token) return;
    try {
      const res = await fetch(`${API_BASE}/api/admin/farmers/csv`, {
        cache: 'no-store',
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) throw new Error('CSV export failed');
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'registered_farmers.csv';
      a.click();
      URL.revokeObjectURL(url);
      toast.success('Farmers CSV exported.');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to export CSV.');
    }
  };

  if (!isAdmin) {
    return (
      <div className="auth-page">
        <div className="auth-card">
          <div className="auth-card__header">
            <div className="auth-card__icon" aria-hidden="true">
              🛡️
            </div>
            <h1>Admin Panel Login</h1>
            <p className="auth-card__subtitle">
              Restricted single-administrator portal for viewing and managing all registered farmers.
            </p>
          </div>

          {user && user.role !== 'admin' && (
            <Alert variant="warning" title="Farmer session active">
              Signed in as Farmer <strong>{user.email}</strong>. Enter Administrator credentials below to enter the
              Admin Panel.
            </Alert>
          )}

          <form className="auth-form" onSubmit={handleAdminSignIn}>
            <FormField id="admin-email" label="Administrator email">
              <input
                className="field__input"
                id="admin-email"
                type="email"
                autoComplete="email"
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                placeholder="admin@agribiochar.local"
                required
              />
            </FormField>

            <FormField id="admin-password" label="Password">
              <input
                className="field__input"
                id="admin-password"
                type="password"
                autoComplete="current-password"
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                placeholder="••••••••"
                required
              />
            </FormField>

            <Button type="submit" fullWidth loading={loginBusy}>
              {loginBusy ? 'Verifying administrator…' : 'Sign in to Admin Panel'}
            </Button>
          </form>
        </div>
      </div>
    );
  }

  const summary = farmersData?.summary;
  const farmerRows = farmersData?.users ?? farmersData?.farmers ?? [];

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Single-Admin Governance"
          title="Farmer Directory & Account Management"
          description="Inspect registered farmers, update regional and profile details, manage account access, and configure persisted platform settings."
        />

        <div className="stack stack--6">
          <div className="split-row">
            <Tabs items={ADMIN_TABS} activeId={activeTab} onChange={setActiveTab} ariaLabel="Admin sections" />
            <div className="cluster">
              <Button type="button" variant="outline" size="sm" onClick={() => void loadAdminData()} disabled={loading}>
                Refresh
              </Button>
              <Button type="button" variant="outline" size="sm" onClick={() => void handleExportCsv()}>
                Export Farmers CSV
              </Button>
              <Button type="button" variant="primary" size="sm" onClick={openCreateModal}>
                + Add Farmer
              </Button>
              <Button type="button" variant="ghost" size="sm" onClick={logout}>
                Sign Out
              </Button>
            </div>
          </div>

          {error && (
            <Alert variant="warning" role="alert" title="Admin API Warning:">
              {error}
            </Alert>
          )}

          {loading && !farmersData ? (
            <Skeleton height={320} label="Loading registered farmers" />
          ) : activeTab === 'farmers' ? (
            <div className="stack stack--6">
              <div className="metrics-grid">
                <div className="metric-card">
                  <span className="metric-card__label">Registered Farmers</span>
                  <strong className="metric-card__value">{summary?.total_farmers ?? 0}</strong>
                  <span className="metric-card__note">Persisted in database</span>
                </div>
                <div className="metric-card">
                  <span className="metric-card__label">Active Accounts</span>
                  <strong className="metric-card__value">{summary?.active_farmers ?? 0}</strong>
                  <span className="metric-card__note">Authorized to sign in</span>
                </div>
                <div className="metric-card">
                  <span className="metric-card__label">Suspended Accounts</span>
                  <strong className="metric-card__value">{summary?.inactive_farmers ?? 0}</strong>
                  <span className="metric-card__note">Sign-in disabled</span>
                </div>
                <div className="metric-card">
                  <span className="metric-card__label">Covered Regions</span>
                  <strong className="metric-card__value">{summary?.regions.length ?? 0}</strong>
                  <span className="metric-card__note">
                    {overview?.counts.fields ?? 0} registered fields · {overview?.counts.analyses ?? 0} scans
                  </span>
                </div>
              </div>

              <Card className="stack stack--4">
                <div className="form-row">
                  <FormField id="farmer-search" label="Search registered farmers">
                    <input
                      id="farmer-search"
                      type="search"
                      className="field__input"
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      placeholder="Name, email, phone, region, crop, or farm…"
                    />
                  </FormField>

                  <FormField id="farmer-status" label="Account status">
                    <select
                      id="farmer-status"
                      className="field__input"
                      value={statusFilter}
                      onChange={(e) => setStatusFilter(e.target.value as 'all' | 'active' | 'inactive')}
                    >
                      <option value="all">All statuses</option>
                      <option value="active">Active only</option>
                      <option value="inactive">Suspended only</option>
                    </select>
                  </FormField>

                  <FormField id="farmer-region" label="Filter by region">
                    <select
                      id="farmer-region"
                      className="field__input"
                      value={regionFilter}
                      onChange={(e) => setRegionFilter(e.target.value)}
                    >
                      <option value="">All regions</option>
                      {(summary?.regions ?? []).map((r) => (
                        <option key={r} value={r}>
                          {r}
                        </option>
                      ))}
                    </select>
                  </FormField>
                </div>

                {farmersData && farmerRows.length === 0 ? (
                  <Alert variant="info" title="No registered farmers found">
                    No farmer records match your current search or filter criteria.
                  </Alert>
                ) : (
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Farmer</th>
                          <th>Email &amp; Phone</th>
                          <th>Region &amp; Farm</th>
                          <th>Activity</th>
                          <th>Status</th>
                          <th>Registered</th>
                          <th>Manage</th>
                        </tr>
                      </thead>
                      <tbody>
                        {farmerRows.map((f) => (
                          <tr key={f.id}>
                            <td>#{f.id}</td>
                            <td>
                              <strong>{f.name}</strong>
                              {f.preferred_crop && (
                                <div className="text-xs text-muted">Crop: {f.preferred_crop}</div>
                              )}
                            </td>
                            <td>
                              <div>{f.email}</div>
                              {f.phone && <div className="text-xs text-muted">{f.phone}</div>}
                            </td>
                            <td>
                              <div>{f.region || 'Unassigned'}</div>
                              {f.organization && (
                                <div className="text-xs text-muted">{f.organization}</div>
                              )}
                            </td>
                            <td>
                              <div className="text-xs">
                                {f.analyses_count ?? 0} scans · {f.fields_count} fields
                              </div>
                              <div className="text-xs text-muted">
                                {f.total_area_ha.toFixed(1)} ha · {f.simulations_count} sims
                              </div>
                            </td>
                            <td>
                              <Badge variant={f.is_active ? 'success' : 'warning'}>
                                {f.is_active ? 'Active' : 'Suspended'}
                              </Badge>
                            </td>
                            <td>{new Date(f.created_at).toLocaleDateString()}</td>
                            <td>
                              <div className="cluster">
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  onClick={() => void openInspectFarmer(f.id)}
                                  disabled={inspectLoading}
                                >
                                  Details
                                </Button>
                                <Button type="button" variant="outline" size="sm" onClick={() => openEditModal(f)}>
                                  Edit
                                </Button>
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="sm"
                                  onClick={() => void handleToggleStatus(f)}
                                >
                                  {f.is_active ? 'Suspend' : 'Activate'}
                                </Button>
                                {confirmDeleteId === f.id ? (
                                  <>
                                    <Button
                                      type="button"
                                      variant="danger"
                                      size="sm"
                                      onClick={() => void handleDeleteFarmer(f.id)}
                                    >
                                      Confirm
                                    </Button>
                                    <Button
                                      type="button"
                                      variant="ghost"
                                      size="sm"
                                      onClick={() => setConfirmDeleteId(null)}
                                    >
                                      Cancel
                                    </Button>
                                  </>
                                ) : (
                                  <Button
                                    type="button"
                                    variant="danger"
                                    size="sm"
                                    onClick={() => setConfirmDeleteId(f.id)}
                                  >
                                    Delete
                                  </Button>
                                )}
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>
            </div>
          ) : activeTab === 'activity' ? (
            <Card className="stack stack--4">
              <div className="split-row">
                <h2 className="card__title">Persisted Field Analyses</h2>
                <Badge variant="outline">{overview?.counts.analyses ?? 0} total scans</Badge>
              </div>
              {overview && overview.recent_analyses.length > 0 ? (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Date</th>
                        <th>Farmer</th>
                        <th>Detected Crop</th>
                        <th>Area (m²)</th>
                        <th>SCR</th>
                        <th>Biochar Yield (kg)</th>
                        <th>Mode</th>
                      </tr>
                    </thead>
                    <tbody>
                      {overview.recent_analyses.map((a) => (
                        <tr key={a.id}>
                          <td>#{a.id}</td>
                          <td>{new Date(a.created_at).toLocaleString()}</td>
                          <td>{a.farmer_email || 'Guest'}</td>
                          <td style={{ textTransform: 'capitalize' }}>
                            {(a.detected_crop_variety || a.crop).replaceAll('_', ' ')}
                          </td>
                          <td>{Number(a.area_m2).toFixed(2)}</td>
                          <td>{(Number(a.scr) * 100).toFixed(1)}%</td>
                          <td>{Number(a.biochar_yield_kg).toFixed(2)}</td>
                          <td>
                            <Badge variant={a.mode === 'full' ? 'success' : 'secondary'}>{a.mode}</Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <Alert variant="info" title="No field analyses recorded yet">
                  Field analysis scans uploaded by farmers will appear here.
                </Alert>
              )}
            </Card>
          ) : activeTab === 'settings' ? (
            <Card className="stack stack--4">
              <div className="split-row">
                <div>
                  <h2 className="card__title">Persistent Platform Settings</h2>
                  <p className="text-xs text-muted">
                    Saved directly in the backend database (`admin_settings`) and preserved across restarts.
                  </p>
                </div>
                <Badge variant="success">DB Persisted</Badge>
              </div>

              <form onSubmit={handleSaveSettings} className="stack stack--4">
                {settingsItems.map((item) => (
                  <FormField
                    key={item.key}
                    id={`setting-${item.key}`}
                    label={item.key.replaceAll('_', ' ')}
                    hint={item.description || undefined}
                  >
                    <input
                      id={`setting-${item.key}`}
                      type="text"
                      className="field__input"
                      value={settingsForm[item.key] ?? ''}
                      onChange={(e) =>
                        setSettingsForm((prev) => ({
                          ...prev,
                          [item.key]: e.target.value,
                        }))
                      }
                    />
                  </FormField>
                ))}
                <div className="cluster">
                  <Button type="submit" variant="primary" loading={settingsSaving}>
                    {settingsSaving ? 'Saving to Database…' : 'Save Platform Settings'}
                  </Button>
                </div>
              </form>
            </Card>
          ) : (
            <Card className="stack stack--4">
              <div className="split-row">
                <h2 className="card__title">Administrator Security &amp; Audit Trail</h2>
                <Badge variant="success">Single Admin Enforced</Badge>
              </div>
              {overview && overview.audit_logs.length > 0 ? (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Timestamp</th>
                        <th>Action</th>
                        <th>Detail</th>
                      </tr>
                    </thead>
                    <tbody>
                      {overview.audit_logs.map((a) => (
                        <tr key={a.id}>
                          <td>{new Date(a.created_at).toLocaleString()}</td>
                          <td>
                            <Badge variant="outline">{a.action}</Badge>
                          </td>
                          <td>{a.detail}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <Alert variant="info" title="No audit logs yet">
                  Administrative actions on farmer accounts and settings are logged here automatically.
                </Alert>
              )}
            </Card>
          )}
        </div>

        {/* Farmer Detail Inspector Modal */}
        {inspectDetail && (
          <div
            className="camera-modal-backdrop"
            role="dialog"
            aria-modal="true"
            aria-labelledby="inspect-farmer-title"
            onClick={(e) => {
              if (e.target === e.currentTarget) setInspectDetail(null);
            }}
          >
            <div className="camera-modal">
              <div className="camera-modal__header">
                <div>
                  <h2 id="inspect-farmer-title" className="camera-modal__title">
                    Farmer Account #{inspectDetail.farmer.id} — {inspectDetail.farmer.name}
                  </h2>
                  <p className="camera-modal__subtitle">
                    {inspectDetail.farmer.email}
                    {inspectDetail.farmer.phone ? ` · ${inspectDetail.farmer.phone}` : ''}
                    {' · '}
                    {inspectDetail.farmer.region || 'No region set'}
                  </p>
                </div>
                <button
                  type="button"
                  className="camera-modal__close"
                  onClick={() => setInspectDetail(null)}
                  aria-label="Close farmer details"
                >
                  ✕
                </button>
              </div>

              <div className="stack stack--4" style={{ padding: 'var(--sp-5)', overflowY: 'auto' }}>
                <div className="metrics-grid">
                  <div className="metric-card">
                    <span className="metric-card__label">Status</span>
                    <strong className="metric-card__value">
                      {inspectDetail.farmer.is_active ? 'Active' : 'Suspended'}
                    </strong>
                  </div>
                  <div className="metric-card">
                    <span className="metric-card__label">Region</span>
                    <strong className="metric-card__value" style={{ fontSize: 'var(--text-base)' }}>
                      {inspectDetail.farmer.region || '—'}
                    </strong>
                  </div>
                  <div className="metric-card">
                    <span className="metric-card__label">Analyses</span>
                    <strong className="metric-card__value">{inspectDetail.analyses?.length ?? 0}</strong>
                  </div>
                  <div className="metric-card">
                    <span className="metric-card__label">Registered Fields</span>
                    <strong className="metric-card__value">{inspectDetail.fields.length}</strong>
                  </div>
                </div>

                <div className="text-sm">
                  <strong>Phone:</strong> {inspectDetail.farmer.phone || 'Not provided'} ·{' '}
                  <strong>Farm / Co-op:</strong> {inspectDetail.farmer.organization || 'Not specified'} ·{' '}
                  <strong>Preferred Crop:</strong> {inspectDetail.farmer.preferred_crop || 'Not specified'} ·{' '}
                  <strong>Joined:</strong> {new Date(inspectDetail.farmer.created_at).toLocaleString()}
                </div>

                {inspectDetail.fields.length > 0 && (
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Field Name</th>
                          <th>Crop</th>
                          <th>Area (ha)</th>
                          <th>Coordinates</th>
                          <th>Biomass (t)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {inspectDetail.fields.map((fld) => (
                          <tr key={fld.id}>
                            <td>{fld.name}</td>
                            <td>{fld.crop_type}</td>
                            <td>{fld.area_ha.toFixed(2)}</td>
                            <td>
                              {fld.latitude.toFixed(3)}, {fld.longitude.toFixed(3)}
                            </td>
                            <td>{fld.estimated_biomass_t.toFixed(2)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                <div className="camera-modal__footer" style={{ paddingInline: 0, paddingBottom: 0 }}>
                  <Button type="button" variant="outline" onClick={() => openEditModal(inspectDetail.farmer)}>
                    Edit Farmer
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => void handleToggleStatus(inspectDetail.farmer)}
                  >
                    {inspectDetail.farmer.is_active ? 'Suspend Account' : 'Reactivate Account'}
                  </Button>
                  <Button
                    type="button"
                    variant="danger"
                    onClick={() => void handleDeleteFarmer(inspectDetail.farmer.id)}
                  >
                    Delete Account
                  </Button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Create / Edit Farmer Modal */}
        {modalMode && (
          <div
            className="camera-modal-backdrop"
            role="dialog"
            aria-modal="true"
            aria-labelledby="farmer-modal-title"
            onClick={(e) => {
              if (e.target === e.currentTarget) setModalMode(null);
            }}
          >
            <div className="camera-modal">
              <div className="camera-modal__header">
                <div>
                  <h2 id="farmer-modal-title" className="camera-modal__title">
                    {modalMode === 'create' ? 'Register New Farmer' : `Edit Farmer #${editingFarmer?.id}`}
                  </h2>
                  <p className="camera-modal__subtitle">
                    {modalMode === 'create'
                      ? 'Creates a persistent farmer account in the backend database.'
                      : 'Update farmer profile details, region, status, or reset password.'}
                  </p>
                </div>
                <button
                  type="button"
                  className="camera-modal__close"
                  onClick={() => setModalMode(null)}
                  aria-label="Close modal"
                >
                  ✕
                </button>
              </div>

              <form onSubmit={handleSaveFarmer} className="stack stack--4" style={{ padding: 'var(--sp-5)' }}>
                <FormField id="modal-name" label="Full name">
                  <input
                    id="modal-name"
                    type="text"
                    className="field__input"
                    value={formName}
                    onChange={(e) => setFormName(e.target.value)}
                    required
                  />
                </FormField>

                <div className="form-row">
                  <FormField id="modal-email" label="Email address">
                    <input
                      id="modal-email"
                      type="email"
                      className="field__input"
                      value={formEmail}
                      onChange={(e) => setFormEmail(e.target.value)}
                      required
                    />
                  </FormField>

                  <FormField id="modal-phone" label="Phone number">
                    <input
                      id="modal-phone"
                      type="tel"
                      className="field__input"
                      value={formPhone}
                      onChange={(e) => setFormPhone(e.target.value)}
                      placeholder="+91 98765 43210"
                    />
                  </FormField>
                </div>

                <div className="form-row">
                  <FormField id="modal-region" label="Region / State">
                    <input
                      id="modal-region"
                      type="text"
                      className="field__input"
                      value={formRegion}
                      onChange={(e) => setFormRegion(e.target.value)}
                      placeholder="e.g. Karnataka"
                    />
                  </FormField>

                  <FormField id="modal-org" label="Farm / Co-op Name">
                    <input
                      id="modal-org"
                      type="text"
                      className="field__input"
                      value={formOrg}
                      onChange={(e) => setFormOrg(e.target.value)}
                      placeholder="e.g. Mandya Growers"
                    />
                  </FormField>
                </div>

                <div className="form-row">
                  <FormField id="modal-crop" label="Primary Crop">
                    <input
                      id="modal-crop"
                      type="text"
                      className="field__input"
                      value={formCrop}
                      onChange={(e) => setFormCrop(e.target.value)}
                      placeholder="e.g. Paddy Straw, Wheat"
                    />
                  </FormField>

                  <FormField
                    id="modal-pass"
                    label={modalMode === 'create' ? 'Initial Password' : 'Reset Password (optional)'}
                  >
                    <input
                      id="modal-pass"
                      type="password"
                      className="field__input"
                      value={formPassword}
                      onChange={(e) => setFormPassword(e.target.value)}
                      placeholder="Min 6 characters"
                      required={modalMode === 'create'}
                    />
                  </FormField>
                </div>

                {modalMode === 'edit' && (
                  <label className="toggle-label">
                    <input
                      type="checkbox"
                      checked={formActive}
                      onChange={(e) => setFormActive(e.target.checked)}
                    />
                    <span>Account active (allow farmer sign-in)</span>
                  </label>
                )}

                <div className="camera-modal__footer" style={{ paddingInline: 0, paddingBottom: 0 }}>
                  <Button type="button" variant="ghost" onClick={() => setModalMode(null)}>
                    Cancel
                  </Button>
                  <Button type="submit" variant="primary" loading={saving}>
                    {saving ? 'Saving…' : modalMode === 'create' ? 'Create Farmer' : 'Save Changes'}
                  </Button>
                </div>
              </form>
            </div>
          </div>
        )}
      </Container>
    </div>
  );
};
