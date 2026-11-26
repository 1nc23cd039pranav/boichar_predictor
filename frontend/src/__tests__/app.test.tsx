import type { ReactNode } from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ThemeProvider } from '../context/ThemeContext';
import { AuthProvider } from '../context/AuthContext';
import { Nav } from '../components/Nav';
import { YieldPredictorPage } from '../pages/YieldPredictorPage';
import { ClassificationPage } from '../pages/ClassificationPage';
import { SimulatorPage } from '../pages/SimulatorPage';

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

  it('renders responsive navbar with brand and primary routes', () => {
    render(wrap(<Nav />));
    expect(screen.getByText(/AgriBiochar/i)).toBeInTheDocument();
    expect(screen.getAllByText('Analyze').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Modules').length).toBeGreaterThan(0);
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
});
