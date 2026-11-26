/**
 * SimulatorPage.tsx - Phase 6: Virtual Pyrolysis Scenario Simulator.
 */
import React, { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { API_BASE } from '../api/api';
import { useAuth } from '../context/useAuth';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Alert } from '../components/ui/Alert';
import { EmptyState } from '../components/ui/EmptyState';
import { FormField } from '../components/ui/FormField';

interface ScenarioRow {
  label: string;
  tag: string;
  temperature_c: number;
  biochar_yield_pct: number;
  biochar_output_kg: number;
  estimated_fixed_c_pct: number;
  potential_co2e_kg: number;
}

interface SweepPoint {
  temperature_c: number;
  yield_pct: number;
  fixed_c_pct: number;
}

interface SimResponse {
  simulation_label: string;
  feedstock_type: string;
  user_result: ScenarioRow;
  scenarios: ScenarioRow[];
  temperature_sweep: SweepPoint[];
  saved_id: number | null;
}

interface SavedSim {
  id: number;
  name: string;
  feedstock_type: string;
  feedstock_kg: number;
  temperature_c: number;
  kiln_type: string;
  predicted_yield_pct: number;
  predicted_biochar_kg: number;
  created_at: string;
}

export const SimulatorPage: React.FC = () => {
  const { token } = useAuth();
  const [name, setName] = useState('Baseline Retort Scenario');
  const [feedstock, setFeedstock] = useState('wheat_straw');
  const [feedstockKg, setFeedstockKg] = useState('1000');
  const [moisturePct, setMoisturePct] = useState('15');
  const [temp, setTemp] = useState('500');
  const [resTime, setResTime] = useState('60');
  const [rate, setRate] = useState('10');
  const [kiln, setKiln] = useState('retort');
  const [saveScenario, setSaveScenario] = useState(true);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<SimResponse | null>(null);
  const [savedList, setSavedList] = useState<SavedSim[]>([]);

  const loadSaved = async () => {
    try {
      const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
      const res = await fetch(`${API_BASE}/api/simulations`, { headers });
      if (res.ok) setSavedList((await res.json()) as SavedSim[]);
    } catch {
      // ignore initial offline load
    }
  };

  useEffect(() => {
    let active = true;
    const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
    fetch(`${API_BASE}/api/simulations`, { headers })
      .then((res) => (res.ok ? (res.json() as Promise<SavedSim[]>) : []))
      .then((rows) => {
        if (active && Array.isArray(rows)) setSavedList(rows);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [token]);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers.Authorization = `Bearer ${token}`;
      const res = await fetch(`${API_BASE}/api/simulate`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          name,
          feedstock_type: feedstock,
          feedstock_kg: parseFloat(feedstockKg),
          moisture_pct: parseFloat(moisturePct),
          temperature_c: parseFloat(temp),
          residence_time_min: parseFloat(resTime),
          heating_rate_c_min: parseFloat(rate),
          kiln_type: kiln,
          save_scenario: saveScenario,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Simulation failed' }));
        throw new Error(err.detail || 'Simulation failed');
      }
      const data = (await res.json()) as SimResponse;
      setResult(data);
      if (data.saved_id != null) {
        toast.success('Simulation scenario saved.');
        void loadSaved();
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Simulation failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Pyrolysis Modeling / Phase 6"
          title="Virtual Pyrolysis Simulator"
          description="Compare low (350 °C), medium (500 °C), high (650 °C), and custom process scenarios without physical hardware."
        />

        <div style={{ marginBottom: 'var(--sp-6)' }}>
          <Alert variant="simulated" role="note" title="Software Simulation Notice:">
            All outputs reflect software pyrolysis response curves for comparative education and scenario planning — not a physical reactor digital twin.
          </Alert>
        </div>

        <div className="two-col-layout">
          <Card className="stack stack--4">
            <form onSubmit={handleRun} className="calc-form">
              <FormField id="sim-name" label="Scenario Label">
                <input id="sim-name" type="text" className="field__input" value={name} onChange={(e) => setName(e.target.value)} required />
              </FormField>

              <div className="form-grid-2">
                <FormField id="sim-fs" label="Feedstock">
                  <select id="sim-fs" className="field__select" value={feedstock} onChange={(e) => setFeedstock(e.target.value)}>
                    <option value="wheat_straw">Wheat Straw</option>
                    <option value="rice_straw">Rice Straw</option>
                    <option value="maize_stover">Maize Stover</option>
                    <option value="sugarcane_trash">Sugarcane Trash</option>
                    <option value="rice_husk">Rice Husk</option>
                    <option value="other_residue">Other Residue</option>
                  </select>
                </FormField>
                <FormField id="sim-kiln" label="Kiln Type">
                  <select id="sim-kiln" className="field__select" value={kiln} onChange={(e) => setKiln(e.target.value)}>
                    <option value="retort">Retort Kiln</option>
                    <option value="kontiki">Kon-Tiki</option>
                    <option value="batch">Batch Pit</option>
                  </select>
                </FormField>
              </div>

              <div className="form-grid-2">
                <FormField id="sim-mass" label="Feedstock Mass (kg)">
                  <input id="sim-mass" type="number" className="field__input" min="1" value={feedstockKg} onChange={(e) => setFeedstockKg(e.target.value)} />
                </FormField>
                <FormField id="sim-mc" label="Moisture (%)">
                  <input id="sim-mc" type="number" className="field__input" min="0" max="80" value={moisturePct} onChange={(e) => setMoisturePct(e.target.value)} />
                </FormField>
              </div>

              <div className="form-grid-3">
                <FormField id="sim-temp" label="Temp (°C)">
                  <input id="sim-temp" type="number" className="field__input" min="300" max="800" value={temp} onChange={(e) => setTemp(e.target.value)} />
                </FormField>
                <FormField id="sim-time" label="Time (min)">
                  <input id="sim-time" type="number" className="field__input" min="5" max="300" value={resTime} onChange={(e) => setResTime(e.target.value)} />
                </FormField>
                <FormField id="sim-rate" label="Rate (°C/min)">
                  <input id="sim-rate" type="number" className="field__input" min="1" max="80" value={rate} onChange={(e) => setRate(e.target.value)} />
                </FormField>
              </div>

              <label className="toggle-label">
                <input type="checkbox" checked={saveScenario} onChange={(e) => setSaveScenario(e.target.checked)} />
                <span>Save run to scenario database</span>
              </label>

              <Button type="submit" fullWidth loading={loading}>
                {loading ? 'Simulating…' : 'Run Scenario Simulation'}
              </Button>
            </form>
          </Card>

          <div className="results-stack">
            {result ? (
              <div className="stack stack--4">
                <Card className="stack stack--4">
                  <div className="split-row">
                    <h2 className="card__title">Regime Comparison Table</h2>
                    <Badge variant="warning">{result.simulation_label}</Badge>
                  </div>
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Regime</th>
                          <th>Temp (°C)</th>
                          <th>Yield (%)</th>
                          <th>Output (kg)</th>
                          <th>Est. Fixed C</th>
                          <th>CO₂e Storage (kg)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.scenarios.map((row) => (
                          <tr key={row.tag} className={row.tag === 'user_defined' ? 'scenario-best' : undefined}>
                            <td>{row.label}</td>
                            <td>{row.temperature_c.toFixed(0)}</td>
                            <td>{row.biochar_yield_pct.toFixed(1)}%</td>
                            <td>{row.biochar_output_kg.toFixed(1)}</td>
                            <td>{row.estimated_fixed_c_pct.toFixed(1)}%</td>
                            <td>{row.potential_co2e_kg.toFixed(1)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Card>

                <Card>
                  <h3 className="card__title">Yield vs. Fixed Carbon Tradeoff (300–800 °C)</h3>
                  <ResponsiveContainer width="100%" height={280}>
                    <LineChart data={result.temperature_sweep} margin={{ top: 12, right: 16, bottom: 16, left: 4 }}>
                      <XAxis dataKey="temperature_c" />
                      <YAxis />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="yield_pct" stroke="#2f6240" strokeWidth={2.5} name="Yield (%)" dot={false} />
                      <Line type="monotone" dataKey="fixed_c_pct" stroke="#b45309" strokeWidth={2.5} name="Est. Fixed C (%)" dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </Card>
              </div>
            ) : (
              <EmptyState
                icon="🔥"
                title="Simulation matrix appears here"
                description="Run a scenario to inspect temperature sweep curves and low/medium/high pyrolysis comparisons."
              />
            )}
          </div>
        </div>

        {savedList.length > 0 && (
          <Card style={{ marginTop: 'var(--sp-8)' }}>
            <h3 className="card__title" style={{ marginBottom: 'var(--sp-3)' }}>Saved Scenarios</h3>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Scenario Name</th>
                    <th>Feedstock</th>
                    <th>Kiln</th>
                    <th>Temp (°C)</th>
                    <th>Yield</th>
                    <th>Biochar (kg)</th>
                  </tr>
                </thead>
                <tbody>
                  {savedList.map((s) => (
                    <tr key={s.id}>
                      <td>#{s.id}</td>
                      <td>{s.name}</td>
                      <td>{s.feedstock_type}</td>
                      <td>{s.kiln_type}</td>
                      <td>{s.temperature_c}</td>
                      <td>{s.predicted_yield_pct.toFixed(1)}%</td>
                      <td>{s.predicted_biochar_kg.toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}
      </Container>
    </div>
  );
};
