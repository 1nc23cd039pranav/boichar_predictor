/**
 * AnalyzePage.tsx - Field image upload, real-time pipeline tracker, and results view.
 */
import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { CaptureUploader } from '../components/CaptureUploader';
import { useAuth } from '../context/useAuth';
import { ImageViewer } from '../components/ImageViewer';
import { SpectralChart } from '../components/SpectralChart';
import { MetricDashboard } from '../components/MetricDashboard';
import { AdvisoryCard } from '../components/AdvisoryCard';
import { analyzeField, downloadReport } from '../api/api';
import type { AnalysisResponse } from '../types/analysis';
import { Container } from '../components/layout/Container';
import { Stack } from '../components/layout/Stack';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { Alert } from '../components/ui/Alert';

type PageState = 'idle' | 'loading' | 'done' | 'error';

interface PipelineStep {
  title: string;
  desc: string;
  icon: string;
}

const PIPELINE_STEPS: PipelineStep[] = [
  { title: 'Calibration & Perspective', desc: 'ID-1 card detection & px/cm scale', icon: '📐' },
  { title: 'Residue Segmentation', desc: 'ResNet-50 U-Net / HSV pixel cover estimation', icon: '🌿' },
  { title: 'Hyperspectral Profile', desc: '400–1000 nm reflectance & LCR proxy', icon: '🌈' },
  { title: 'Pyrolysis Thermodynamics', desc: 'Monte Carlo P10–P90 mass & CO₂e balance', icon: '🔥' },
  { title: 'Agronomic Rotation Plan', desc: 'LCR guardrail + AI/template crop advisory', icon: '🌱' },
];

