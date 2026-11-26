/**
 * ClassificationPage.tsx - Phase 2: EfficientNet-B0 Agricultural Residue Classifier.
 */
import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { API_BASE } from '../api/api';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Alert } from '../components/ui/Alert';
import { EmptyState } from '../components/ui/EmptyState';
import { FormField } from '../components/ui/FormField';

interface AltPrediction {
  category: string;
  confidence: number;
}

interface ClassifyResponse {
  predicted_category: string;
  confidence: number;
  is_supported: boolean;
  alternatives: AltPrediction[];
  model_version: string;
  threshold: number;
  timestamp: string;
  note: string;
  image_b64?: string;
}

export const ClassificationPage: React.FC = () => {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [threshold, setThreshold] = useState(0.45);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ClassifyResponse | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0] ?? null;
    setFile(selected);
    setResult(null);
    if (selected) {
      setPreviewUrl(URL.createObjectURL(selected));
    } else {
      setPreviewUrl(null);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      toast.error('Please upload a field or residue image first.');
      return;
    }
    setLoading(true);
    try {
      const form = new FormData();
      form.append('image', file);
      form.append('confidence_threshold', String(threshold));
      const res = await fetch(`${API_BASE}/api/classify`, { method: 'POST', body: form });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Classification failed' }));
        throw new Error(err.detail || 'Classification failed');
      }
      setResult((await res.json()) as ClassifyResponse);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Classification failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Computer Vision / Phase 2"
          title="Agricultural Residue Classification"
          description="Identify rice straw, wheat straw, maize stover, sugarcane trash, rice husk, or reject low-confidence unsupported imagery via EfficientNet-B0."
        />

        <div className="two-col-layout">
          <Card className="stack stack--4">
            <form onSubmit={handleSubmit} className="calc-form">
              <FormField id="cls-image" label="Upload Field or Residue Photo (JPEG / PNG)">
                <input
                  id="cls-image"
                  type="file"
                  accept="image/jpeg,image/png"
                  className="field__input"
                  onChange={handleFileChange}
                />
              </FormField>

              <FormField
                id="cls-threshold"
                label={`Unknown Rejection Threshold: ${(threshold * 100).toFixed(0)}%`}
                hint="Predictions below this softmax probability are safely flagged as unknown/unsupported."
              >
                <input
                  id="cls-threshold"
                  type="range"
                  className="field__input field__input--range"
                  min="0.20"
                  max="0.85"
                  step="0.05"
                  value={threshold}
                  onChange={(e) => setThreshold(Number(e.target.value))}
                />
              </FormField>

              {previewUrl && (
                <div className="bbox-stage">
                  <img src={previewUrl} alt="Uploaded residue preview" className="bbox-stage__img" />
                </div>
              )}

              <Button type="submit" fullWidth loading={loading}>
                {loading ? 'Classifying…' : 'Classify Residue Image'}
              </Button>
            </form>
          </Card>

          <div className="results-stack">
            {result ? (
              <Card className="stack stack--4">
                <div className="split-row">
                  <div>
                    <span className="text-xs text-muted">Predicted Residue Class</span>
                    <h2 style={{ fontSize: 'var(--text-2xl)', textTransform: 'capitalize' }}>
                      {result.predicted_category.replaceAll('_', ' ')}
                    </h2>
                  </div>
                  <Badge variant={result.is_supported ? 'success' : 'warning'}>
                    {result.is_supported
                      ? `Confidence ${(result.confidence * 100).toFixed(1)}%`
                      : `Below threshold (${(result.confidence * 100).toFixed(1)}%)`}
                  </Badge>
                </div>

                {!result.is_supported && (
                  <Alert variant="warning" title="Unsupported or ambiguous image:">
                    Top probability fell below {(result.threshold * 100).toFixed(0)}%, so the classifier flagged it as
                    unknown rather than forcing an inaccurate crop class.
                  </Alert>
                )}

                <div className="stack stack--2">
                  <h3 className="card__title">Top-3 Probability Distribution</h3>
                  {result.alternatives.map((alt) => (
                    <div key={alt.category} className="shap-bar-row">
                      <span className="text-sm" style={{ textTransform: 'capitalize' }}>
                        {alt.category.replaceAll('_', ' ')}
                      </span>
                      <div className="shap-bar-track">
                        <div
                          className="shap-bar-fill"
                          style={{ width: `${Math.min(100, alt.confidence * 100)}%` }}
                        />
                      </div>
                      <span className="text-sm">{(alt.confidence * 100).toFixed(1)}%</span>
                    </div>
                  ))}
                </div>

                <dl className="detail-list">
                  <dt>Model Version</dt>
                  <dd>{result.model_version}</dd>
                  <dt>Evaluated At</dt>
                  <dd>{new Date(result.timestamp).toLocaleString()}</dd>
                </dl>

                <Alert variant="info" role="note">
                  {result.note || 'Trained on cropped Roboflow Agriculture Waste Valorization (CC BY 4.0) patches.'}
                </Alert>
              </Card>
            ) : (
              <EmptyState
                icon="🌾"
                title="Upload a photo to classify"
                description="EfficientNet-B0 outputs the predicted category, confidence score, and top-3 alternative probabilities."
              />
            )}
          </div>
        </div>
      </Container>
    </div>
  );
};
