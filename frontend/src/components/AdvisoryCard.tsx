/**
 * AdvisoryCard.tsx
 * 
 * Displays the crop rotation advisory with:
 * - AI generated vs fallback label
 * - C:N flag banner when LCR > 1.4
 * - Interactive Agronomic Transition Roadmap (visual 4-stage pipeline)
 * - Estimated Chemical Fertilizer Savings & Carbon Inoculation Impact
 * - All agronomic advisory details (crop, reasoning, fertilizer plan, soil impact, caveats)
 * - Decision-support caveat (always visible)
 */
import React, { useState } from 'react';
import type { AdvisoryResult } from '../types/analysis';

interface Props {
  advisory: AdvisoryResult;
  highCnFlag: boolean;
}

export const AdvisoryCard: React.FC<Props> = ({ advisory, highCnFlag }) => {
  const [carbonPrice, setCarbonPrice] = useState<number>(25); // $/ton CO2e
  const [activeTab, setActiveTab] = useState<'roadmap' | 'details' | 'carbon'>('roadmap');

  // Estimated carbon revenue based on average 1 ha residue pyrolysis (~3.5 t biochar -> ~9.45 t CO2e)
  const estCo2eTons = 9.45;
  const estCarbonRevenue = Math.round(estCo2eTons * carbonPrice);

  const rows: Array<{ label: string; value: string; icon: string }> = [
    { label: 'Recommended crop', value: advisory.recommended_crop, icon: '🌱' },
    { label: 'Agronomic Reasoning', value: advisory.reasoning, icon: '🔬' },
    { label: 'Fertiliser plan', value: advisory.fertilizer_plan, icon: '🧪' },
    { label: 'Soil impact & CEC', value: advisory.soil_impact, icon: '🌍' },
    { label: 'Caveats & Constraints', value: advisory.caveats, icon: '⚠️' },
  ];

  const rotationSteps = [
    {
      step: 'Phase 1',
      title: 'Residue Pyrolysis',
      desc: 'Convert field straw into stable biochar at 450–550°C slow pyrolysis.',
      icon: '🔥',
      status: 'Current Action'
    },
    {
      step: 'Phase 2',
      title: 'Biochar Inoculation',
      desc: 'Co-compost biochar with farmyard manure (FYM) for 2–3 weeks to charge micropores.',
      icon: '🧪',
      status: 'Next 2 Weeks'
    },
    {
      step: 'Phase 3',
      title: `Sow ${advisory.recommended_crop.split(' ')[0] || 'Legumes'}`,
      desc: highCnFlag 
        ? 'Rhizobia symbiotic nodulation fixes biological N, overcoming residue N-immobilisation.' 
        : 'Root exudates stimulate microbial colonization within the newly amended biochar matrix.',
      icon: '🌱',
      status: 'Upcoming Season'
    },
    {
      step: 'Phase 4',
      title: 'Subsequent Cash Crop',
      desc: 'Plant high-value cereal/oilseed with 20–30% reduced synthetic fertilizer requirement.',
      icon: '🌾',
      status: 'Season +2'
    }
  ];

  return (
    <div className="advisory-card">
      <div className="advisory-card__header">
        <div>
          <h3 className="advisory-card__title">Agronomic Advisory & Transition Roadmap</h3>
          <p style={{ fontSize: 'var(--text-xs)', color: 'var(--text-secondary)', marginTop: '2px' }}>
            Data-driven rotation, biological nitrogen restoration & carbon credit potential
          </p>
        </div>
        <div className="cluster" style={{ gap: 'var(--sp-2)' }}>
          {advisory.ai_generated ? (
            <span className="label label--success" title="Generated dynamically via Gemini 3.5 Flash">
              <span style={{ display: 'inline-block', width: 6, height: 6, borderRadius: '50%', background: '#2d6e4e', marginRight: 4 }} />
              AI Advisory
            </span>
          ) : (
            <span className="label label--demo">Agronomic Template</span>
          )}
          <span className="label label--simulated">Decision support only</span>
        </div>
      </div>

      <div className="advisory-card__body">
        {/* Navigation Tabs */}
        <div className="advisory-tabs" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'roadmap'}
            className={`advisory-tab-btn ${activeTab === 'roadmap' ? 'advisory-tab-btn--active' : ''}`}
            onClick={() => setActiveTab('roadmap')}
          >
            🗺️ Transition Roadmap
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'details'}
            className={`advisory-tab-btn ${activeTab === 'details' ? 'advisory-tab-btn--active' : ''}`}
            onClick={() => setActiveTab('details')}
          >
            📋 Advisory Details
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'carbon'}
            className={`advisory-tab-btn ${activeTab === 'carbon' ? 'advisory-tab-btn--active' : ''}`}
            onClick={() => setActiveTab('carbon')}
          >
            💎 Carbon & Fertilizer Offsets
          </button>
        </div>

        {/* Fallback label */}
        {!advisory.ai_generated && advisory.fallback_label && (
          <div className="notice notice--info" role="status" style={{ marginBottom: 'var(--sp-4)' }}>
            {advisory.fallback_label}
          </div>
        )}

        {/* C:N flag banner */}
        {highCnFlag && (
          <div className="cn-flag" role="status">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true" style={{ flexShrink: 0, marginTop: 2 }}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
            <div>
              <strong style={{ fontSize: 'var(--text-sm)' }}>High C:N Ratio Alert (LCR &gt; 1.40)</strong>
              <div style={{ fontSize: 'var(--text-xs)', marginTop: 2, lineHeight: 1.5 }}>
                Elevated lignin content relative to cellulose slows natural microbial decomposition and locks up available soil nitrogen (N-immobilisation).
                <strong> Mandatory recommendation:</strong> Seed symbiotic legumes (chickpea, black gram, mung bean, or cowpea) inoculated with <em>Rhizobium</em> to replenish mineral nitrogen reserves.
              </div>
            </div>
          </div>
        )}

        {/* Tab 1: Roadmap */}
        {activeTab === 'roadmap' && (
          <div className="roadmap-container">
            <div className="roadmap-grid">
              {rotationSteps.map((step, idx) => (
                <div key={step.step} className="roadmap-card">
                  <div className="roadmap-card__header">
                    <span className="roadmap-card__badge">{step.step}</span>
                    <span className="roadmap-card__status">{step.status}</span>
                  </div>
                  <div className="roadmap-card__icon" aria-hidden="true">{step.icon}</div>
                  <div className="roadmap-card__title">{step.title}</div>
                  <div className="roadmap-card__desc">{step.desc}</div>
                  {idx < rotationSteps.length - 1 && (
                    <div className="roadmap-card__arrow" aria-hidden="true">→</div>
                  )}
                </div>
              ))}
            </div>

            {/* Quick Summary Pill Highlight */}
            <div className="roadmap-highlight">
              <span className="roadmap-highlight__icon">💡</span>
              <div>
                <strong>Prescribed Follow-On Crop:</strong> <span className="highlight-text">{advisory.recommended_crop}</span>
                <p style={{ margin: '2px 0 0', fontSize: 'var(--text-xs)', color: 'var(--text-secondary)' }}>
                  Selected based on high organic carbon assimilation and matching regional monsoon/kharif/rabi agronomic cycles.
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Tab 2: Full Details */}
        {activeTab === 'details' && (
          <div className="advisory-details-grid">
            {rows.map(({ label, value, icon }) => (
              <div key={label} className="advisory-detail-box">
                <div className="advisory-detail-box__label">
                  <span style={{ marginRight: 6 }}>{icon}</span> {label}
                </div>
                <div className="advisory-detail-box__value">{value}</div>
              </div>
            ))}
          </div>
        )}

        {/* Tab 3: Carbon & Fertilizer Offsets */}
        {activeTab === 'carbon' && (
          <div className="offsets-panel">
            <div className="offsets-grid">
              <div className="offset-card">
                <div className="offset-card__label">Estimated Synthetic Urea Saved</div>
                <div className="offset-card__value">40 – 65 <span className="offset-card__unit">kg/ha</span></div>
                <div className="offset-card__sub">Biochar surface micropores retain ammonium (NH₄⁺) and nitrate (NO₃⁻) from leaching.</div>
              </div>
              <div className="offset-card">
                <div className="offset-card__label">DAP / Phosphorus Retention</div>
                <div className="offset-card__value">18 – 30 <span className="offset-card__unit">kg/ha</span></div>
                <div className="offset-card__sub">Alkaline/neutral biochar reduces phosphorus fixation in acidic and oxic soil pockets.</div>
              </div>
              <div className="offset-card">
                <div className="offset-card__label">Cation Exchange Capacity (CEC)</div>
                <div className="offset-card__value">+18% to +35%</div>
                <div className="offset-card__sub">High surface area (&gt;200 m²/g) provides stable long-term nutrient binding sites.</div>
              </div>
            </div>

            {/* Interactive Carbon Revenue Estimator */}
            <div className="carbon-revenue-box">
              <div className="carbon-revenue-header">
                <div>
                  <h4 style={{ margin: 0, fontSize: 'var(--text-base)' }}>Interactive Carbon Removal Credit Calculator</h4>
                  <p style={{ margin: 0, fontSize: 'var(--text-xs)', color: 'var(--text-secondary)' }}>
                    Puro.earth / Verra CORC standard: ~2.70 kg CO₂e permanently sequestered per 1 kg stable biochar.
                  </p>
                </div>
                <div className="carbon-revenue-badge">
                  Est. <strong>{estCo2eTons.toFixed(1)} t CO₂e</strong> / ha
                </div>
              </div>

              <div className="carbon-revenue-slider-row">
                <label htmlFor="carbon-price-slider">
                  Voluntary Carbon Market (VCM) Credit Price: <strong>${carbonPrice} / ton CO₂e</strong>
                </label>
                <input
                  id="carbon-price-slider"
                  type="range"
                  min="10"
                  max="60"
                  step="5"
                  value={carbonPrice}
                  onChange={(e) => setCarbonPrice(Number(e.target.value))}
                />
              </div>

              <div className="carbon-revenue-result">
                <span>Estimated Potential Carbon Revenue:</span>
                <span className="carbon-revenue-val">${estCarbonRevenue} <small style={{ fontSize: 'var(--text-xs)', fontWeight: 'normal' }}>USD / ha</small></span>
              </div>
            </div>
          </div>
        )}

        {/* Decision support notice — always shown */}
        <div className="notice notice--info" style={{ marginTop: 'var(--sp-6)' }}>
          <div>
            <strong>Decision support notice:</strong>
            <br />
            {advisory.decision_support_note}
          </div>
        </div>
      </div>
    </div>
  );
};
