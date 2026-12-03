/**
 * api.ts - API client for the backend.
 * Supports both VITE_API_URL and VITE_BACKEND_URL with automatic trailing slash removal.
 */

import type { AnalysisResponse } from '../types/analysis';

const rawBase = (
  import.meta.env.VITE_API_URL ||
  import.meta.env.VITE_BACKEND_URL ||
  'http://localhost:8000'
).trim();

export const API_BASE = rawBase.replace(/\/+$/, '');

function formatFetchError(err: unknown): Error {
  if (err instanceof DOMException && err.name === 'AbortError') {
    return new Error('Analysis cancelled.');
  }
  if (err instanceof TypeError && err.message.toLowerCase().includes('fetch')) {
    return new Error(
      `Failed to connect to backend (${API_BASE}). If your backend is on Render free tier, it may take 40–60 seconds to wake up. Please check your backend URL and try again.`
    );
  }
  return err instanceof Error ? err : new Error(String(err));
}

export async function analyzeField(params: {
  image: File;
  crop?: string;
  area_m2?: number;
  stubble_height?: number;
  moisture_override?: number;
  pyrolysis_temperature_c?: number;
  kiln_type?: 'retort' | 'kontiki' | 'batch';
  next_crop?: string;
  language?: string;
  signal?: AbortSignal;
}): Promise<AnalysisResponse> {
  const form = new FormData();
  form.append('image', params.image);
  if (params.crop && params.crop !== 'auto') {
    form.append('crop', params.crop);
  }
  form.append('area_m2', String(params.area_m2 ?? 1));
  if (params.stubble_height != null) form.append('stubble_height', String(params.stubble_height));
  if (params.moisture_override != null) form.append('moisture_override', String(params.moisture_override));
  if (params.pyrolysis_temperature_c != null) form.append('pyrolysis_temperature_c', String(params.pyrolysis_temperature_c));
  if (params.kiln_type != null) form.append('kiln_type', params.kiln_type);
  if (params.next_crop != null) form.append('next_crop', params.next_crop);
  if (params.language != null) form.append('language', params.language);

  let res: Response;
  const token = (() => {
    try {
      return localStorage.getItem('agri_token');
    } catch {
      return null;
    }
  })();
  try {
    res = await fetch(`${API_BASE}/api/analyze`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      body: form,
      signal: params.signal,
    });
  } catch (err) {
    throw formatFetchError(err);
  }

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw Object.assign(new Error(err.detail ?? 'Analysis failed'), { status: res.status });
  }
  return res.json() as Promise<AnalysisResponse>;
}

export async function downloadReport(analysis: AnalysisResponse): Promise<void> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api/report`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ analysis, include_spectral_chart: true }),
    });
  } catch (err) {
    throw formatFetchError(err);
  }

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw Object.assign(new Error(err.detail ?? 'Report generation failed'), { status: res.status });
  }

  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'biochar_report.pdf';
  a.click();
  URL.revokeObjectURL(url);
}

export async function checkHealth(): Promise<{ status: string; version: string }> {
  try {
    const res = await fetch(`${API_BASE}/health`);
    return await res.json();
  } catch (err) {
    throw formatFetchError(err);
  }
}
