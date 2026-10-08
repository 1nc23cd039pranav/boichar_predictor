/**
 * AdvisoryCard.tsx
 * 
 * Displays the crop rotation advisory with:
 * - AI generated vs fallback label
 * - C:N flag banner when LCR > 1.4
 * - Decision-support caveat (always visible)
 * - All sections: recommended crop, reasoning, fertilizer plan, soil impact, caveats
 */
import React from 'react';
import type { AdvisoryResult } from '../types/analysis';

interface Props {
  advisory: AdvisoryResult;
  highCnFlag: boolean;
}

export const AdvisoryCard: React.FC<Props> = ({ advisory, highCnFlag }) => {
  const rows: Array<{ label: string; value: string }> = [
    { label: 'Recommended crop', value: advisory.recommended_crop },
    { label: 'Reasoning',         value: advisory.reasoning },
    { label: 'Fertiliser plan',   value: advisory.fertilizer_plan },
    { label: 'Soil impact',       value: advisory.soil_impact },
    { label: 'Caveats',           value: advisory.caveats },
  ];

  return (
    <div className="advisory-card">
      <div className="advisory-card__header">
        <h3 className="advisory-card__title">Crop Rotation Advisory</h3>
        <div className="cluster" style={{ gap: 'var(--sp-2)' }}>
          {advisory.ai_generated ? (
            <span className="label label--success">AI advisory</span>
          ) : (
            <span className="label label--demo">Fallback advisory</span>
          )}
          <span className="label label--simulated">Decision support only</span>
        </div>
      </div>

      <div className="advisory-card__body">
        {/* Fallback label */}
        {!advisory.ai_generated && advisory.fallback_label && (
          <div className="notice notice--info" role="status" style={{ marginBottom: 'var(--sp-4)' }}>
            {advisory.fallback_label}
          </div>
        )}

        {/* C:N flag banner */}
        {highCnFlag && (
          <div className="cn-flag" role="status">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <div>
              <strong>High C:N ratio detected (LCR &gt; 1.4)</strong>
              <br />
              The measured LCR indicates elevated lignin relative to cellulose. Including nitrogen-fixing legumes
              (chickpea, gram, or soybean) in the next rotation is recommended to restore soil nitrogen balance.
            </div>
          </div>
        )}

        {/* Advisory rows */}
        {rows.map(({ label, value }) => (
          <div key={label} className="advisory-row">
            <div className="advisory-row__label">{label}</div>
            <div className="advisory-row__value">{value}</div>
          </div>
        ))}

        {/* Decision support notice — always shown */}
        <div className="notice notice--info" style={{ marginTop: 'var(--sp-4)' }}>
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
