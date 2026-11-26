/**
 * YieldPredictorPage.tsx - Phase 5: Feedstock & Process Biochar Yield Predictor + Feature Attribution.
 */
import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { API_BASE } from '../api/api';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Alert } from '../components/ui/Alert';
import { EmptyState } from '../components/ui/EmptyState';
import { FormField } from '../components/ui/FormField';

interface Attribution {
  feature: string;
  value: number;
  impact_pct: number;
}

interface YieldPredictResponse {
  feedstock_type: string;
  source_type: string;
  model_used: string;
  lab_ml_ready: boolean;
  predicted_yield_pct: number;
  estimated_biochar_kg: number;
  yield_low_kg: number;
  yield_high_kg: number;
  uncertainty_note: string;
  feature_attributions: Attribution[];
  warnings: string[];
}

export const YieldPredictorPage: React.FC = () => {
  const [feedstock, setFeedstock] = useState('wheat_straw');
  const [dryMass, setDryMass] = useState('1000');
  const [moisture, setMoisture] = useState('15');
  const [temp, setTemp] = useState('500');
  const [resTime, setResTime] = useState('60');
  const [rate, setRate] = useState('10');
  const [ashPct, setAshPct] = useState('');
  const [fixedC, setFixedC] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<YieldPredictResponse | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/predict-biochar`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          feedstock_type: feedstock,
          dry_mass_kg: parseFloat(dryMass),
          moisture_pct: parseFloat(moisture),
          temperature_c: parseFloat(temp),
          residence_time_min: parseFloat(resTime),
          heating_rate_c_min: parseFloat(rate),
          ash_pct: ashPct ? parseFloat(ashPct) : null,
          fixed_carbon_pct: fixedC ? parseFloat(fixedC) : null,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Prediction failed' }));
        throw new Error(err.detail || 'Prediction failed');
      }
      setResult((await res.json()) as YieldPredictResponse);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Prediction failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Predictive Modeling / Phase 5"
          title="Biochar Yield Predictor & Feature Explainability"
          description="Predict conversion percentage and biochar output mass from feedstock composition and pyrolysis parameters."
        />

        <div className="two-col-layout">
          <Card className="stack stack--4">
            <form onSubmit={handleSubmit} className="calc-form">
              <div className="form-grid-2">
                <FormField id="yp-fs" label="Feedstock Residue">
                  <select id="yp-fs" className="field__select" value={feedstock} onChange={(e) => setFeedstock(e.target.value)}>
                    <option value="wheat_straw">Wheat Straw</option>
                    <option value="rice_straw">Rice Straw</option>
                    <option value="maize_stover">Maize Stover</option>
                    <option value="sugarcane_trash">Sugarcane Trash</option>
                    <option value="rice_husk">Rice Husk</option>
                    <option value="other_residue">Other Agricultural Residue</option>
                  </select>
                </FormField>
                <FormField id="yp-mass" label="Dry Mass Input (kg)">
                  <input id="yp-mass" type="number" className="field__input" min="1" value={dryMass} onChange={(e) => setDryMass(e.target.value)} />
                </FormField>
              </div>

              <div className="form-grid-2">
                <FormField id="yp-temp" label="Pyrolysis Temp (°C)">
                  <input id="yp-temp" type="number" className="field__input" min="250" max="900" value={temp} onChange={(e) => setTemp(e.target.value)} />
                </FormField>
                <FormField id="yp-mc" label="Moisture (%)">
                  <input id="yp-mc" type="number" className="field__input" min="0" max="85" step="0.5" value={moisture} onChange={(e) => setMoisture(e.target.value)} />
                </FormField>
              </div>

              <div className="form-grid-2">
                <FormField id="yp-time" label="Residence Time (min)">
                  <input id="yp-time" type="number" className="field__input" min="5" max="360" value={resTime} onChange={(e) => setResTime(e.target.value)} />
                </FormField>
                <FormField id="yp-rate" label="Heating Rate (°C/min)">
                  <input id="yp-rate" type="number" className="field__input" min="1" max="100" value={rate} onChange={(e) => setRate(e.target.value)} />
                </FormField>
              </div>

              <div className="form-grid-2">
                <FormField id="yp-ash" label="Optional Lab Ash (%)">
                  <input id="yp-ash" type="number" className="field__input" placeholder="Default profile" min="0" max="50" step="0.1" value={ashPct} onChange={(e) => setAshPct(e.target.value)} />
                </FormField>
                <FormField id="yp-fc" label="Optional Fixed Carbon (%)">
                  <input id="yp-fc" type="number" className="field__input" placeholder="Default profile" min="5" max="60" step="0.1" value={fixedC} onChange={(e) => setFixedC(e.target.value)} />
                </FormField>
              </div>

              <Button type="submit" fullWidth loading={loading}>
                {loading ? 'Predicting…' : 'Predict Biochar Yield'}
              </Button>
            </form>
          </Card>

          <div className="results-stack">
            {result ? (
              <div className="stack stack--4">
                <Card className="stack stack--4">
                  <div className="split-row">
                    <div>
                      <span className="text-xs text-muted">Predicted Biochar Yield</span>
                      <h2 style={{ fontSize: 'var(--text-3xl)' }}>
                        {result.estimated_biochar_kg.toFixed(1)} kg ({result.predicted_yield_pct.toFixed(1)}%)
                      </h2>
                      <p className="text-sm text-secondary">
                        Screening interval: {result.yield_low_kg.toFixed(1)} – {result.yield_high_kg.toFixed(1)} kg
                      </p>
                    </div>
                    <Badge variant={result.lab_ml_ready ? 'success' : 'warning'}>
                      {result.source_type === 'ml_predicted' ? 'ML Predicted (Lab Model)' : 'Mathematical Baseline'}
                    </Badge>
                  </div>

                  {result.warnings.length > 0 && (
                    <Alert variant="warning" title="Operating Domain Warning">
                      {result.warnings.join(' ')}
                    </Alert>
                  )}

                  <div className="stack stack--2">
                    <h3 className="card__title">Local Feature Impact Around 500 °C / 60 min Baseline</h3>
                    {result.feature_attributions.map((attr) => (
                      <div key={attr.feature} className="shap-bar-row">
                        <span className="text-sm">{attr.feature} ({attr.value})</span>
                        <div className="shap-bar-track">
                          <div
                            className={`shap-bar-fill ${attr.impact_pct < 0 ? 'shap-bar-fill--neg' : ''}`}
                            style={{ width: `${Math.min(100, Math.max(4, Math.abs(attr.impact_pct) * 8))}%` }}
                          />
                        </div>
                        <span className="text-sm">
                          {attr.impact_pct >= 0 ? `+${attr.impact_pct.toFixed(2)}%` : `${attr.impact_pct.toFixed(2)}%`}
                        </span>
                      </div>
                    ))}
                  </div>

                  <p className="text-xs text-muted">
                    Model: {result.model_used} · {result.uncertainty_note}
                  </p>
                </Card>
              </div>
            ) : (
              <EmptyState
                icon="🧪"
                title="Yield forecast appears here"
                description="Adjust feedstock parameters on the left to inspect predicted char mass and per-feature contribution bars."
              />
            )}
          </div>
        </div>
      </Container>
    </div>
  );
};
