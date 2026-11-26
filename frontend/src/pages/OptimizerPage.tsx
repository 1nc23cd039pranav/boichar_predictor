/**
 * OptimizerPage.tsx - Phase 7: Optuna Multi-Objective Process Optimization + Sensitivity Curves.
 */
import React, { useState, useMemo } from 'react';
import toast from 'react-hot-toast';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, ReferenceLine, Legend } from 'recharts';
import { API_BASE } from '../api/api';
import { useAuth } from '../context/useAuth';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { FormField } from '../components/ui/FormField';
import { Alert } from '../components/ui/Alert';

interface OptimizeResponse {
  solver: string;
  objective: string;
  feedstock_type: string;
  recommended_temperature_c: number;
  recommended_residence_time_min: number;
  recommended_heating_rate_c_min: number;
  expected_yield_pct: number;
  expected_biochar_kg: number;
  stability_index: number;
  estimated_cost_inr: number;
  baseline_comparison: {
    baseline_temp_c: number;
    baseline_yield_pct: number;
    baseline_biochar_kg: number;
    baseline_cost_inr: number;
    yield_delta_pct: number;
    cost_delta_inr: number;
  };
  constraints: string;
  explanation: string;
  trial_history: Array<{ trial: number; score: number; temp_c: number }>;
}

function yieldFraction(temp: number, kiln: string): number {
  const base = kiln === 'retort' ? 0.3 : kiln === 'kontiki' ? 0.26 : 0.22;
  const tempFactor = Math.exp(-0.5 * Math.pow((temp - 500) / 150, 2));
  return base * tempFactor;
}

