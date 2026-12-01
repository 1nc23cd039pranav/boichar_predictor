import type { ReactNode } from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ThemeProvider } from '../context/ThemeContext';
import { AuthProvider } from '../context/AuthContext';
import { Nav } from '../components/Nav';
import { LoginPage } from '../pages/LoginPage';
import { YieldPredictorPage } from '../pages/YieldPredictorPage';
import { ClassificationPage } from '../pages/ClassificationPage';
import { SimulatorPage } from '../pages/SimulatorPage';
import { CaptureUploader } from '../components/CaptureUploader';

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

  it('renders responsive navbar with brand, primary routes, and no Modules menu', () => {
    render(wrap(<Nav />));
    expect(screen.getByText(/AgriBiochar/i)).toBeInTheDocument();
    expect(screen.getAllByText('Analyze').length).toBeGreaterThan(0);
    expect(screen.queryByText('Modules')).not.toBeInTheDocument();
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

  it('displays saved user accounts on LoginPage and prefills selected email', () => {
    localStorage.setItem(
      'agri_saved_accounts',
      JSON.stringify([
        { id: 42, email: 'asha@example.com', name: 'Asha', role: 'farmer', lastUsedAt: '2026-11-26T00:00:00Z' },
      ])
    );
    render(wrap(<LoginPage />));
    expect(screen.getByText(/Saved User Accounts on this device/i)).toBeInTheDocument();
    const accountBtn = screen.getByRole('button', { name: /#42/i });
    fireEvent.click(accountBtn);
    expect((screen.getByLabelText(/Email address/i) as HTMLInputElement).value).toBe('asha@example.com');
    localStorage.removeItem('agri_saved_accounts');
  });

  it('renders Harvest Calibration selector in CaptureUploader to constrain stubble height uncertainty', () => {
    render(wrap(<CaptureUploader onSubmit={vi.fn()} loading={false} />));
    const sel = screen.getByLabelText(/Harvest Calibration/i) as HTMLSelectElement;
    expect(sel).toBeInTheDocument();
    fireEvent.change(sel, { target: { value: 'combine_high_cut' } });
    expect((screen.getByLabelText(/Stubble height/i) as HTMLInputElement).value).toBe('0.12');
  });
});
