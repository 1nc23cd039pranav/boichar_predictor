/**
 * BiomassPage.tsx - Literature-based RPR biomass estimation calculator.
 */
import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { API_BASE } from '../api/api';
import { useAuth } from '../context/useAuth';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Alert } from '../components/ui/Alert';
import { FormField } from '../components/ui/FormField';
import { EmptyState } from '../components/ui/EmptyState';

interface BiomassResult {
  crop_type: string;
  field_area_ha: number;
  crop_yield_t_ha: number;
  fresh_biomass_t: number;
  dry_biomass_t: number;
  collectable_dry_t: number;
  moisture_pct: number;
  rpr_used: number;
  energy_content_gj: number | null;
  fresh_biomass_low_t: number;
  fresh_biomass_high_t: number;
  dry_biomass_low_t: number;
  dry_biomass_high_t: number;
  collectable_low_t: number;
  collectable_high_t: number;
  note: string;
}

const CROP_OPTIONS = [
  { value: 'wheat', label: 'Wheat Straw', rpr: '1.3', density: '~70 kg/m³' },
  { value: 'rice', label: 'Rice Straw', rpr: '1.4', density: '~85 kg/m³' },
  { value: 'maize', label: 'Maize Stover', rpr: '1.0', density: '~110 kg/m³' },
  { value: 'sugarcane', label: 'Sugarcane Trash', rpr: '0.3', density: '~150 kg/m³' },
  { value: 'rice_husk', label: 'Rice Husk', rpr: '0.23', density: '~100 kg/m³' },
  { value: 'unknown', label: 'Other / General Residue', rpr: '1.0', density: '~90 kg/m³' },
];

