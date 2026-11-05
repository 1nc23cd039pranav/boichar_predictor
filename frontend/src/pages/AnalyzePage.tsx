/**
 * AnalyzePage.tsx
 * 
 * Main analysis page: upload form + results display.
 * Implements interactive multi-stage pipeline tracker, error states,
 * card-not-detected state, cancel option, and PDF export.
 */
import React, { useEffect, useRef, useState } from 'react';
import { CaptureUploader } from '../components/CaptureUploader';
import { ImageViewer }     from '../components/ImageViewer';
import { SpectralChart }   from '../components/SpectralChart';
import { MetricDashboard } from '../components/MetricDashboard';
import { AdvisoryCard }    from '../components/AdvisoryCard';
import { analyzeField, downloadReport } from '../api/api';
import type { AnalysisResponse } from '../types/analysis';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';

type PageState = 'idle' | 'loading' | 'done' | 'error';

interface PipelineStep {
  title: string;
  desc: string;
  icon: string;
}

const PIPELINE_STEPS: PipelineStep[] = [
  { title: 'Calibration & Perspective', desc: 'ArUco / Card perspective warp & px/cm ratio', icon: '📐' },
  { title: 'Residue Segmentation', desc: 'ResNet-50 U-Net deep pixel classification', icon: '🌿' },
  { title: 'Hyperspectral Profile', desc: '400–1000 nm reflectance & LCR synthesis', icon: '🌈' },
  { title: 'Pyrolysis Thermodynamics', desc: 'Monte Carlo P10–P90 mass & CO₂e balance', icon: '🔥' },
  { title: 'Agronomic Rotation Plan', desc: 'Gemini AI soil nitrogen & crop sequencing', icon: '🌱' },
];