export const OptimizerPage: React.FC = () => {
  const { token } = useAuth();
  const [feedstock, setFeedstock] = useState('wheat_straw');
  const [feedstockKg, setFeedstockKg] = useState(1000);
  const [temperature, setTemperature] = useState(500);
  const [kiln, setKiln] = useState('retort');
  const [moisture, setMoisture] = useState(15);
  const [objective, setObjective] = useState('balanced');
  const [nTrials, setNTrials] = useState(40);
  const [maxTemp, setMaxTemp] = useState(700);
  const [optLoading, setOptLoading] = useState(false);
  const [optResult, setOptResult] = useState<OptimizeResponse | null>(null);

  const moistureFactor = useMemo(() => Math.max(0.4, 1 - (moisture / 100) * 1.2), [moisture]);
  const biocharKg = useMemo(
    () => feedstockKg * yieldFraction(temperature, kiln) * moistureFactor,
    [feedstockKg, temperature, kiln, moistureFactor]
  );

  const tempCurveData = useMemo(() => {
    return Array.from({ length: 21 }, (_, i) => {
      const t = 300 + i * 20;
      return {
        temp: t,
        retort: feedstockKg * yieldFraction(t, 'retort') * moistureFactor,
        kontiki: feedstockKg * yieldFraction(t, 'kontiki') * moistureFactor,
        batch: feedstockKg * yieldFraction(t, 'batch') * moistureFactor,
      };
    });
  }, [feedstockKg, moistureFactor]);

  const carbonKg = biocharKg * 0.65;
  const co2eSeq = carbonKg * (44 / 12);

  const handleRunOptuna = async () => {
    setOptLoading(true);
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers.Authorization = `Bearer ${token}`;
      const res = await fetch(`${API_BASE}/api/optimize`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          feedstock_type: feedstock,
          feedstock_kg: feedstockKg,
          moisture_pct: moisture,
          kiln_type: kiln,
          objective,
          n_trials: nTrials,
          max_temp_c: maxTemp,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Optimization failed' }));
        throw new Error(err.detail || 'Optimization failed');
      }
      const payload = (await res.json()) as OptimizeResponse;
      setOptResult(payload);
      setTemperature(Math.round(payload.recommended_temperature_c / 10) * 10);
      toast.success(`Optuna completed ${nTrials} trials.`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Optuna optimization failed');
    } finally {
      setOptLoading(false);
    }
  };

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Process Optimization / Phase 7"
          title="Optuna Pyrolysis Optimizer & Scenario Explorer"
          description="Search optimal temperature, residence time, and heating rate via server-side Optuna TPE Bayesian optimization over empirical response models."
        />

        <div style={{ marginBottom: 'var(--sp-6)' }}>
          <Alert variant="simulated" role="note" title="Optimization boundary:">
            Optuna TPE searches bounded software empirical curves rather than physical reactor calibration. Always verify candidate schedules experimentally before production runs.
          </Alert>
        </div>

        <div className="two-col-layout">
          <Card className="stack stack--4">
            <h2 className="card__title">Optuna Solver & Process Controls</h2>
            <div className="calc-form">
              <div className="form-grid-2">
                <FormField id="opt-feedstock-type" label="Feedstock">
                  <select id="opt-feedstock-type" className="field__select" value={feedstock} onChange={(e) => setFeedstock(e.target.value)}>
                    <option value="wheat_straw">Wheat Straw</option>
                    <option value="rice_straw">Rice Straw</option>
                    <option value="maize_stover">Maize Stover</option>
                    <option value="sugarcane_trash">Sugarcane Trash</option>
                    <option value="rice_husk">Rice Husk</option>
                  </select>
                </FormField>
                <FormField id="opt-obj" label="Optimization Objective">
                  <select id="opt-obj" className="field__select" value={objective} onChange={(e) => setObjective(e.target.value)}>
                    <option value="balanced">Balanced (Yield + Stability - Cost)</option>
                    <option value="maximize_yield">Maximize Biochar Yield</option>
                    <option value="maximize_stability">Maximize Carbon Stability</option>
                    <option value="minimize_cost">Minimize Processing Cost</option>
                  </select>
                </FormField>
              </div>

              <div className="form-grid-2">
                <FormField id="opt-trials" label="Optuna Trials">
                  <input id="opt-trials" type="number" className="field__input" min={10} max={120} value={nTrials} onChange={(e) => setNTrials(Number(e.target.value))} />
                </FormField>
                <FormField id="opt-maxt" label="Max Temperature Bound (°C)">
                  <input id="opt-maxt" type="number" className="field__input" min={350} max={800} value={maxTemp} onChange={(e) => setMaxTemp(Number(e.target.value))} />
                </FormField>
              </div>

              <FormField id="opt-feedstock" label={`Dry Feedstock: ${feedstockKg.toLocaleString()} kg`}>
                <input id="opt-feedstock" type="range" className="field__input field__input--range" min="100" max="10000" step="100" value={feedstockKg} onChange={(e) => setFeedstockKg(Number(e.target.value))} />
              </FormField>

              <FormField id="opt-temp" label={`Pyrolysis Temperature Cursor: ${temperature} °C`}>
                <input id="opt-temp" type="range" className="field__input field__input--range" min="300" max="700" step="10" value={temperature} onChange={(e) => setTemperature(Number(e.target.value))} />
              </FormField>

              <FormField id="opt-moisture" label={`Feedstock Moisture: ${moisture}%`}>
                <input id="opt-moisture" type="range" className="field__input field__input--range" min="5" max="60" step="1" value={moisture} onChange={(e) => setMoisture(Number(e.target.value))} />
              </FormField>

              <FormField id="opt-kiln" label="Kiln Configuration">
                <select id="opt-kiln" className="field__select" value={kiln} onChange={(e) => setKiln(e.target.value)}>
                  <option value="retort">Retort Kiln (closed recovery)</option>
                  <option value="kontiki">Kon-Tiki Cone Kiln (flame curtain)</option>
                  <option value="batch">Batch Earth / Drum Pit</option>
                </select>
              </FormField>

              <Button type="button" fullWidth loading={optLoading} onClick={() => void handleRunOptuna()}>
                {optLoading ? `Running ${nTrials} Optuna Trials…` : 'Run Backend Optuna Optimization'}
              </Button>
            </div>

            <div className="optimizer-outputs">
              <div className="optimizer-metric">
                <div className="optimizer-metric__value">{biocharKg.toFixed(1)} kg</div>
                <div className="optimizer-metric__label">Curve Biochar</div>
              </div>
              <div className="optimizer-metric">
                <div className="optimizer-metric__value">{co2eSeq.toFixed(1)} kg</div>
                <div className="optimizer-metric__label">CO₂e Potential</div>
              </div>
              <div className="optimizer-metric">
                <div className="optimizer-metric__value">{(yieldFraction(temperature, kiln) * moistureFactor * 100).toFixed(1)}%</div>
                <div className="optimizer-metric__label">Conversion Ratio</div>
              </div>
            </div>
          </Card>

          <div className="stack stack--4">
            {optResult && (
              <Card className="stack stack--3">
                <div className="split-row">
                  <h3 className="card__title">Optuna Optimal Schedule</h3>
                  <Badge variant="success">{optResult.solver}</Badge>
                </div>
                <dl className="detail-list">
                  <dt>Recommended Temp / Time / Rate</dt>
                  <dd>
                    {optResult.recommended_temperature_c} °C · {optResult.recommended_residence_time_min} min ·{' '}
                    {optResult.recommended_heating_rate_c_min} °C/min
                  </dd>
                  <dt>Expected Yield / Mass</dt>
                  <dd>
                    {optResult.expected_yield_pct}% ({optResult.expected_biochar_kg} kg)
                  </dd>
                  <dt>Stability Index / Est. Processing Cost</dt>
                  <dd>
                    {optResult.stability_index} · ₹{optResult.estimated_cost_inr.toLocaleString()}
                  </dd>
                  <dt>Vs. 500 °C Baseline</dt>
                  <dd>
                    {optResult.baseline_comparison.yield_delta_pct >= 0 ? '+' : ''}
                    {optResult.baseline_comparison.yield_delta_pct}% yield · Cost Δ ₹
                    {optResult.baseline_comparison.cost_delta_inr.toLocaleString()}
                  </dd>
                </dl>
                <p className="text-xs text-secondary">{optResult.explanation}</p>
                <p className="text-xs text-muted">{optResult.constraints}</p>
              </Card>
            )}

            <Card>
              <h3 className="card__title">Simulated Yield vs. Temperature Curve</h3>
              <p className="text-xs text-muted" style={{ marginBottom: 'var(--sp-4)' }}>
                Response across kiln classes at {moisture}% moisture and {feedstockKg.toLocaleString()} kg feedstock.
              </p>
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={tempCurveData} margin={{ top: 16, right: 16, bottom: 20, left: 8 }}>
                  <XAxis dataKey="temp" label={{ value: 'Temperature (°C)', position: 'insideBottom', offset: -10 }} />
                  <YAxis label={{ value: 'Biochar (kg)', angle: -90, position: 'insideLeft' }} />
                  <Tooltip formatter={(value) => `${Number(value ?? 0).toFixed(1)} kg`} labelFormatter={(label) => `${String(label)} °C`} />
                  <Legend verticalAlign="top" height={36} />
                  <ReferenceLine x={temperature} stroke="var(--warn)" strokeDasharray="4 2" label={{ value: `${temperature}°C`, position: 'insideTopRight' }} />
                  <Line type="monotone" dataKey="retort" stroke="#2f6240" strokeWidth={2.5} dot={false} name="Retort" />
                  <Line type="monotone" dataKey="kontiki" stroke="#52a66d" strokeWidth={2.5} dot={false} name="Kon-Tiki" />
                  <Line type="monotone" dataKey="batch" stroke="#8a623c" strokeWidth={2.5} dot={false} name="Batch Pit" />
                </LineChart>
              </ResponsiveContainer>
            </Card>
          </div>
        </div>
      </Container>
    </div>
  );
};
