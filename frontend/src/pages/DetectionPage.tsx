/**
 * DetectionPage.tsx - Phase 3A: YOLO11 Crop / Residue / Weed Object Detection.
 */
import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { API_BASE } from '../api/api';
import type { DetectionBox } from '../types/analysis';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Alert } from '../components/ui/Alert';
import { EmptyState } from '../components/ui/EmptyState';
import { FormField } from '../components/ui/FormField';

interface DetectResponse {
  available: boolean;
  model_used: string;
  instance_count: number;
  detections: DetectionBox[];
  elapsed_ms: number;
  note: string;
  image_b64?: string;
}

export const DetectionPage: React.FC = () => {
  const [file, setFile] = useState<File | null>(null);
  const [conf, setConf] = useState(0.25);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<DetectResponse | null>(null);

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
      form.append('conf', String(conf));
      const res = await fetch(`${API_BASE}/api/detect`, { method: 'POST', body: form });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Detection failed' }));
        throw new Error(err.detail || 'Detection failed');
      }
      setResult((await res.json()) as DetectResponse);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Detection failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Computer Vision / Phase 3A"
          title="Residue & Field Object Detection"
          description="Run Ultralytics YOLO11n bounding-box inference across crop, weed, straw residue, and background objects."
        />

        <div style={{ marginBottom: 'var(--sp-6)' }}>
          <Alert variant="warning" title="Experimental baseline disclosure:">
            The current host YOLO11n checkpoint was trained as a 1-epoch baseline (mAP@50 = 0.0281). Treat detections as
            experimental spatial indicators pending full GPU training.
          </Alert>
        </div>

        <div className="two-col-layout">
          <Card className="stack stack--4">
            <form onSubmit={handleSubmit} className="calc-form">
              <FormField id="det-image" label="Upload Field Image (JPEG / PNG)">
                <input
                  id="det-image"
                  type="file"
                  accept="image/jpeg,image/png"
                  className="field__input"
                  onChange={(e) => {
                    setFile(e.target.files?.[0] ?? null);
                    setResult(null);
                  }}
                />
              </FormField>

              <FormField id="det-conf" label={`Confidence Threshold: ${(conf * 100).toFixed(0)}%`}>
                <input
                  id="det-conf"
                  type="range"
                  className="field__input field__input--range"
                  min="0.10"
                  max="0.80"
                  step="0.05"
                  value={conf}
                  onChange={(e) => setConf(Number(e.target.value))}
                />
              </FormField>

              <Button type="submit" fullWidth loading={loading}>
                {loading ? 'Running YOLO11n…' : 'Detect Residue Objects'}
              </Button>
            </form>
          </Card>

          <div className="results-stack">
            {result ? (
              <Card className="stack stack--4">
                <div className="split-row">
                  <h2 className="card__title">Detected Regions ({result.instance_count})</h2>
                  <div className="cluster">
                    <Badge variant={result.available ? 'success' : 'warning'}>{result.model_used}</Badge>
                    <Badge variant="secondary">{result.elapsed_ms.toFixed(0)} ms</Badge>
                  </div>
                </div>

                {result.image_b64 && (
                  <div className="bbox-stage">
                    <img
                      src={`data:image/jpeg;base64,${result.image_b64}`}
                      alt="Object detection canvas"
                      className="bbox-stage__img"
                    />
                    <svg className="bbox-stage__svg" viewBox="0 0 1000 1000" preserveAspectRatio="none">
                      {result.detections.map((box, idx) => {
                        const [x1, y1, x2, y2] = box.bbox_norm;
                        const x = x1 * 1000;
                        const y = y1 * 1000;
                        const w = Math.max(4, (x2 - x1) * 1000);
                        const h = Math.max(4, (y2 - y1) * 1000);
                        return (
                          <g key={`${box.class_name}-${idx}`}>
                            <rect
                              x={x}
                              y={y}
                              width={w}
                              height={h}
                              fill="rgba(47, 98, 64, 0.12)"
                              stroke="#22c55e"
                              strokeWidth="4"
                            />
                            <text
                              x={x + 6}
                              y={Math.max(24, y - 6)}
                              fill="#ffffff"
                              stroke="#0f172a"
                              strokeWidth="3"
                              paintOrder="stroke"
                              fontSize="24"
                              fontWeight="700"
                            >
                              {box.class_name} {(box.confidence * 100).toFixed(0)}%
                            </text>
                          </g>
                        );
                      })}
                    </svg>
                  </div>
                )}

                {result.detections.length > 0 ? (
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>#</th>
                          <th>Class</th>
                          <th>Confidence</th>
                          <th>Box [x1, y1, x2, y2]</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.detections.map((d, i) => (
                          <tr key={i}>
                            <td>{i + 1}</td>
                            <td>{d.class_name}</td>
                            <td>{(d.confidence * 100).toFixed(1)}%</td>
                            <td className="text-xs">[{d.bbox_norm.map((v) => v.toFixed(2)).join(', ')}]</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <Alert variant="info">
                    No detections above {(conf * 100).toFixed(0)}% confidence. Try lowering the threshold slider.
                  </Alert>
                )}

                <p className="text-xs text-muted">{result.note}</p>
              </Card>
            ) : (
              <EmptyState
                icon="📦"
                title="Bounding-box output appears here"
                description="Upload a photo and adjust confidence threshold to inspect detected crops, weeds, and straw clusters."
              />
            )}
          </div>
        </div>
      </Container>
    </div>
  );
};
