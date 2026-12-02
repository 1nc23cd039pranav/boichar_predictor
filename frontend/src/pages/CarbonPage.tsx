/**
 * CarbonPage.tsx - Standalone carbon screening calculator (strict TS, accessible).
 */
import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { API_BASE } from '../api/api';
import { useAuth } from '../context/useAuth';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { FormField } from '../components/ui/FormField';
import { Alert } from '../components/ui/Alert';
import { EmptyState } from '../components/ui/EmptyState';

interface CarbonResult {
  burning_co2e_kg: number;
  burning_pm25_g: number;
  burning_bc_g: number;
  burning_ch4_kg: number;
  pyrolysis_process_co2e_kg: number;
  biochar_sequestered_co2e_kg: number;
  net_avoided_co2e_kg: number;
  net_avoided_pm25_g: number;
  net_avoided_bc_g: number;
  carbon_value_inr: number;
  carbon_value_low_inr: number;
  carbon_value_high_inr: number;
  biochar_yield_kg: number;
  biochar_carbon_kg: number;
  note: string;
}

export const CarbonPage: React.FC = () => {
  const { token } = useAuth();
  const [crop, setCrop] = useState('wheat');
  const [biomassKg, setBiomassKg] = useState('1000');
  const [biocharKg, setBiocharKg] = useState('');
  const [biocharFraction, setBiocharFraction] = useState('0.28');
  const [carbonPrice, setCarbonPrice] = useState('1200');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<CarbonResult | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers.Authorization = `Bearer ${token}`;
      const res = await fetch(`${API_BASE}/api/carbon-impact`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          crop_type: crop,
          dry_biomass_kg: parseFloat(biomassKg),
          biochar_yield_kg: biocharKg ? parseFloat(biocharKg) : undefined,
          biochar_yield_fraction: parseFloat(biocharFraction),
          carbon_price_inr_per_tco2e: parseFloat(carbonPrice),
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Calculation failed' }));
        throw new Error(err.detail || 'Calculation failed');
      }
      setResult((await res.json()) as CarbonResult);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Calculation failed');
    } finally {
      setLoading(false);
    }
  };

  const comparisonData = result
    ? [
        { name: 'Open Burning CO₂e', value: result.burning_co2e_kg, color: 'var(--danger)' },
        { name: 'Process Emissions', value: result.pyrolysis_process_co2e_kg, color: 'var(--warn)' },
        { name: 'Stored Biochar CO₂e', value: result.biochar_sequestered_co2e_kg, color: 'var(--accent)' },
        { name: 'Reported Net Balance', value: result.net_avoided_co2e_kg, color: 'var(--info-color)' },
      ]
    : [];

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Carbon Impact / 06"
          title="Carbon Impact Screening"
          description="Compare residue pyrolysis against open burning using documented screening emission factors. Not a certified MRV carbon-credit calculation."
        />

        <div className="two-col-layout">
          <Card>
            <h2 className="card__title">Input Parameters</h2>
            <form onSubmit={handleSubmit} className="calc-form">
              <FormField id="carbon-crop" label="Crop Residue Type">
                <select
                  className="field__select"
                  id="carbon-crop"
                  value={crop}
                  onChange={(e) => setCrop(e.target.value)}
                >
                  <option value="wheat">Wheat</option>
                  <option value="rice">Rice</option>
                  <option value="maize">Maize</option>
                  <option value="sugarcane">Sugarcane</option>
                  <option value="rice_husk">Rice Husk</option>
                  <option value="unknown">Other / Unknown</option>
                </select>
              </FormField>

              <div className="form-row">
                <FormField id="biomass-kg" label="Dry Biomass (kg)">
                  <input
                    className="field__input"
                    id="biomass-kg"
                    type="number"
                    step="10"
                    min="1"
                    value={biomassKg}
                    onChange={(e) => setBiomassKg(e.target.value)}
                    required
                  />
                </FormField>
                <FormField id="biochar-kg" label="Biochar Produced (kg)" hint="Optional override">
                  <input
                    className="field__input"
                    id="biochar-kg"
                    type="number"
                    step="1"
                    min="1"
                    value={biocharKg}
                    onChange={(e) => setBiocharKg(e.target.value)}
                    placeholder={`Default ${(parseFloat(biocharFraction) * 100).toFixed(0)}%`}
                  />
                </FormField>
              </div>

              <FormField
                id="fraction"
                label={`Assumed Biochar Yield Fraction: ${(parseFloat(biocharFraction) * 100).toFixed(0)}%`}
              >
                <input
                  className="field__input field__input--range"
                  id="fraction"
                  type="range"
                  min="0.1"
                  max="0.5"
                  step="0.01"
                  value={biocharFraction}
                  onChange={(e) => setBiocharFraction(e.target.value)}
                  disabled={Boolean(biocharKg)}
                />
                <div className="range-labels">
                  <span>10%</span>
                  <span>30%</span>
                  <span>50%</span>
                </div>
              </FormField>

              <FormField id="carbon-price" label="Indicative Carbon Price (₹/tCO₂e)">
                <input
                  className="field__input"
                  id="carbon-price"
                  type="number"
                  step="100"
                  min="1"
                  value={carbonPrice}
                  onChange={(e) => setCarbonPrice(e.target.value)}
                />
              </FormField>

              <Button type="submit" fullWidth loading={loading}>
                {loading ? 'Calculating…' : 'Calculate Carbon Screening'}
              </Button>
            </form>
          </Card>

          <div className="results-stack">
            {result ? (
              <>
                <div className="carbon-banner">
                  <div className="carbon-banner__label">Net Mitigation Potential vs. Open Burning</div>
                  <div className="carbon-banner__value">{result.net_avoided_co2e_kg.toFixed(1)} kg CO₂e</div>
                  <div className="carbon-banner__sub">
                    Stored in biochar: {result.biochar_sequestered_co2e_kg.toFixed(1)} kg CO₂e · Indicative value: ₹
                    {result.carbon_value_inr.toLocaleString()} (₹{result.carbon_value_low_inr.toLocaleString()} – ₹
                    {result.carbon_value_high_inr.toLocaleString()})
                  </div>
                </div>

                <Card>
                  <h3 className="card__title">Scenario Comparison (kg CO₂e)</h3>
                  <ResponsiveContainer width="100%" height={240}>
                    <BarChart data={comparisonData}>
                      <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                      <YAxis tickFormatter={(v) => `${Number(v)}`} />
                      <Tooltip formatter={(value) => `${Number(value ?? 0).toFixed(1)} kg CO₂e`} />
                      <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                        {comparisonData.map((entry, i) => (
                          <Cell key={i} fill={entry.color} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </Card>

                <Card variant="subtle" className="stack stack--3">
                  <h4>Pollutant Avoidance & Details</h4>
                  <dl className="detail-list">
                    <dt>PM2.5 Avoided (Screening)</dt>
                    <dd>{result.net_avoided_pm25_g.toFixed(0)} g</dd>
                    <dt>Black Carbon Avoided</dt>
                    <dd>{result.net_avoided_bc_g.toFixed(1)} g</dd>
                    <dt>Burning Methane Baseline</dt>
                    <dd>{result.burning_ch4_kg.toFixed(3)} kg</dd>
                    <dt>Estimated Biochar Carbon</dt>
                    <dd>{result.biochar_carbon_kg.toFixed(2)} kg C</dd>
                    <dt>Biochar Mass Basis</dt>
                    <dd>{result.biochar_yield_kg.toFixed(1)} kg</dd>
                  </dl>
                  <Alert variant="simulated" role="note">
                    {result.note}
                  </Alert>
                </Card>
              </>
            ) : (
              <EmptyState
                icon="🌍"
                title="Carbon screening metrics will appear here"
                description="Enter feedstock dry mass and yield assumptions to compare open burning versus pyrolysis carbon storage."
              />
            )}
          </div>
        </div>
      </Container>
    </div>
  );
};
