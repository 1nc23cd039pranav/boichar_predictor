/**
 * LandingPage.tsx - Hero landing page with cohesive grid, pipeline overview, and clean CTAs.
 */
import React from 'react';
import { Link } from 'react-router-dom';
import { Container } from '../components/layout/Container';

interface FeatureItem {
  icon: string;
  title: string;
  desc: string;
  link: string;
}

const FEATURES: FeatureItem[] = [
  { icon: '🌾', title: 'Residue Analysis', desc: 'Estimate crop residue cover, calibration scale, and spectral proxies from field photos.', link: '/analyze' },
  { icon: '⚖️', title: 'Biomass Estimator', desc: 'Calculate fresh, dry, and collectable biomass using FAO/IPCC RPR coefficients.', link: '/biomass' },
  { icon: '🔥', title: 'Biochar Yield & Uncertainty', desc: 'Monte Carlo pyrolysis yield ranges (P10–P90) with clear methodology disclosures.', link: '/analyze' },
  { icon: '💰', title: 'Economic Feasibility', desc: 'Screen kiln capital cost, labor, transport, carbon pricing, and ROI per batch.', link: '/economics' },
  { icon: '🌍', title: 'Carbon Impact', desc: 'Compare pyrolysis carbon sequestration against open-field burning emissions.', link: '/carbon' },
  { icon: '🤖', title: 'AI Assistant', desc: 'Explore agronomic rotation guidance and biochar science interactively.', link: '/assistant' },
];

const CROPS = ['Wheat Straw', 'Rice Straw', 'Maize Stover', 'Sugarcane Trash', 'Rice Husk'];

export const LandingPage: React.FC = () => {
  return (
    <div>
      <section className="landing-hero">
        <Container className="landing-hero__inner">
          <span className="landing-hero__badge">Final-Year Engineering Capstone Prototype</span>
          <h1 className="landing-hero__title">
            AgriBiochar <span className="landing-hero__accent">Intelligence</span>
          </h1>
          <p className="landing-hero__subtitle">
            Software-only agricultural residue characterization, biomass estimation, biochar
            production screening, and decision-support platform. All model predictions and formula
            outputs are transparently labeled as estimates.
          </p>
          <div className="landing-hero__actions">
            <Link to="/analyze" className="btn btn--primary btn--lg">
              Start Field Analysis
            </Link>
            <Link to="/dashboard" className="btn btn--outline btn--lg">
              Open Dashboard
            </Link>
            <Link to="/method" className="btn btn--ghost btn--lg">
              Read Methodology
            </Link>
          </div>
          <div className="landing-hero__crops" aria-label="Supported residue focus">
            {CROPS.map((crop) => (
              <span key={crop} className="crop-pill">
                {crop}
              </span>
            ))}
          </div>
        </Container>
      </section>

      <section className="stats-banner" aria-label="System capabilities summary">
        <Container className="stats-banner__inner">
          {[
            { label: 'Analysis Stages', value: '5' },
            { label: 'Spectral Bands', value: '31' },
            { label: 'Uncertainty Bounds', value: 'P10–P90' },
            { label: 'Decision Tools', value: '6+' },
          ].map((stat) => (
            <div key={stat.label} className="stats-banner__item">
              <div className="stats-banner__value">{stat.value}</div>
              <div className="stats-banner__label">{stat.label}</div>
            </div>
          ))}
        </Container>
      </section>

      <section className="section">
        <Container>
          <div className="section-header">
            <div className="section-header__eyebrow">Platform Capabilities</div>
            <h2 className="section-header__title">Integrated software tools for biochar screening</h2>
          </div>
          <div className="features-grid">
            {FEATURES.map((f) => (
              <Link key={f.title} to={f.link} className="feature-card">
                <div className="feature-card__icon" aria-hidden="true">
                  {f.icon}
                </div>
                <h3 className="feature-card__title">{f.title}</h3>
                <p className="feature-card__desc">{f.desc}</p>
                <span className="feature-card__cta">Open module →</span>
              </Link>
            ))}
          </div>
        </Container>
      </section>

      <section className="section section--dark">
        <Container>
          <div className="section-header">
            <div className="section-header__eyebrow">Analysis Workflow</div>
            <h2 className="section-header__title">Five-stage photo pipeline</h2>
          </div>
          <div className="pipeline-flow">
            {[
              { n: '01', icon: '📷', title: 'Upload Photo', desc: 'Mobile or desktop field JPEG/PNG capture' },
              { n: '02', icon: '📐', title: 'Calibration', desc: 'ID-1 perspective warp & lighting normalization' },
              { n: '03', icon: '🌿', title: 'Segmentation', desc: 'Residue cover ratio & mask preview' },
              { n: '04', icon: '🌈', title: 'Spectral Proxy', desc: '400–1000 nm reflectance synthesis' },
              { n: '05', icon: '📊', title: 'Yield & Plan', desc: 'Monte Carlo biochar yield & crop rotation' },
            ].map((step) => (
              <div key={step.n} className="pipeline-step">
                <div className="pipeline-step__num">{step.n}</div>
                <div className="pipeline-step__icon" aria-hidden="true">
                  {step.icon}
                </div>
                <div className="pipeline-step__title">{step.title}</div>
                <div className="pipeline-step__desc">{step.desc}</div>
              </div>
            ))}
          </div>
        </Container>
      </section>

      <section className="section">
        <Container>
          <div className="cta-section__inner">
            <h2>Ready to evaluate crop residue potential?</h2>
            <p className="text-secondary">
              Upload a field photo or try the interactive sample field generator inside the analyzer.
            </p>
            <div className="cluster">
              <Link to="/analyze" className="btn btn--primary btn--lg">
                Launch Field Analyzer
              </Link>
              <Link to="/accuracy" className="btn btn--outline btn--lg">
                View Model Limitations
              </Link>
            </div>
          </div>
        </Container>
      </section>
    </div>
  );
};
