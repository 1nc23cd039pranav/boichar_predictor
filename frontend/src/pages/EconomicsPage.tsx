/**
 * EconomicsPage.tsx - Techno-economic screening analysis (strict TS, zero `any`).
 */
import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { API_BASE } from '../api/api';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { FormField } from '../components/ui/FormField';
import { Alert } from '../components/ui/Alert';
import { EmptyState } from '../components/ui/EmptyState';

interface EconScenario {
  name: string;
  revenue_inr: number;
  cost_inr: number;
  net_profit_inr: number;
  roi_pct: number;
  payback_years: number | null;
}

interface EconResult {
  capital_cost_inr: number;
  annual_capital_charge_inr: number;
  labor_cost_inr: number;
  transport_cost_inr: number;
  feedstock_collection_cost_inr: number;
  processing_cost_inr?: number;
  energy_cost_inr?: number;
  packaging_cost_inr?: number;
  total_cost_per_batch_inr: number;
  total_cost_per_tonne_biochar_inr: number;
  break_even_price_inr_per_kg?: number;
  biochar_revenue_inr: number;
  carbon_credit_revenue_inr: number;
  syngas_value_inr: number;
  total_revenue_per_batch_inr: number;
  net_profit_per_batch_inr: number;
  net_profit_per_tonne_biochar_inr: number;
  annual_net_profit_inr: number;
  payback_years: number | null;
  roi_pct: number;
  carbon_sequestered_tco2e: number;
  revenue_low_inr: number;
  revenue_high_inr: number;
  profit_low_inr: number;
  profit_high_inr: number;
  scenarios?: EconScenario[];
  note: string;
}

const KILNS = [
  { value: 'retort', label: 'Retort', desc: '₹80,000 capital · 10 yr' },
  { value: 'kontiki', label: 'Kon-Tiki', desc: '₹25,000 capital · 5 yr' },
  { value: 'batch', label: 'Batch Pit', desc: '₹15,000 capital · 3 yr' },
];

