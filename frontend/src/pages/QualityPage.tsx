/**
 * QualityPage.tsx - Phase 8: Biochar Quality Estimation & Manual Lab Property Ledger.
 */
import React, { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { API_BASE } from '../api/api';
import { useAuth } from '../context/useAuth';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Alert } from '../components/ui/Alert';
import { FormField } from '../components/ui/FormField';

interface QualityProps {
  ph: number;
  ec_ds_m: number;
  ash_pct: number;
  fixed_carbon_pct: number;
  total_carbon_pct: number;
  nitrogen_pct: number;
  phosphorus_pct: number;
  potassium_pct: number;
  surface_area_m2_g: number;
}

interface QualityEstimateResponse {
  feedstock_type: string;
  temperature_c: number;
  source_type: string;
  model_version: string;
  properties: QualityProps;
  disclaimer: string;
}

interface QualityRecord {
  id: number;
  feedstock_type: string;
  temperature_c: number;
  source_type: string;
  ph: number | null;
  ash_pct: number | null;
  fixed_carbon_pct: number | null;
  total_carbon_pct: number | null;
  surface_area_m2_g: number | null;
  notes: string | null;
  created_at: string;
}

export const QualityPage: React.FC = () => {
  const { token } = useAuth();
  const [feedstock, setFeedstock] = useState('wheat_straw');
  const [temp, setTemp] = useState('500');
  const [est, setEst] = useState<QualityEstimateResponse | null>(null);
  const [estLoading, setEstLoading] = useState(false);

  // Manual lab form
  const [labPh, setLabPh] = useState('8.6');
  const [labAsh, setLabAsh] = useState('12.4');
  const [labFc, setLabFc] = useState('64.2');
  const [labTc, setLabTc] = useState('72.0');
  const [labSsa, setLabSsa] = useState('165');
  const [labNotes, setLabNotes] = useState('');
  const [labSaving, setLabSaving] = useState(false);
  const [records, setRecords] = useState<QualityRecord[]>([]);

  const loadRecords = async () => {
    try {
      const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
      const res = await fetch(`${API_BASE}/api/quality`, { cache: 'no-store', headers });
      if (res.ok) setRecords((await res.json()) as QualityRecord[]);
    } catch {
      // ignore offline
    }
  };

  useEffect(() => {
    let active = true;
    const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
    fetch(`${API_BASE}/api/quality`, { cache: 'no-store', headers })
      .then((res) => (res.ok ? (res.json() as Promise<QualityRecord[]>) : []))
      .then((rows) => {
        if (active && Array.isArray(rows)) setRecords(rows);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [token]);

  const handleEstimate = async (e: React.FormEvent) => {
    e.preventDefault();
    setEstLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/quality/estimate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ feedstock_type: feedstock, temperature_c: parseFloat(temp) }),
      });
      if (!res.ok) throw new Error('Quality screening failed');
      setEst((await res.json()) as QualityEstimateResponse);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Screening failed');
    } finally {
      setEstLoading(false);
    }
  };

  const handleSaveLab = async (e: React.FormEvent) => {
    e.preventDefault();
    setLabSaving(true);
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers.Authorization = `Bearer ${token}`;
      const res = await fetch(`${API_BASE}/api/quality/lab`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          feedstock_type: feedstock,
          temperature_c: parseFloat(temp),
          ph: labPh ? parseFloat(labPh) : null,
          ash_pct: labAsh ? parseFloat(labAsh) : null,
          fixed_carbon_pct: labFc ? parseFloat(labFc) : null,
          total_carbon_pct: labTc ? parseFloat(labTc) : null,
          surface_area_m2_g: labSsa ? parseFloat(labSsa) : null,
          notes: labNotes || null,
        }),
      });
      if (!res.ok) throw new Error('Failed to store lab sample');
      toast.success('Laboratory measurement recorded.');
      setLabNotes('');
      void loadRecords();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Save failed');
    } finally {
      setLabSaving(false);
    }
  };

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Characterization / Phase 8"
          title="Biochar Quality Assessment & Lab Ledger"
          description="Separate literature-range physicochemical screening estimates from user-supplied laboratory measurements."
        />

        <div className="two-col-layout">
          <Card className="stack stack--4">
            <h2 className="card__title">1. Literature Property Screening</h2>
            <form onSubmit={handleEstimate} className="calc-form">
              <div className="form-grid-2">
                <FormField id="q-fs" label="Feedstock Type">
                  <select id="q-fs" className="field__select" value={feedstock} onChange={(e) => setFeedstock(e.target.value)}>
                    <option value="wheat_straw">Wheat Straw</option>
                    <option value="rice_straw">Rice Straw</option>
                    <option value="maize_stover">Maize Stover</option>
                    <option value="sugarcane_trash">Sugarcane Trash</option>
                    <option value="rice_husk">Rice Husk</option>
                    <option value="other_residue">Other Residue</option>
                  </select>
                </FormField>
                <FormField id="q-temp" label="Pyrolysis Temp (°C)">
                  <input id="q-temp" type="number" className="field__input" min="300" max="800" value={temp} onChange={(e) => setTemp(e.target.value)} />
                </FormField>
              </div>
              <Button type="submit" loading={estLoading} fullWidth>
                {estLoading ? 'Estimating…' : 'Estimate Screening Properties'}
              </Button>
            </form>

            {est && (
              <div className="stack stack--3">
                <div className="split-row">
                  <strong>Screening Result</strong>
                  <Badge variant="warning">{est.source_type}</Badge>
                </div>
                <dl className="detail-list">
                  <dt>Estimated pH / EC</dt>
                  <dd>pH {est.properties.ph} · {est.properties.ec_ds_m} dS/m</dd>
                  <dt>Ash / Fixed Carbon / Total C</dt>
                  <dd>{est.properties.ash_pct}% Ash · {est.properties.fixed_carbon_pct}% FC · {est.properties.total_carbon_pct}% C</dd>
                  <dt>N / P / K Nutrient Content</dt>
                  <dd>{est.properties.nitrogen_pct}% N · {est.properties.phosphorus_pct}% P · {est.properties.potassium_pct}% K</dd>
                  <dt>BET Surface Area Proxy</dt>
                  <dd>{est.properties.surface_area_m2_g} m²/g</dd>
                </dl>
                <Alert variant="simulated" role="note">{est.disclaimer}</Alert>
              </div>
            )}
          </Card>

          <Card className="stack stack--4">
            <h2 className="card__title">2. Record Laboratory Assay</h2>
            <p className="text-sm text-secondary">
              Store verified proximate/ultimate assay values (tagged explicitly as <code>laboratory_measured</code>).
            </p>
            <form onSubmit={handleSaveLab} className="calc-form">
              <div className="form-grid-3">
                <FormField id="lab-ph" label="Lab pH">
                  <input id="lab-ph" type="number" step="0.1" className="field__input" value={labPh} onChange={(e) => setLabPh(e.target.value)} />
                </FormField>
                <FormField id="lab-ash" label="Ash (%)">
                  <input id="lab-ash" type="number" step="0.1" className="field__input" value={labAsh} onChange={(e) => setLabAsh(e.target.value)} />
                </FormField>
                <FormField id="lab-fc" label="Fixed C (%)">
                  <input id="lab-fc" type="number" step="0.1" className="field__input" value={labFc} onChange={(e) => setLabFc(e.target.value)} />
                </FormField>
              </div>
              <div className="form-grid-2">
                <FormField id="lab-tc" label="Total C (%)">
                  <input id="lab-tc" type="number" step="0.1" className="field__input" value={labTc} onChange={(e) => setLabTc(e.target.value)} />
                </FormField>
                <FormField id="lab-ssa" label="BET Area (m²/g)">
                  <input id="lab-ssa" type="number" step="1" className="field__input" value={labSsa} onChange={(e) => setLabSsa(e.target.value)} />
                </FormField>
              </div>
              <FormField id="lab-notes" label="Sample Notes / Method Reference">
                <input id="lab-notes" type="text" className="field__input" placeholder="e.g. ASTM D1762-84 proximate analysis" value={labNotes} onChange={(e) => setLabNotes(e.target.value)} />
              </FormField>
              <Button type="submit" variant="outline" loading={labSaving} fullWidth>
                {labSaving ? 'Saving…' : 'Save Laboratory Assay'}
              </Button>
            </form>
          </Card>
        </div>

        <Card style={{ marginTop: 'var(--sp-8)' }}>
          <h3 className="card__title" style={{ marginBottom: 'var(--sp-3)' }}>Quality Assessment Records</h3>
          {records.length === 0 ? (
            <p className="text-sm text-muted">No laboratory quality records logged yet.</p>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Feedstock</th>
                    <th>Temp</th>
                    <th>Source Tag</th>
                    <th>pH</th>
                    <th>Ash %</th>
                    <th>Fixed C %</th>
                    <th>Total C %</th>
                    <th>BET (m²/g)</th>
                  </tr>
                </thead>
                <tbody>
                  {records.map((r) => (
                    <tr key={r.id}>
                      <td>#{r.id}</td>
                      <td>{r.feedstock_type}</td>
                      <td>{r.temperature_c} °C</td>
                      <td>
                        <Badge variant={r.source_type === 'laboratory_measured' ? 'success' : 'warning'}>
                          {r.source_type}
                        </Badge>
                      </td>
                      <td>{r.ph ?? '—'}</td>
                      <td>{r.ash_pct ?? '—'}</td>
                      <td>{r.fixed_carbon_pct ?? '—'}</td>
                      <td>{r.total_carbon_pct ?? '—'}</td>
                      <td>{r.surface_area_m2_g ?? '—'}</td>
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