export const AnalyzePage: React.FC = () => {
  const [pageState,    setPageState]    = useState<PageState>('idle');
  const [result,       setResult]       = useState<AnalysisResponse | null>(null);
  const [errorMsg,     setErrorMsg]     = useState<string>('');
  const [pdfLoading,   setPdfLoading]   = useState(false);
  const [pdfError,     setPdfError]     = useState<string>('');
  const [activeStep,   setActiveStep]   = useState<number>(0);
  const [elapsedSecs,  setElapsedSecs]  = useState<number>(0);

  const abortRef = useRef<AbortController | null>(null);

  // Animated pipeline progress during loading
  useEffect(() => {
    let timerInterval: ReturnType<typeof setInterval>;
    let stepInterval: ReturnType<typeof setInterval>;

    if (pageState === 'loading') {
      setActiveStep(0);
      setElapsedSecs(0);

      const startTime = Date.now();
      timerInterval = setInterval(() => {
        setElapsedSecs(Math.floor((Date.now() - startTime) / 1000));
      }, 250);

      // Advance through pipeline steps smoothly to show progress
      stepInterval = setInterval(() => {
        setActiveStep((prev) => (prev < PIPELINE_STEPS.length - 1 ? prev + 1 : prev));
      }, 700);
    }

    return () => {
      clearInterval(timerInterval);
      clearInterval(stepInterval);
    };
  }, [pageState]);

  const handleAnalyze = async (params: Parameters<typeof analyzeField>[0]) => {
    abortRef.current = new AbortController();
    setPageState('loading');
    setErrorMsg('');
    setResult(null);
    setPdfError('');
    try {
      const res = await analyzeField(params);
      setResult(res);
      setPageState('done');
      // Scroll to results
      setTimeout(() => {
        document.getElementById('results-section')?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Analysis failed. Please try again.';
      setErrorMsg(msg);
      setPageState('error');
    }
  };

  const handleCancel = () => {
    abortRef.current?.abort();
    setPageState('idle');
  };

  const handlePdfDownload = async () => {
    if (!result) return;
    setPdfLoading(true);
    setPdfError('');
    try {
      await downloadReport(result);
    } catch (err) {
      setPdfError(err instanceof Error ? err.message : 'PDF download failed.');
    } finally {
      setPdfLoading(false);
    }
  };

  return (
    <div>
      {/* Hero */}
      <section className="section analysis-hero" style={{ paddingBottom: 'var(--sp-8)' }}>
        <div className="container">
          <div className="section-header analysis-hero__header">
            <div className="section-header__eyebrow">Field analysis / 01</div>
            <h1 className="section-header__title">
              Turn a field photo into a useful estimate.
            </h1>
            <p className="section-header__body">
              Upload a crop-residue photo, select your crop, and get estimated residue cover,
              biochar yield, and a crop rotation advisory in seconds.
            </p>
            <div className="hero-pills" aria-label="Analysis stages">
              <span><b>1</b> Select Crop</span>
              <span><b>2</b> Upload Photo</span>
              <span><b>3</b> Interactive Insights</span>
            </div>
          </div>

          {/* Upload form */}
          <Card className="card analysis-form-card">
            <div className="analysis-form-card__intro">
              <div>
                <Badge variant="success">Start here</Badge>
                <h2>Field Details & Capture</h2>
              </div>
              <span className="analysis-form-card__required">All processing runs locally in session</span>
            </div>
            <CaptureUploader
              onSubmit={handleAnalyze}
              loading={pageState === 'loading'}
              onCancel={handleCancel}
            />
          </Card>

          {/* Loading state with animated pipeline tracker */}
          {pageState === 'loading' && (
            <div className="pipeline-tracker-box">
              <div className="pipeline-tracker-header">
                <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--sp-3)' }}>
                  <div className="loading-spinner" />
                  <div>
                    <h3 style={{ margin: 0, fontSize: 'var(--text-lg)' }}>Processing ML Pipeline...</h3>
                    <p style={{ margin: 0, fontSize: 'var(--text-xs)', color: 'var(--text-secondary)' }}>
                      Executing end-to-end computer vision and thermodynamic modeling
                    </p>
                  </div>
                </div>
                <div className="pipeline-timer">
                  Elapsed: <strong>{elapsedSecs}s</strong>
                </div>
              </div>

              <div className="progress-bar" style={{ margin: 'var(--sp-4) 0' }}>
                <div 
                  className="progress-bar__fill" 
                  style={{ 
                    width: `${Math.min(95, ((activeStep + 1) / PIPELINE_STEPS.length) * 100)}%`,
                    transition: 'width 0.4s ease'
                  }} 
                />
              </div>

              {/* Step list */}
              <div className="pipeline-steps-list">
                {PIPELINE_STEPS.map((step, idx) => {
                  const isDone = idx < activeStep;
                  const isActive = idx === activeStep;
                  return (
                    <div 
                      key={step.title}
                      className={`pipeline-step-item ${isDone ? 'pipeline-step-item--done' : ''} ${isActive ? 'pipeline-step-item--active' : ''}`}
                    >
                      <div className="pipeline-step-icon">
                        {isDone ? '✓' : step.icon}
                      </div>
                      <div className="pipeline-step-info">
                        <div className="pipeline-step-name">{step.title}</div>
                        <div className="pipeline-step-desc">{step.desc}</div>
                      </div>
                      <div className="pipeline-step-status">
                        {isDone ? 'Complete' : isActive ? 'Processing...' : 'Queued'}
                      </div>
                    </div>
                  );
                })}
              </div>

              <div style={{ textAlign: 'center', marginTop: 'var(--sp-4)' }}>
                <Button
                  type="button"
                  variant="outline"
                  className="btn--compact"
                  onClick={handleCancel}
                >
                  Cancel analysis
                </Button>
              </div>
            </div>
          )}

          {/* Error state */}
          {pageState === 'error' && (
            <div className="notice notice--danger" style={{ marginTop: 'var(--sp-8)' }} role="alert">
              <div>
                <strong>Analysis failed.</strong> {errorMsg}
                <br />
                <button
                  className="btn btn--outline"
                  style={{ marginTop: 'var(--sp-3)' }}
                  onClick={() => setPageState('idle')}
                >
                  Try again
                </button>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Results */}
      {pageState === 'done' && result && (
        <section id="results-section" className="section" style={{ paddingTop: 0 }}>
          <div className="container stack stack--12">

            {/* Demo / mode banner */}
            {result.mode === 'demo' && (
              <div className="notice notice--warn" role="status">
                <strong>Estimation mode.</strong> Trained model checkpoints were not found.
                Segmentation uses a colour heuristic and spectral values are derived from
                RGB heuristics — results are indicative estimates only.
                Run the training pipeline (<code>python -m ml.train_all</code>) to load trained models.
              </div>
            )}

            <Card className="card--subtle" aria-label="Estimate confidence">
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 'var(--sp-4)', flexWrap: 'wrap' }}>
                <div>
                  <Badge variant={result.confidence_level === 'High' ? 'success' : 'warning'}>
                    {result.confidence_level} confidence
                  </Badge>
                  <h2 style={{ margin: 'var(--sp-2) 0', fontSize: 'var(--text-xl)' }}>
                    Estimated biochar: {result.pyrolysis.biochar_yield.low.toFixed(0)}–{result.pyrolysis.biochar_yield.high.toFixed(0)} kg
                  </h2>
                  <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
                    Central estimate: {result.pyrolysis.biochar_yield.central.toFixed(0)} kg. These are estimates, not measurements.
                  </p>
                </div>
                <Button
                  variant="outline"
                  type="button"
                  onClick={() => {
                    if (!('speechSynthesis' in window)) return;
                    window.speechSynthesis.cancel();
                    window.speechSynthesis.speak(new SpeechSynthesisUtterance(
                      `Estimated biochar yield is between ${result.pyrolysis.biochar_yield.low.toFixed(0)} and ${result.pyrolysis.biochar_yield.high.toFixed(0)} kilograms.`
                    ));
                  }}
                  aria-label="Listen to the estimate"
                >
                  🔊 Listen
                </Button>
              </div>
              <ul style={{ margin: 'var(--sp-4) 0 0', paddingLeft: '1.2rem', color: 'var(--text-secondary)' }}>
                {result.confidence_reasons.map((reason) => <li key={reason}>{reason}</li>)}
              </ul>
            </Card>

            <div className="metric-grid" aria-label="Impact estimates">
              <Card><span className="metric-card__label">Indicative carbon value</span><strong className="metric-card__value">₹{result.pyrolysis.carbon_income.central.toFixed(0)}</strong><span className="metric-card__note">Range ₹{result.pyrolysis.carbon_income.low.toFixed(0)}–₹{result.pyrolysis.carbon_income.high.toFixed(0)}; not certified credits</span></Card>
              <Card><span className="metric-card__label">CO₂e avoided</span><strong className="metric-card__value">{result.pyrolysis.avoided_burning_kg_co2e.toFixed(1)} kg</strong><span className="metric-card__note">Screening estimate versus open burning</span></Card>
              <Card><span className="metric-card__label">Pollution avoided</span><strong className="metric-card__value">{result.pyrolysis.avoided_pm25_g.toFixed(0)} g PM2.5</strong><span className="metric-card__note">{result.pyrolysis.avoided_black_carbon_g.toFixed(1)} g black carbon</span></Card>
            </div>

            <details className="card card--subtle">
              <summary><strong>How this was calculated</strong></summary>
              <ul style={{ marginTop: 'var(--sp-3)' }}>
                {result.how_calculated.map((item) => <li key={item}>{item}</li>)}
              </ul>
              {result.pyrolysis.soil_dose_kg_per_acre != null && (
                <p><strong>Indicative soil dose:</strong> {result.pyrolysis.soil_dose_kg_per_acre.toFixed(0)} kg/acre for {result.pyrolysis.soil_type} soil.</p>
              )}
            </details>

            <hr className="divider" />

            {/* Images */}
            <div>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 'var(--sp-4)' }}>
                <h2 style={{ fontSize: 'var(--text-2xl)', margin: 0 }}>Field Imagery & Segmentation</h2>
                <span className="label label--success">Interactive Inspection</span>
              </div>
              <ImageViewer
                originalB64={result.original_image_b64}
                warpedB64={result.warped_image_b64}
                overlayB64={result.mask_overlay_b64}
                cardDetected={result.calibration.detected}
              />
            </div>

            <hr className="divider" />

            {/* Metrics */}
            <MetricDashboard
              segmentation={result.segmentation}
              spectral={result.spectral}
              pyrolysis={result.pyrolysis}
              imageQuality={result.image_quality}
            />

            <hr className="divider" />

            {/* Spectral chart */}
            <div>
              <SpectralChart
                bands={result.spectral.bands}
                moisture_content={result.spectral.moisture_content}
                lcr={result.spectral.lcr}
              />
            </div>

            <hr className="divider" />

            {/* Advisory */}
            <AdvisoryCard
              advisory={result.advisory}
              highCnFlag={result.pyrolysis.high_cn_flag}
            />

            <hr className="divider" />

            {/* PDF export */}
            <div className="card card--subtle" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 'var(--sp-4)' }}>
              <div>
                <h3 style={{ fontSize: 'var(--text-lg)' }}>Download Comprehensive Report</h3>
                <p style={{ fontSize: 'var(--text-sm)', color: 'var(--text-secondary)', maxWidth: '50ch' }}>
                  Generates an export PDF with high-resolution imagery, segmented residue masks, 
                  spectral band charts, pyrolysis yield bounds, and advisory disclaimers.
                </p>
                {pdfError && (
                  <div className="field__error" style={{ marginTop: 'var(--sp-2)' }} role="alert">
                    {pdfError}
                  </div>
                )}
              </div>
              <Button
                id="download-pdf-btn"
                className={pdfLoading ? 'btn--loading' : ''}
                onClick={handlePdfDownload}
                disabled={pdfLoading}
                aria-busy={pdfLoading}
              >
                {pdfLoading ? 'Generating PDF...' : 'Download PDF report'}
              </Button>
            </div>

            {/* Run again */}
            <div style={{ textAlign: 'center' }}>
              <button
                className="btn btn--outline"
                onClick={() => { setPageState('idle'); setResult(null); window.scrollTo({ top: 0, behavior: 'smooth' }); }}
              >
                Analyse another photo
              </button>
            </div>
          </div>
        </section>
      )}
    </div>
  );
};
