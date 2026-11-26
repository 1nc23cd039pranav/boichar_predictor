/**
 * SegmentationPage.tsx - Phase 3B: Standalone ResNet-50 U-Net / HSV Residue Segmentation.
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

interface SegmentResponse {
  scr: number;
  residue_pct: number;
  model_used: string;
  mode: string;
  elapsed_ms: number;
  original_b64: string;
  overlay_b64: string;
  mask_b64: string;
  limitation: string;
}

export const SegmentationPage: React.FC = () => {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<SegmentResponse | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      toast.error('Please upload an image first.');
      return;
    }
    setLoading(true);
    try {
      const form = new FormData();
      form.append('image', file);
      const res = await fetch(`${API_BASE}/api/segment`, { method: 'POST', body: form });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Segmentation failed' }));
        throw new Error(err.detail || 'Segmentation failed');
      }
      setResult((await res.json()) as SegmentResponse);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Segmentation failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Computer Vision / Phase 3B"
          title="Residue Pixel Segmentation"
          description="Inspect binary residue masks, Soil Cover Ratio (SCR), overlay highlights, and scale calibration caveats."
        />

        <div className="two-col-layout">
          <Card className="stack stack--4">
            <form onSubmit={handleSubmit} className="calc-form">
              <FormField id="seg-image" label="Upload Stubble / Residue Image (JPEG / PNG)">
                <input
                  id="seg-image"
                  type="file"
                  accept="image/jpeg,image/png"
                  className="field__input"
                  onChange={(e) => {
                    setFile(e.target.files?.[0] ?? null);
                    setResult(null);
                  }}
                />
              </FormField>

              <Button type="submit" fullWidth loading={loading}>
                {loading ? 'Segmenting Pixels…' : 'Run Segmentation Mask'}
              </Button>
            </form>
          </Card>

          <div className="results-stack">
            {result ? (
              <div className="stack stack--4">
                <Card className="stack stack--4">
                  <div className="split-row">
                    <div>
                      <span className="text-xs text-muted">Estimated Surface Coverage</span>
                      <h2 style={{ fontSize: 'var(--text-2xl)' }}>{result.residue_pct.toFixed(1)}% SCR</h2>
                    </div>
                    <div className="cluster">
                      <Badge variant={result.mode === 'full' ? 'success' : 'warning'}>
                        {result.mode === 'full' ? 'ResNet-50 U-Net' : 'HSV Fallback'}
                      </Badge>
                      <Badge variant="secondary">{result.elapsed_ms.toFixed(0)} ms</Badge>
                    </div>
                  </div>

                  <div className="image-viewer">
                    <div className="image-viewer__item">
                      <img
                        className="image-viewer__img"
                        src={`data:image/jpeg;base64,${result.original_b64}`}
                        alt="Original input"
                      />
                      <div className="image-viewer__caption">1. Original Capture</div>
                    </div>
                    <div className="image-viewer__item">
                      <img
                        className="image-viewer__img"
                        src={`data:image/jpeg;base64,${result.mask_b64}`}
                        alt="Binary residue mask"
                      />
                      <div className="image-viewer__caption">2. Binary Mask</div>
                    </div>
                    <div className="image-viewer__item">
                      <img
                        className="image-viewer__img"
                        src={`data:image/jpeg;base64,${result.overlay_b64}`}
                        alt="Segmented residue overlay"
                      />
                      <div className="image-viewer__caption">3. Green Overlay ({result.residue_pct.toFixed(1)}%)</div>
                    </div>
                  </div>

                  <Alert variant="info" role="note" title="Segmentation boundary:">
                    {result.limitation}
                  </Alert>
                </Card>
              </div>
            ) : (
              <EmptyState
                icon="🧩"
                title="Segmentation views appear here"
                description="Compare original image, binary foreground mask, and green residue overlay."
              />
            )}
          </div>
        </div>
      </Container>
    </div>
  );
};