export const BiomassPage: React.FC = () => {
  const { token } = useAuth();
  const [crop, setCrop] = useState('wheat');
  const [area, setArea] = useState('1');
  const [yieldTha, setYieldTha] = useState('');
  const [coverage, setCoverage] = useState('80');
  const [moisture, setMoisture] = useState('');
  const [efficiency, setEfficiency] = useState('70');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<BiomassResult | null>(null);

  const handleCalculate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers.Authorization = `Bearer ${token}`;
      const res = await fetch(`${API_BASE}/api/biomass`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          crop_type: crop,
          field_area_ha: parseFloat(area),
          crop_yield_t_ha: yieldTha ? parseFloat(yieldTha) : undefined,
          residue_coverage_pct: parseFloat(coverage),
          moisture_pct: moisture ? parseFloat(moisture) : undefined,
          collection_efficiency_pct: parseFloat(efficiency),
          include_energy: true,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Calculation failed' }));
        throw new Error(err.detail || 'Calculation failed');
      }
      setResult((await res.json()) as BiomassResult);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Calculation failed');
    } finally {
      setLoading(false);
    }
  };

  const selectedCrop = CROP_OPTIONS.find((c) => c.value === crop);

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Biomass Calculator / 02"
          title="Biomass Estimation"
          description="Software calculation using literature Residue-to-Product Ratios (RPR). All outputs are mathematical estimates, not physical weighbridge measurements."
        />

        <div className="two-col-layout">
          <Card>
            <h2 className="card__title">Field Parameters</h2>
            <form onSubmit={handleCalculate} className="calc-form">
              <div className="field">
                <span className="field__label">Crop Residue Type</span>
                <div className="crop-select-grid" role="radiogroup" aria-label="Crop type">
                  {CROP_OPTIONS.map((c) => (
                    <label
                      key={c.value}
                      className={`crop-select-card ${crop === c.value ? 'crop-select-card--active' : ''}`}
                    >
                      <input
                        type="radio"
                        name="crop"
                        value={c.value}
                        checked={crop === c.value}
                        onChange={() => setCrop(c.value)}
                        className="sr-only"
                      />
                      <span className="crop-select-card__label">{c.label}</span>
                      <span className="crop-select-card__meta">RPR: {c.rpr} · {c.density}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="form-row">
                <FormField id="biomass-area" label="Field Area (hectares)">
                  <input
                    className="field__input"
                    id="biomass-area"
                    type="number"
                    step="0.1"
                    min="0.01"
                    value={area}
                    onChange={(e) => setArea(e.target.value)}
                    required
                  />
                </FormField>
                <FormField id="biomass-yield" label="Crop Yield (t/ha)" hint="Optional — defaults to literature average">
                  <input
                    className="field__input"
                    id="biomass-yield"
                    type="number"
                    step="0.1"
                    min="0.1"
                    value={yieldTha}
                    onChange={(e) => setYieldTha(e.target.value)}
                    placeholder="Regional default"
                  />
                </FormField>
              </div>

              <div className="form-row">
                <FormField id="biomass-coverage" label="Residue Coverage (%)">
                  <input
                    className="field__input"
                    id="biomass-coverage"
                    type="number"
                    step="1"
                    min="0"
                    max="100"
                    value={coverage}
                    onChange={(e) => setCoverage(e.target.value)}
                    required
                  />
                </FormField>
                <FormField id="biomass-moisture" label="Measured Moisture (%)" hint="Optional — enter lab/oven value if known">
                  <input
                    className="field__input"
                    id="biomass-moisture"
                    type="number"
                    step="0.5"
                    min="0"
                    max="95"
                    value={moisture}
                    onChange={(e) => setMoisture(e.target.value)}
                    placeholder="Field-moist default"
                  />
                </FormField>
              </div>

              <FormField id="biomass-efficiency" label={`Collection Efficiency: ${efficiency}%`}>
                <input
                  className="field__input field__input--range"
                  id="biomass-efficiency"
                  type="range"
                  min="20"
                  max="100"
                  step="5"
                  value={efficiency}
                  onChange={(e) => setEfficiency(e.target.value)}
                />
                <div className="range-labels">
                  <span>20%</span>
                  <span>60%</span>
                  <span>100%</span>
                </div>
              </FormField>

              <Button type="submit" fullWidth loading={loading}>
                {loading ? 'Calculating…' : 'Estimate Biomass'}
              </Button>
            </form>
          </Card>

          <div className="results-stack">
            {result ? (
              <>
                <Card variant="highlight" className="stack stack--4">
                  <h3>Estimated Biomass Outputs</h3>
                  <Alert variant="simulated" role="note">
                    {result.note}
                  </Alert>

                  <div className="result-metric">
                    <span className="result-metric__label">Fresh Biomass Estimate</span>
                    <span className="result-metric__value">{result.fresh_biomass_t.toFixed(2)} t</span>
                    <span className="result-metric__range">
                      ±20% RPR range: {result.fresh_biomass_low_t.toFixed(2)}–{result.fresh_biomass_high_t.toFixed(2)} t
                    </span>
                  </div>

                  <div className="result-metric">
                    <span className="result-metric__label">Dry Biomass Estimate</span>
                    <span className="result-metric__value">{result.dry_biomass_t.toFixed(2)} t</span>
                    <span className="result-metric__range">
                      Range: {result.dry_biomass_low_t.toFixed(2)}–{result.dry_biomass_high_t.toFixed(2)} t
                    </span>
                  </div>

                  <div className="result-metric result-metric--primary">
                    <span className="result-metric__label">Collectable Dry Biomass</span>
                    <span className="result-metric__value">{result.collectable_dry_t.toFixed(2)} t</span>
                    <span className="result-metric__range">
                      Range: {result.collectable_low_t.toFixed(2)}–{result.collectable_high_t.toFixed(2)} t
                    </span>
                  </div>

                  {result.energy_content_gj != null && (
                    <div className="result-metric">
                      <span className="result-metric__label">Indicative Gross Energy Content</span>
                      <span className="result-metric__value">{result.energy_content_gj} GJ</span>
                    </div>
                  )}
                </Card>

                <Card variant="subtle">
                  <h4>Calculation Breakdown</h4>
                  <dl className="detail-list">
                    <dt>RPR Used</dt>
                    <dd>{result.rpr_used} (FAO/IPCC reference)</dd>
                    <dt>Moisture Applied</dt>
                    <dd>{result.moisture_pct}%</dd>
                    <dt>Crop Yield Used</dt>
                    <dd>{result.crop_yield_t_ha} t/ha</dd>
                    <dt>Collection Ratio</dt>
                    <dd>
                      {result.dry_biomass_t > 0
                        ? ((result.collectable_dry_t / result.dry_biomass_t) * 100).toFixed(0)
                        : 0}
                      %
                    </dd>
                  </dl>
                </Card>
              </>
            ) : (
              <EmptyState
                icon="⚖️"
                title="Biomass estimate will appear here"
                description={
                  selectedCrop
                    ? `Selected ${selectedCrop.label} (RPR ${selectedCrop.rpr}, bulk density ${selectedCrop.density}). Enter your field parameters to compute dry and collectable biomass.`
                    : 'Enter field area, coverage, and moisture parameters to compute biomass.'
                }
              />
            )}
          </div>
        </div>
      </Container>
    </div>
  );
};
