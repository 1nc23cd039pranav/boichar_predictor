import type { ReactNode } from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ThemeProvider } from '../context/ThemeContext';
import { AuthProvider } from '../context/AuthContext';
import { Nav } from '../components/Nav';
import { Footer } from '../components/layout/Footer';
import { LoginPage } from '../pages/LoginPage';
import { RegisterPage } from '../pages/RegisterPage';
import { YieldPredictorPage } from '../pages/YieldPredictorPage';
import { ClassificationPage } from '../pages/ClassificationPage';
import { SimulatorPage } from '../pages/SimulatorPage';
import { CaptureUploader } from '../components/CaptureUploader';
import { ImageViewer } from '../components/ImageViewer';
import { AdminResearchPage } from '../pages/AdminResearchPage';
import { AccuracyPage } from '../pages/AccuracyPage';
import { FarmChatPage } from '../pages/FarmChatPage';

function wrap(ui: ReactNode) {
  return (
    <ThemeProvider>
      <AuthProvider>
        <MemoryRouter>{ui}</MemoryRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

describe('AgriBiochar Intelligence Core UI', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve({
          ok: true,
          json: () => Promise.resolve([]),
        } as Response)
      )
    );
  });

  it('renders responsive navbar with brand, no Modules menu, no Economics link, and no Assistant link', () => {
    render(wrap(<Nav />));
    expect(screen.getByText(/AgriBiochar/i)).toBeInTheDocument();
    expect(screen.getAllByText('Analyze').length).toBeGreaterThan(0);
    expect(screen.queryByText('Modules')).not.toBeInTheDocument();
    expect(screen.queryByText('Economics')).not.toBeInTheDocument();
    expect(screen.queryByText('Assistant')).not.toBeInTheDocument();
  });

  it('renders Footer without Accuracy & Limits or Admin link', () => {
    render(wrap(<Footer />));
    expect(screen.getByText('Methodology')).toBeInTheDocument();
    expect(screen.queryByText(/Accuracy & Limits/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Admin$/i)).not.toBeInTheDocument();
  });

  it('renders Farmers-only registration with Region and optional Phone options and no Researcher or Admin role options', () => {
    render(wrap(<RegisterPage />));
    expect(screen.getByRole('heading', { name: /Create Farmer Account/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/Phone number \(optional\)/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Region \/ State/i)).toBeInTheDocument();
    expect(screen.queryByText(/^Researcher$/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Admin$/i)).not.toBeInTheDocument();
  });

  it('renders Biochar Yield Predictor form with feedstock choices and submit action', () => {
    render(wrap(<YieldPredictorPage />));
    expect(screen.getByText(/Biochar Yield Predictor/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Feedstock Residue/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Predict Biochar Yield/i })).toBeInTheDocument();
  });

  it('renders Residue Classifier upload view with unknown rejection slider', () => {
    render(wrap(<ClassificationPage />));
    expect(screen.getByText(/Agricultural Residue Classification/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Unknown Rejection Threshold/i)).toBeInTheDocument();
  });

  it('renders Virtual Pyrolysis Simulator with explicit software simulation disclosure', async () => {
    render(wrap(<SimulatorPage />));
    expect(await screen.findByText(/Virtual Pyrolysis Simulator/i)).toBeInTheDocument();
    expect(screen.getByText(/Software Simulation Notice/i)).toBeInTheDocument();
  });

  it('renders clean database-backed LoginPage without device-saved user accounts or admin link', () => {
    localStorage.setItem(
      'agri_saved_accounts',
      JSON.stringify([
        { id: 42, email: 'asha@example.com', name: 'Asha', role: 'farmer', lastUsedAt: '2026-11-26T00:00:00Z' },
      ])
    );
    render(wrap(<LoginPage />));
    expect(screen.queryByText(/Saved User Accounts on this device/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Open Admin Panel/i)).not.toBeInTheDocument();
    expect(localStorage.getItem('agri_saved_accounts')).toBeNull();
    expect(screen.getByLabelText(/Email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Password/i)).toBeInTheDocument();
  });

  it('renders CaptureUploader without manual Crop Selector or Harvest Calibration and opens live camera modal', () => {
    render(wrap(<CaptureUploader onSubmit={vi.fn()} loading={false} />));
    expect(screen.queryByLabelText(/Crop variety/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Harvest Calibration/i)).not.toBeInTheDocument();
    const takePhotoBtn = screen.getByRole('button', { name: /Take photo/i });
    expect(takePhotoBtn).toBeInTheDocument();
    fireEvent.click(takePhotoBtn);
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText(/Capture Field Photograph/i)).toBeInTheDocument();
  });

  it('renders clean ImageViewer Split-Slider and 3-Pane views without YOLO bounding boxes', () => {
    render(
      wrap(
        <ImageViewer
          originalB64="ZmFrZQ=="
          warpedB64={null}
          overlayB64="ZmFrZQ=="
          cardDetected={false}
        />
      )
    );
    expect(screen.getByText('Split-Slider Comparison')).toBeInTheDocument();
    expect(screen.getByText('3-Pane Layout')).toBeInTheDocument();
    expect(screen.queryByText(/YOLO Boxes/i)).not.toBeInTheDocument();
  });

  it('renders /admin Admin Panel login gate when signed out and hides Farmer modules on /admin', () => {
    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={['/admin']}>
            <Nav />
            <AdminResearchPage />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>
    );
    expect(screen.getByRole('heading', { name: /Admin Panel Login/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/Administrator email/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Sign in to Admin Panel/i })).toBeInTheDocument();
    expect(screen.queryByText(/^Analyze$/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Classify$/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Biomass$/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Carbon$/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Assistant$/i)).not.toBeInTheDocument();
  });

  it('discards orphaned stored user state when auth token is absent', () => {
    localStorage.removeItem('agri_token');
    localStorage.setItem(
      'agri_user',
      JSON.stringify({ id: 9, email: 'stale@example.com', name: 'Stale Farmer', role: 'farmer', created_at: '2026-12-01T00:00:00Z' })
    );
    render(wrap(<Nav />));
    expect(localStorage.getItem('agri_user')).toBeNull();
    expect(screen.getAllByText(/Sign in/i).length).toBeGreaterThan(0);
  });

  it('renders personal multilingual FarmChatPage for an authenticated farmer', async () => {
    localStorage.setItem('agri_token', 'fake-jwt-token');
    localStorage.setItem(
      'agri_user',
      JSON.stringify({ id: 7, email: 'farmer@example.com', name: 'Asha Farmer', role: 'farmer', region: 'Punjab', created_at: '2026-12-01T00:00:00Z' })
    );
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (url.includes('/api/auth/me')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () =>
              Promise.resolve({
                id: 7,
                email: 'farmer@example.com',
                name: 'Asha Farmer',
                role: 'farmer',
                region: 'Punjab',
                created_at: '2026-12-01T00:00:00Z',
              }),
          } as Response);
        }
        if (url.includes('/api/farmer-chat/context-summary')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () =>
              Promise.resolve({
                farmer: { id: 7, name: 'Asha Farmer', region: 'Punjab' },
                counts: { fields: 2, analyses: 1, biomass: 0, carbon: 0, simulations: 0, quality: 0 },
                supported_languages: [
                  { code: 'auto', label: 'Auto-detect (Same as your message)' },
                  { code: 'en', label: 'English' },
                  { code: 'hi', label: 'Hindi (हिन्दी)' },
                  { code: 'pa', label: 'Punjabi (ਪੰਜਾਬੀ)' },
                ],
              }),
          } as Response);
        }
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve({ conversations: [] }),
        } as Response);
      })
    );

    render(wrap(<FarmChatPage />));
    expect(await screen.findByText(/Farm Friend — Asha/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Reply Language/i)).toBeInTheDocument();
    expect(screen.getByText(/unrecorded lab tests or live prices are never guessed/i)).toBeInTheDocument();
    expect(screen.getByText(/हिन्दी में पूछें/i)).toBeInTheDocument();
    localStorage.removeItem('agri_token');
    localStorage.removeItem('agri_user');
  });

  it('renders AccuracyPage with updated benchmark evaluations', () => {
    render(wrap(<AccuracyPage />));
    expect(screen.getByText(/Accuracy & Scientific Limitations/i)).toBeInTheDocument();
    expect(screen.getAllByText(/0.9149 Dice/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/0.8608 overall/i)).toBeInTheDocument();
    expect(screen.getByText(/0.0206 ± 0.0075 RMSE/i)).toBeInTheDocument();
  });
});