export const EconomicsPage: React.FC = () => {
  const [biocharKg, setBiocharKg] = useState('50');
  const [feedstockKg, setFeedstockKg] = useState('200');
  const [kilnType, setKilnType] = useState('retort');
  const [transportKm, setTransportKm] = useState('10');
  const [biocharPrice, setBiocharPrice] = useState('15000');
  const [carbonPrice, setCarbonPrice] = useState('1200');
  const [batches, setBatches] = useState('12');
  const [includeCarbon, setIncludeCarbon] = useState(true);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<EconResult | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/economics`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          biochar_yield_kg: parseFloat(biocharKg),
          feedstock_dry_kg: parseFloat(feedstockKg),
          kiln_type: kilnType,
          transport_km: parseFloat(transportKm),
          biochar_price_inr_per_tonne: parseFloat(biocharPrice),
          carbon_price_inr_per_tco2e: parseFloat(carbonPrice),
          batches_per_year: parseInt(batches, 10),
          include_carbon_credits: includeCarbon,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Calculation failed' }));
        throw new Error(err.detail || 'Calculation failed');
      }
      setResult((await res.json()) as EconResult);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Calculation failed');
    } finally {
      setLoading(false);
    }
  };

  const chartData = result
    ? [
        { name: 'Annualized CapEx', value: result.annual_capital_charge_inr, type: 'cost' },
        { name: 'Labor', value: result.labor_cost_inr, type: 'cost' },
        { name: 'Transport', value: result.transport_cost_inr, type: 'cost' },
        { name: 'Collection', value: result.feedstock_collection_cost_inr, type: 'cost' },
        { name: 'Biochar Sales', value: result.biochar_revenue_inr, type: 'revenue' },
        { name: 'Carbon Screening', value: result.carbon_credit_revenue_inr, type: 'revenue' },
      ]
    : [];

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Economic Analysis / 05"
          title="Economic Feasibility"
          description="Techno-economic screening model based on configurable cost benchmarks (INR). All results are financial estimates, not commercial quotes."
        />

        <div className="two-col-layout">
          <Card>
            <h2 className="card__title">Input Assumptions</h2>
            <form onSubmit={handleSubmit} className="calc-form">
              <div className="form-row">
                <FormField id="econ-biochar" label="Biochar Yield (kg/batch)">
                  <input
                    className="field__input"
                    id="econ-biochar"
                    type="number"
                    step="1"
                    min="1"
                    value={biocharKg}
                    onChange={(e) => setBiocharKg(e.target.value)}
                    required
                  />
                </FormField>
                <FormField id="econ-feedstock" label="Dry Feedstock (kg/batch)">
                  <input
                    className="field__input"
                    id="econ-feedstock"
                    type="number"
                    step="1"
                    min="1"
                    value={feedstockKg}
                    onChange={(e) => setFeedstockKg(e.target.value)}
                    required
                  />
                </FormField>
              </div>

              <div className="field">
                <span className="field__label">Kiln System</span>
                <div className="kiln-cards" role="radiogroup" aria-label="Kiln type">
                  {KILNS.map((k) => (
                    <label
                      key={k.value}
                      className={`role-card ${kilnType === k.value ? 'role-card--active' : ''}`}
                    >
                      <input
                        type="radio"
                        name="kiln"
                        value={k.value}
                        checked={kilnType === k.value}
                        onChange={() => setKilnType(k.value)}
                        className="sr-only"
                      />
                      <span className="role-card__label">{k.label}</span>
                      <span className="role-card__desc">{k.desc}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="form-row">
                <FormField id="econ-transport" label="Transport Distance (km)">
                  <input
                    className="field__input"
                    id="econ-transport"
                    type="number"
                    step="1"
                    min="0"
                    value={transportKm}
                    onChange={(e) => setTransportKm(e.target.value)}
                  />
                </FormField>
                <FormField id="econ-batches" label="Batches per Year">
                  <input
                    className="field__input"
                    id="econ-batches"
                    type="number"
                    step="1"
                    min="1"
                    max="365"
                    value={batches}
                    onChange={(e) => setBatches(e.target.value)}
                  />
                </FormField>
              </div>

              <div className="form-row">
                <FormField id="econ-bc-price" label="Biochar Market Price (₹/tonne)">
                  <input
                    className="field__input"
                    id="econ-bc-price"
                    type="number"
                    step="500"
                    min="1000"
                    value={biocharPrice}
                    onChange={(e) => setBiocharPrice(e.target.value)}
                  />
                </FormField>
                <FormField id="econ-c-price" label="Carbon Price Assumption (₹/tCO₂e)">
                  <input
                    className="field__input"
                    id="econ-c-price"
                    type="number"
                    step="100"
                    min="0"
                    value={carbonPrice}
                    onChange={(e) => setCarbonPrice(e.target.value)}
                  />
                </FormField>
              </div>

              <label className="toggle-label">
                <input
                  type="checkbox"
                  checked={includeCarbon}
                  onChange={(e) => setIncludeCarbon(e.target.checked)}
                />
                <span>Include non-certified carbon credit screening revenue</span>
              </label>

              <Button type="submit" fullWidth loading={loading}>
                {loading ? 'Calculating…' : 'Run Economic Screening'}
              </Button>
            </form>
          </Card>

          <div className="results-stack">
            {result ? (
              <>
                <div
                  className={`profit-banner ${
                    result.net_profit_per_batch_inr < 0 ? 'profit-banner--negative' : ''
                  }`}
                >
                  <div className="profit-banner__label">Estimated Net Margin per Batch</div>
                  <div className="profit-banner__value">
                    ₹{result.net_profit_per_batch_inr.toLocaleString()}
                  </div>
                  <div className="profit-banner__sub">
                    Annualized: ₹{result.annual_net_profit_inr.toLocaleString()} · Estimated ROI: {result.roi_pct}%
                  </div>
                  {result.payback_years != null && (
                    <div className="profit-banner__sub">Indicative Payback: {result.payback_years} years</div>
                  )}
                </div>

                <Card>
                  <h3 className="card__title">Cost vs. Revenue Components</h3>
                  <ResponsiveContainer width="100%" height={270}>
                    <BarChart data={chartData} layout="vertical" margin={{ left: 10, right: 16 }}>
                      <XAxis type="number" tickFormatter={(v) => `₹${(Number(v) / 1000).toFixed(0)}k`} />
                      <YAxis type="category" dataKey="name" width={125} tick={{ fontSize: 12 }} />
                      <Tooltip formatter={(value) => `₹${Number(value ?? 0).toLocaleString()}`} />
                      <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                        {chartData.map((entry, i) => (
                          <Cell key={i} fill={entry.type === 'revenue' ? 'var(--accent)' : 'var(--danger)'} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </Card>

                <Card variant="subtle" className="stack stack--3">
                  <h4>Financial Breakdown</h4>
                  <dl className="detail-list">
                    <dt>Total Cost / Batch</dt>
                    <dd>₹{result.total_cost_per_batch_inr.toLocaleString()}</dd>
                    <dt>Total Revenue / Batch</dt>
                    <dd>₹{result.total_revenue_per_batch_inr.toLocaleString()}</dd>
                    <dt>Cost / Tonne Biochar</dt>
                    <dd>₹{result.total_cost_per_tonne_biochar_inr.toLocaleString()}</dd>
                    {result.break_even_price_inr_per_kg != null && (
                      <>
                        <dt>Break-Even Biochar Price</dt>
                        <dd>₹{result.break_even_price_inr_per_kg.toFixed(2)} / kg</dd>
                      </>
                    )}
                    <dt>Processing / Energy / Packaging</dt>
                    <dd>
                      ₹{(result.processing_cost_inr ?? 0).toLocaleString()} + ₹{(result.energy_cost_inr ?? 0).toLocaleString()} + ₹{(result.packaging_cost_inr ?? 0).toLocaleString()}
                    </dd>
                    <dt>Margin / Tonne Biochar</dt>
                    <dd>₹{result.net_profit_per_tonne_biochar_inr.toLocaleString()}</dd>
                    <dt>Carbon Sequestered</dt>
                    <dd>{result.carbon_sequestered_tco2e.toFixed(3)} tCO₂e/batch</dd>
                    <dt>±25% Price Sensitivity Revenue</dt>
                    <dd>
                      ₹{result.revenue_low_inr.toLocaleString()} – ₹{result.revenue_high_inr.toLocaleString()}
                    </dd>
                  </dl>
                  {result.scenarios && result.scenarios.length > 0 && (
                    <div className="table-wrap">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>Scenario</th>
                            <th>Revenue</th>
                            <th>Cost</th>
                            <th>Net Profit</th>
                            <th>ROI</th>
                            <th>Payback</th>
                          </tr>
                        </thead>
                        <tbody>
                          {result.scenarios.map((s) => (
                            <tr key={s.name} className={s.name === 'Expected' ? 'scenario-best' : undefined}>
                              <td>{s.name}</td>
                              <td>₹{s.revenue_inr.toLocaleString()}</td>
                              <td>₹{s.cost_inr.toLocaleString()}</td>
                              <td>₹{s.net_profit_inr.toLocaleString()}</td>
                              <td>{s.roi_pct}%</td>
                              <td>{s.payback_years != null ? `${s.payback_years} yr` : '—'}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                  <Alert variant="simulated" role="note">
                    {result.note}
                  </Alert>
                </Card>
              </>
            ) : (
              <EmptyState
                icon="💰"
                title="Economic breakdown will appear here"
                description="Configure batch yield, kiln system, transport distance, and market price assumptions on the left."
              />
            )}
          </div>
        </div>
      </Container>
    </div>
  );
};