export const AnalyzePage: React.FC = () => {
  const { user } = useAuth();
  const [pageState, setPageState] = useState<PageState>('idle');
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string>('');
  const [pdfLoading, setPdfLoading] = useState(false);
  const [pdfError, setPdfError] = useState<string>('');
  const [activeStep, setActiveStep] = useState<number>(0);
  const [elapsedSecs, setElapsedSecs] = useState<number>(0);

  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (pageState !== 'loading') return;
    const startTime = Date.now();
    const timerInterval = setInterval(() => {
      setElapsedSecs(Math.floor((Date.now() - startTime) / 1000));
    }, 250);
    const stepInterval = setInterval(() => {
      setActiveStep((prev) => (prev < PIPELINE_STEPS.length - 1 ? prev + 1 : prev));
    }, 700);

    return () => {
      clearInterval(timerInterval);
      clearInterval(stepInterval);
    };
  }, [pageState]);

  const handleImageReset = () => {
    abortRef.current?.abort();
    setResult(null);
    setPageState('idle');
    setErrorMsg('');
    setPdfError('');
  };

  const handleAnalyze = async (params: Parameters<typeof analyzeField>[0]) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setActiveStep(0);
    setElapsedSecs(0);
    setPageState('loading');
    setErrorMsg('');
    setResult(null);
    setPdfError('');

    try {
      const res = await analyzeField({ ...params, signal: controller.signal });
      setResult(res);
      try {
        sessionStorage.setItem(
          'biochar_last_analysis',
          JSON.stringify({
            crop: res.crop,
            detected_crop_variety: res.detected_crop_variety,
            residue_type: res.residue_type,
            detection_confidence: res.detection_confidence,
            visual_condition: res.visual_condition,
            scr_pct: Number((res.segmentation.scr * 100).toFixed(1)),
            moisture_pct: Number((res.spectral.moisture_content * 100).toFixed(1)),
            lcr: Number(res.spectral.lcr.toFixed(2)),
            dry_mass_kg: Number(res.pyrolysis.dry_mass_kg.toFixed(2)),
            biochar_yield_kg: Number(res.pyrolysis.biochar_yield.central.toFixed(2)),
            carbon_kg_co2e: Number(res.pyrolysis.carbon_sequestered_kg_co2e.toFixed(2)),
            recommended_crop: res.advisory.recommended_crop,
          })
        );
      } catch {
        // Ignore sessionStorage quota issues
      }
      setPageState('done');
      setTimeout(() => {
        document.getElementById('results-section')?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
    } catch (err) {
      if (controller.signal.aborted) {
        setPageState('idle');
        return;
      }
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
      <section className="section analysis-hero" style={{ paddingBottom: 'var(--sp-8)' }}>
        <Container>
          <div className="section-header analysis-hero__header">
            <div className="section-header__eyebrow">Field analysis / 01</div>
            <h1 className="section-header__title">Turn a field photo into a useful estimate.</h1>
            <p className="section-header__body">
              Upload or capture a field photo. AgriBiochar automatically identifies the crop variety and
              residue type, then estimates coverage, spectral proxies, biochar yield ranges, and rotation guidance.
            </p>
            <div className="hero-pills" aria-label="Analysis stages">
              <span><b>1</b> Upload / Capture</span>
              <span><b>2</b> Auto Crop Detection</span>
              <span><b>3</b> Interactive Insights</span>
            </div>
          </div>

          <Card className="analysis-form-card">
            <div className="analysis-form-card__intro">
              <div>
                <Badge variant="success">Start here</Badge>
                <h2>Field Details & Capture</h2>
              </div>
              <span className="analysis-form-card__required">Processed in memory; photos are not saved</span>
            </div>
            <CaptureUploader
              onSubmit={handleAnalyze}
              onImageChange={handleImageReset}
              loading={pageState === 'loading'}
              onCancel={handleCancel}
            />
          </Card>

          {pageState === 'loading' && (
            <div className="pipeline-tracker-box fade-in" role="status" aria-live="polite">
              <div className="pipeline-tracker-header">
                <div className="cluster">
                  <div className="loading-spinner" />
                  <div>
                    <h3 style={{ margin: 0 }}>Processing Estimation Pipeline…</h3>
                    <p className="text-xs text-secondary">
                      Executing computer vision, spectral reconstruction, and Monte Carlo yield calculations
                    </p>
                  </div>
                </div>
                <div className="pipeline-timer">Elapsed: {elapsedSecs}s</div>
              </div>

              <div className="progress-bar" style={{ marginBlock: 'var(--sp-4)' }}>
                <div
                  className="progress-bar__fill"
                  style={{ width: `${Math.min(95, ((activeStep + 1) / PIPELINE_STEPS.length) * 100)}%` }}
                />
              </div>

              <div className="pipeline-steps-list">
                {PIPELINE_STEPS.map((step, idx) => {
                  const isDone = idx < activeStep;
                  const isActive = idx === activeStep;
                  return (
                    <div
                      key={step.title}
                      className={`pipeline-step-item ${isDone ? 'pipeline-step-item--done' : ''} ${isActive ? 'pipeline-step-item--active' : ''}`}
                    >
                      <div className="pipeline-step-icon" aria-hidden="true">
                        {isDone ? '✓' : step.icon}
                      </div>
                      <div className="pipeline-step-info">
                        <div className="pipeline-step-name">{step.title}</div>
                        <div className="pipeline-step-desc">{step.desc}</div>
                      </div>
                      <div className="pipeline-step-status">
                        {isDone ? 'Complete' : isActive ? 'Running…' : 'Queued'}
                      </div>
                    </div>
                  );
                })}
              </div>

              <div style={{ textAlign: 'center', marginTop: 'var(--sp-4)' }}>
                <Button type="button" variant="outline" size="compact" onClick={handleCancel}>
                  Cancel analysis
                </Button>
              </div>
            </div>
          )}

          {pageState === 'error' && (
            <div style={{ marginTop: 'var(--sp-6)' }}>
              <Alert variant="danger" role="alert" title="Analysis failed.">
                <div className="stack stack--3">
                  <span>{errorMsg}</span>
                  <div>
                    <Button type="button" variant="outline" size="sm" onClick={() => setPageState('idle')}>
                      Try again
                    </Button>
                  </div>
                </div>
              </Alert>
            </div>
          )}
        </Container>
      </section>

      {pageState === 'done' && result && (
        <section id="results-section" className="section" style={{ paddingTop: 0 }}>
          <Container>
            <Stack gap={8}>
              {result.mode === 'demo' && (
                <Alert variant="info" role="status" title="Fallback segmentation mode:">
                  Trained ResNet-50 weights are not mounted on this server container; using multi-feature straw color &amp; LAB texture heuristics. Outputs remain indicative estimates only.
                </Alert>
              )}

              {(!result.is_crop_image || result.non_crop_warning) && (
                <Alert variant="warning" role="alert" title="Non-Crop / Low-Confidence Image Notice:">
                  {result.non_crop_warning ||
                    'This image may not depict clear post-harvest crop residue. Please upload a clearer daylight field photo for reliable estimates.'}
                </Alert>
              )}

              <div className="detected-crop-card" aria-label="Automatically detected crop variety">
                <div className="detected-crop-card__meta">
                  <span className="text-xs text-muted">Auto-Detected Crop Variety &amp; Residue</span>
                  <div className="detected-crop-card__title">
                    {result.detected_crop_variety}
                  </div>
                  <div className="text-sm text-secondary">
                    Residue morphology: <strong>{result.residue_type}</strong>
                    {result.visual_condition ? ` · ${result.visual_condition}` : ''}
                  </div>
                </div>
                <div className="detected-crop-card__badges">
                  <Badge variant={result.detection_confidence >= 0.7 ? 'success' : 'warning'}>
                    {(result.detection_confidence * 100).toFixed(0)}% match confidence
                  </Badge>
                  <Badge variant="secondary">{result.detection_source}</Badge>
                </div>
              </div>

              <Card variant="subtle" aria-label="Estimate confidence">
                <div className="split-row" style={{ alignItems: 'flex-start' }}>
                  <div className="stack stack--2">
                    <div className="cluster">
                      <Badge variant={result.confidence_level === 'High' ? 'success' : 'warning'}>
                        {result.confidence_level} confidence
                      </Badge>
                      {result.classification && (
                        <Badge variant={result.classification.is_supported ? 'success' : 'secondary'}>
                          Local ID: {result.classification.predicted_category.replaceAll('_', ' ')} (
                          {(result.classification.confidence * 100).toFixed(0)}%)
                        </Badge>
                      )}
                      {result.detections && result.detections.available && result.detections.instance_count > 0 && (
                        <Badge variant="info">
                          YOLO boxes: {result.detections.instance_count}
                        </Badge>
                      )}
                    </div>
                    <h2 style={{ fontSize: 'var(--text-xl)' }}>
                      Estimated biochar: {result.pyrolysis.biochar_yield.low.toFixed(1)}–
                      {result.pyrolysis.biochar_yield.high.toFixed(1)} kg
                    </h2>
                    <p className="text-sm text-secondary">
                      Central estimate: {result.pyrolysis.biochar_yield.central.toFixed(2)} kg. Estimates are not laboratory measurements.
                    </p>
                  </div>

                  <Button
                    variant="outline"
                    type="button"
                    size="sm"
                    onClick={() => {
                      if (!('speechSynthesis' in window)) return;
                      window.speechSynthesis.cancel();
                      window.speechSynthesis.speak(
                        new SpeechSynthesisUtterance(
                          `Estimated biochar yield is between ${result.pyrolysis.biochar_yield.low.toFixed(1)} and ${result.pyrolysis.biochar_yield.high.toFixed(1)} kilograms.`
                        )
                      );
                    }}
                    aria-label="Listen to the estimate"
                  >
                    Listen
                  </Button>
                </div>

                <ul style={{ marginTop: 'var(--sp-4)', paddingLeft: '1.25rem', color: 'var(--text-secondary)' }}>
                  {result.confidence_reasons.map((reason) => (
                    <li key={reason} className="text-sm">
                      {reason}
                    </li>
                  ))}
                </ul>
              </Card>

              <div className="metrics-grid" aria-label="Impact estimates">
                <div className="metric-card">
                  <span className="metric-card__label">Indicative carbon value</span>
                  <strong className="metric-card__value">₹{result.pyrolysis.carbon_income.central.toFixed(0)}</strong>
                  <span className="metric-card__note">
                    Range ₹{result.pyrolysis.carbon_income.low.toFixed(0)}–₹{result.pyrolysis.carbon_income.high.toFixed(0)}; not certified credits
                  </span>
                </div>
                <div className="metric-card">
                  <span className="metric-card__label">CO₂e avoided</span>
                  <strong className="metric-card__value">{result.pyrolysis.avoided_burning_kg_co2e.toFixed(1)} kg</strong>
                  <span className="metric-card__note">Screening estimate versus open burning</span>
                </div>
                <div className="metric-card">
                  <span className="metric-card__label">Pollution avoided</span>
                  <strong className="metric-card__value">{result.pyrolysis.avoided_pm25_g.toFixed(0)} g PM2.5</strong>
                  <span className="metric-card__note">
                    {result.pyrolysis.avoided_black_carbon_g.toFixed(1)} g black carbon
                  </span>
                </div>
              </div>

              <details className="card card--subtle">
                <summary style={{ cursor: 'pointer', fontWeight: 600 }}>How this was calculated</summary>
                <ul style={{ marginTop: 'var(--sp-3)', paddingLeft: '1.25rem' }}>
                  {result.how_calculated.map((item) => (
                    <li key={item} className="text-sm text-secondary">
                      {item}
                    </li>
                  ))}
                </ul>
                {result.pyrolysis.soil_dose_kg_per_acre != null && (
                  <p className="text-sm" style={{ marginTop: 'var(--sp-3)' }}>
                    <strong>Indicative soil dose:</strong> {result.pyrolysis.soil_dose_kg_per_acre.toFixed(0)} kg/acre
                    for {result.pyrolysis.soil_type} soil.
                  </p>
                )}
              </details>

              <hr className="divider" />

              <div className="stack stack--4">
                <div className="split-row">
                  <h2 style={{ fontSize: 'var(--text-2xl)' }}>Field Imagery & Segmentation</h2>
                  <Badge variant="success">Interactive Inspection</Badge>
                </div>
                <ImageViewer
                  originalB64={result.original_image_b64}
                  warpedB64={result.warped_image_b64}
                  overlayB64={result.mask_overlay_b64}
                  cardDetected={result.calibration.detected}
                />
              </div>

              <hr className="divider" />

              <MetricDashboard
                segmentation={result.segmentation}
                spectral={result.spectral}
                pyrolysis={result.pyrolysis}
                imageQuality={result.image_quality}
              />

              <hr className="divider" />

              <SpectralChart
                bands={result.spectral.bands}
                moisture_content={result.spectral.moisture_content}
                lcr={result.spectral.lcr}
              />

              <hr className="divider" />

              <AdvisoryCard
                key={`${result.detected_crop_variety}-${result.segmentation.scr.toFixed(4)}-${result.pyrolysis.biochar_yield.central.toFixed(3)}`}
                advisory={result.advisory}
                highCnFlag={result.pyrolysis.high_cn_flag}
                pyrolysis={result.pyrolysis}
                detectedVariety={result.detected_crop_variety}
              />

              <Card variant="subtle">
                <div className="split-row">
                  <div>
                    <h3>Have Follow-Up Farm Questions in Any Language?</h3>
                    <p className="text-sm text-secondary">
                      Open your Personal Farm Chat to discuss this scan, soil preparation, irrigation, pests, or crop rotation in English, हिन्दी, ਪੰਜਾਬੀ, and more.
                    </p>
                  </div>
                  <Link to={user ? '/farm-chat' : '/login'} className="btn btn--outline">
                    {user ? 'Ask Personal Farm Chat →' : 'Sign in for Farm Chat →'}
                  </Link>
                </div>
              </Card>

              <hr className="divider" />

              <Card variant="subtle">
                <div className="split-row">
                  <div>
                    <h3>Download Comprehensive Report</h3>
                    <p className="text-sm text-secondary">
                      Exports a vector PDF with captured field views, residue overlays, spectral charts, yield ranges, and disclaimers.
                    </p>
                    {pdfError && (
                      <div className="field__error" style={{ marginTop: 8 }} role="alert">
                        {pdfError}
                      </div>
                    )}
                  </div>
                  <Button id="download-pdf-btn" loading={pdfLoading} onClick={handlePdfDownload}>
                    {pdfLoading ? 'Generating PDF…' : 'Download PDF report'}
                  </Button>
                </div>
              </Card>

              <div style={{ textAlign: 'center' }}>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    setPageState('idle');
                    setResult(null);
                    window.scrollTo({ top: 0, behavior: 'smooth' });
                  }}
                >
                  Analyse another photo
                </Button>
              </div>
            </Stack>
          </Container>
        </section>
      )}
    </div>
  );
};
