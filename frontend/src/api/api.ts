/**
 * api.ts - API client for the backend.
 */

import type { AnalysisResponse } from '../types/analysis';

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

export async function analyzeField(params: {
  image: File;
  crop: string;
  area_m2: number;
  stubble_height?: number;
  moisture_override?: number;
}): Promise<AnalysisResponse> {
  const form = new FormData();
  form.append('image', params.image);
  form.append('crop', params.crop);
  form.append('area_m2', String(params.area_m2));
  if (params.stubble_height != null)    form.append('stubble_height', String(params.stubble_height));
  if (params.moisture_override != null) form.append('moisture_override', String(params.moisture_override));

  const res = await fetch(`${API_BASE}/api/analyze`, {
    method: 'POST',
    body: form,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw Object.assign(new Error(err.detail ?? 'Analysis failed'), { status: res.status });
  }
  return res.json() as Promise<AnalysisResponse>;
}

export async function downloadReport(analysis: AnalysisResponse): Promise<void> {
  const res = await fetch(`${API_BASE}/api/report`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ analysis, include_spectral_chart: true }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw Object.assign(new Error(err.detail ?? 'Report generation failed'), { status: res.status });
  }

  const blob = await res.blob();
  const url  = URL.createObjectURL(blob);
  const a    = document.createElement('a');
  a.href     = url;
  a.download = 'biochar_report.pdf';
  a.click();
  URL.revokeObjectURL(url);
}

export async function checkHealth(): Promise<{ status: string; version: string }> {
  const res = await fetch(`${API_BASE}/health`);
  return res.json();
}
