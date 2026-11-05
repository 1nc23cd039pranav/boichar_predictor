/**
 * api.ts - API client for the backend.
 * Supports both VITE_API_URL and VITE_BACKEND_URL with automatic trailing slash removal.
 */

import type { AnalysisResponse } from '../types/analysis';

// Accept either VITE_API_URL or VITE_BACKEND_URL, and strip any trailing slash
const rawBase = (
  import.meta.env.VITE_API_URL ||
  import.meta.env.VITE_BACKEND_URL ||
  'http://localhost:8000'
).trim();

export const API_BASE = rawBase.replace(/\/+$/, '');

function formatFetchError(err: unknown): Error {
  if (err instanceof TypeError && err.message.toLowerCase().includes('fetch')) {
    return new Error(
      `Failed to connect to backend (${API_BASE}). If your backend is on Render free tier, it may take 40–60 seconds to wake up. Please check your backend URL and try again.`
    );
  }
  return err instanceof Error ? err : new Error(String(err));
}

export async function analyzeField(params: {
  image: File;
  crop: string;
  area_m2: number;
  stubble_height?: number;
  moisture_override?: number;
  pyrolysis_temperature_c?: number;
  kiln_type?: 'retort' | 'kontiki' | 'batch';
  residue_density_kg_m3?: number;
  carbon_price_inr_per_tco2e?: number;
  soil_type?: 'red' | 'black' | 'sandy' | 'loamy';
  soil_ph?: number;
  next_crop?: string;
}): Promise<AnalysisResponse> {
  const form = new FormData();
  form.append('image', params.image);
  form.append('crop', params.crop);
  form.append('area_m2', String(params.area_m2));
  if (params.stubble_height != null)    form.append('stubble_height', String(params.stubble_height));
  if (params.moisture_override != null) form.append('moisture_override', String(params.moisture_override));
  if (params.pyrolysis_temperature_c != null) form.append('pyrolysis_temperature_c', String(params.pyrolysis_temperature_c));
  if (params.kiln_type != null) form.append('kiln_type', params.kiln_type);
  if (params.residue_density_kg_m3 != null) form.append('residue_density_kg_m3', String(params.residue_density_kg_m3));
  if (params.carbon_price_inr_per_tco2e != null) form.append('carbon_price_inr_per_tco2e', String(params.carbon_price_inr_per_tco2e));
  if (params.soil_type != null) form.append('soil_type', params.soil_type);
  if (params.soil_ph != null) form.append('soil_ph', String(params.soil_ph));
  if (params.next_crop != null) form.append('next_crop', params.next_crop);

  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api/analyze`, {
      method: 'POST',
      body: form,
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
  const url  = URL.createObjectURL(blob);
  const a    = document.createElement('a');
  a.href     = url;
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
