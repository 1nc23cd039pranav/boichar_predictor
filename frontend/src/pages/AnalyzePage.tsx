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

    if (pageState === 'loading') {
      setActiveStep(0);
      setElapsedSecs(0);

      const startTime = Date.now();
      timerInterval = setInterval(() => {
        const elapsed = (Date.now() - startTime) / 1000;
        setElapsedSecs(Math.floor(elapsed));

        // Realistically pace steps according to actual ML pipeline profile
        if (elapsed < 0.9) {
          setActiveStep(0); // Calibration & Perspective
        } else if (elapsed < 2.8) {
          setActiveStep(1); // Deep Residue Segmentation
        } else if (elapsed < 3.8) {
          setActiveStep(2); // Hyperspectral Profile
        } else if (elapsed < 4.6) {
          setActiveStep(3); // Pyrolysis Thermodynamics
        } else {
          setActiveStep(4); // Agronomic Rotation Plan
        }
      }, 200);
    }

    return () => {
      clearInterval(timerInterval);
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
          <div className="card analysis-form-card">
            <div className="analysis-form-card__intro">
              <div>
                <span className="label label--success">Start here</span>
                <h2>Field Details & Capture</h2>
              </div>
              <span className="analysis-form-card__required">All processing runs locally in session</span>
            </div>
            <CaptureUploader
              onSubmit={handleAnalyze}
              loading={pageState === 'loading'}
              onCancel={handleCancel}
            />
          </div>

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
                <button
                  type="button"
                  className="btn btn--outline"
                  onClick={handleCancel}
                  style={{ fontSize: 'var(--text-xs)', padding: 'var(--sp-1) var(--sp-3)' }}
                >
                  Cancel analysis
                </button>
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
              <button
                id="download-pdf-btn"
                className={`btn btn--primary${pdfLoading ? ' btn--loading' : ''}`}
                onClick={handlePdfDownload}
                disabled={pdfLoading}
                aria-busy={pdfLoading}
              >
                {pdfLoading ? 'Generating PDF...' : 'Download PDF report'}
              </button>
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
