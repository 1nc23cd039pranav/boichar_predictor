/**
 * AnalyzePage.tsx
 * 
 * Main analysis page: upload form + results display.
 * Implements skeleton loaders, error states, card-not-detected state,
 * cancel option, and PDF export.
 */
import React, { useRef, useState } from 'react';
import { CaptureUploader } from '../components/CaptureUploader';
import { ImageViewer }     from '../components/ImageViewer';
import { SpectralChart }   from '../components/SpectralChart';
import { MetricDashboard } from '../components/MetricDashboard';
import { AdvisoryCard }    from '../components/AdvisoryCard';
import { analyzeField, downloadReport } from '../api/api';
import type { AnalysisResponse } from '../types/analysis';

type PageState = 'idle' | 'loading' | 'done' | 'error';

export const AnalyzePage: React.FC = () => {
  const [pageState,    setPageState]    = useState<PageState>('idle');
  const [result,       setResult]       = useState<AnalysisResponse | null>(null);
  const [errorMsg,     setErrorMsg]     = useState<string>('');
  const [pdfLoading,   setPdfLoading]   = useState(false);
  const [pdfError,     setPdfError]     = useState<string>('');
  const abortRef = useRef<AbortController | null>(null);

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
      <section className="section" style={{ paddingBottom: 'var(--sp-8)' }}>
        <div className="container">
          <div className="section-header">
            <div className="section-header__eyebrow">Field analysis</div>
            <h1 className="section-header__title">
              From a field photo to a biochar estimate
            </h1>
            <p className="section-header__body">
              Upload a smartphone photograph of a crop-residue plot with a standard ID card for scale.
              The platform detects the residue, reconstructs a spectral estimate, computes biochar yield,
              and generates a crop rotation advisory. All outputs are estimates — see the Accuracy page for details.
            </p>
          </div>

          {/* Upload form */}
          <div className="card">
            <CaptureUploader
              onSubmit={handleAnalyze}
              loading={pageState === 'loading'}
              onCancel={handleCancel}
            />
          </div>

          {/* Loading state */}
          {pageState === 'loading' && (
            <div style={{ marginTop: 'var(--sp-8)' }}>
              <div className="progress-bar progress-bar--indeterminate" style={{ marginBottom: 'var(--sp-6)' }}>
                <div className="progress-bar__fill" />
              </div>
              <div className="stack stack--4">
                <div className="skeleton" style={{ height: 200, borderRadius: 'var(--radius-lg)' }} aria-hidden="true" />
                <div className="metrics-grid">
                  {[...Array(6)].map((_, i) => (
                    <div key={i} className="skeleton" style={{ height: 100 }} aria-hidden="true" />
                  ))}
                </div>
                <div className="skeleton" style={{ height: 280 }} aria-hidden="true" />
              </div>
              <p style={{ marginTop: 'var(--sp-4)', fontSize: 'var(--text-sm)', color: 'var(--text-muted)' }}>
                Running analysis pipeline — calibration, segmentation, spectral reconstruction, and advisory. This may take 5–15 seconds.
              </p>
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
              <h2 style={{ fontSize: 'var(--text-2xl)', marginBottom: 'var(--sp-4)' }}>Field images</h2>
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
                <h3 style={{ fontSize: 'var(--text-lg)' }}>Download report</h3>
                <p style={{ fontSize: 'var(--text-sm)', color: 'var(--text-secondary)', maxWidth: '50ch' }}>
                  Generates a PDF with all metrics, the spectral chart, the advisory, and a
                  prominent disclaimer. Not a validated agronomic prescription.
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
