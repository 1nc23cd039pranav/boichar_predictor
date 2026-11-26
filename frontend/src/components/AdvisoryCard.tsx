/**
 * AdvisoryCard.tsx - Crop rotation advisory, C:N guardrails & dynamic impact view.
 */
import React, { useState } from 'react';
import type { AdvisoryResult, PyrolysisResult } from '../types/analysis';
import { Badge } from './ui/Badge';
import { Alert } from './ui/Alert';
import { Tabs, type TabItem } from './ui/Tabs';

export interface AdvisoryCardProps {
  advisory: AdvisoryResult;
  highCnFlag: boolean;
  pyrolysis?: PyrolysisResult;
}

type AdvisoryTab = 'roadmap' | 'details' | 'carbon';

const ADVISORY_TABS: TabItem<AdvisoryTab>[] = [
  { id: 'roadmap', label: 'Transition Roadmap' },
  { id: 'details', label: 'Advisory Details' },
  { id: 'carbon', label: 'Estimated Offsets & Carbon' },
];

export const AdvisoryCard: React.FC<AdvisoryCardProps> = ({ advisory, highCnFlag, pyrolysis }) => {
  const [activeTab, setActiveTab] = useState<AdvisoryTab>('roadmap');

  const rows: Array<{ label: string; value: string }> = [
    { label: 'Recommended crop', value: advisory.recommended_crop },
    { label: 'Agronomic reasoning', value: advisory.reasoning },
    { label: 'Fertiliser plan', value: advisory.fertilizer_plan },
    { label: 'Soil impact', value: advisory.soil_impact },
    { label: 'Caveats & constraints', value: advisory.caveats },
  ];

  const rotationSteps = [
    {
      step: 'Phase 1',
      title: 'Residue Pyrolysis',
      desc: `Convert collected residue via slow pyrolysis (${pyrolysis ? `${pyrolysis.temperature_c.toFixed(0)} °C` : '450–550 °C'}).`,
      status: 'Stage 1',
    },
    {
      step: 'Phase 2',
      title: 'Biochar Inoculation',
      desc: 'Blend or co-compost biochar with organic manure before field application.',
      status: 'Prep',
    },
    {
      step: 'Phase 3',
      title: `Sow ${advisory.recommended_crop.split(' ')[0] || 'Next Crop'}`,
      desc: highCnFlag
        ? 'Symbiotic legume nodulation fixes nitrogen to counter residue N-immobilisation.'
        : 'Follow crop sequencing matched to soil moisture and season.',
      status: 'Next Season',
    },
    {
      step: 'Phase 4',
      title: 'Monitor Nutrient Budget',
      desc: 'Verify soil mineral N and pH via local lab testing before reducing fertilizer.',
      status: 'Follow-up',
    },
  ];

  return (
    <div className="advisory-card">
      <div className="advisory-card__header">
        <div>
          <h3 className="advisory-card__title">Agronomic Advisory & Transition Roadmap</h3>
          <p className="text-xs text-secondary">
            Decision-support crop sequencing, C:N guardrails, and illustrative nutrient estimates
          </p>
        </div>
        <div className="cluster">
          {advisory.ai_generated ? (
            <Badge variant="success">AI Advisory</Badge>
          ) : (
            <Badge variant="warning">Template Fallback</Badge>
          )}
          <Badge variant="simulated">Decision support only</Badge>
        </div>
      </div>

      <div className="advisory-card__body stack stack--4">
        <Tabs items={ADVISORY_TABS} activeId={activeTab} onChange={setActiveTab} ariaLabel="Advisory views" />

        {!advisory.ai_generated && advisory.fallback_label && (
          <Alert variant="info">{advisory.fallback_label}</Alert>
        )}

        {highCnFlag && (
          <div className="cn-flag" role="status">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true" style={{ flexShrink: 0, marginTop: 2 }}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
            <div>
              <strong className="text-sm">High C:N Ratio Alert (LCR &gt; 1.40)</strong>
              <p className="text-xs" style={{ marginTop: 4 }}>
                Elevated lignin content relative to cellulose increases risk of soil nitrogen immobilisation.
                A nitrogen-fixing legume rotation is deterministically prioritized.
              </p>
            </div>
          </div>
        )}

        {activeTab === 'roadmap' && (
          <div>
            <div className="roadmap-grid">
              {rotationSteps.map((step) => (
                <div key={step.step} className="roadmap-card">
                  <div className="roadmap-card__header">
                    <span className="roadmap-card__badge">{step.step}</span>
                    <span className="roadmap-card__status">{step.status}</span>
                  </div>
                  <div className="roadmap-card__title">{step.title}</div>
                  <div className="roadmap-card__desc">{step.desc}</div>
                </div>
              ))}
            </div>

            <div className="roadmap-highlight">
              <div>
                <strong>Recommended Follow-On Crop:</strong> {advisory.recommended_crop}
                <p className="text-xs text-secondary" style={{ marginTop: 4 }}>
                  Verify variety suitability with local extension specialists before sowing.
                </p>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'details' && (
          <div className="advisory-details-grid">
            {rows.map(({ label, value }) => (
              <div key={label} className="advisory-detail-box">
                <div className="advisory-detail-box__label">{label}</div>
                <div className="advisory-detail-box__value">{value}</div>
              </div>
            ))}
          </div>
        )}

        {activeTab === 'carbon' && (
          <div className="stack stack--4">
            <div className="offsets-grid">
              <div className="offset-card">
                <div className="offset-card__label">Illustrative N-Offset</div>
                <div className="offset-card__value">
                  {pyrolysis ? `${pyrolysis.n_offset_pct.toFixed(1)}%` : 'See metrics'}
                </div>
                <div className="offset-card__sub">Unvalidated heuristic offset estimate; verify with soil test.</div>
              </div>

              <div className="offset-card">
                <div className="offset-card__label">Illustrative P-Offset</div>
                <div className="offset-card__value">
                  {pyrolysis ? `${pyrolysis.p_offset_pct.toFixed(1)}%` : 'See metrics'}
                </div>
                <div className="offset-card__sub">Screening assumption, not a validated agronomic prescription.</div>
              </div>

              <div className="offset-card">
                <div className="offset-card__label">Stable Carbon Screening</div>
                <div className="offset-card__value">
                  {pyrolysis ? `${pyrolysis.carbon_sequestered_kg_co2e.toFixed(1)}` : '0.0'}{' '}
                  <span className="offset-card__unit">kg CO₂e</span>
                </div>
                <div className="offset-card__sub">Screening calculation only; not verified carbon credits.</div>
              </div>
            </div>
          </div>
        )}

        <Alert variant="info" role="note" title="Decision support notice:">
          {advisory.decision_support_note}
        </Alert>
      </div>
    </div>
  );
};
