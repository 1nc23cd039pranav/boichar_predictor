/**
 * router.tsx - Application routing using React Router v7.
 */
import type { ReactNode } from 'react';
import { createBrowserRouter, RouterProvider, Outlet, Navigate } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import { useAuth } from './context/useAuth';
import { Nav } from './components/Nav';
import { Footer } from './components/layout/Footer';

// Pages
import { AnalyzePage } from './pages/AnalyzePage';
import { DashboardPage } from './pages/DashboardPage';
import { HistoryPage } from './pages/HistoryPage';
import { BiomassPage } from './pages/BiomassPage';
import { EconomicsPage } from './pages/EconomicsPage';
import { CarbonPage } from './pages/CarbonPage';
import { AssistantPage } from './pages/AssistantPage';
import { OptimizerPage } from './pages/OptimizerPage';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { LandingPage } from './pages/LandingPage';
import { ProfilePage } from './pages/ProfilePage';
import { AccuracyPage } from './pages/AccuracyPage';
import { MethodPage } from './pages/MethodPage';
import { TermsPage, PrivacyPage } from './pages/LegalPages';
import { ClassificationPage } from './pages/ClassificationPage';
import { DetectionPage } from './pages/DetectionPage';
import { SegmentationPage } from './pages/SegmentationPage';
import { YieldPredictorPage } from './pages/YieldPredictorPage';
import { SimulatorPage } from './pages/SimulatorPage';
import { QualityPage } from './pages/QualityPage';
import { MapPage } from './pages/MapPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';
import { AdminResearchPage } from './pages/AdminResearchPage';

function AppLayout() {
  return (
    <div className="app-shell">
      <Nav />
      <main id="main-content" className="main-content" tabIndex={-1}>
        <Outlet />
      </main>
      <Footer />
      <Toaster
        position="top-right"
        toastOptions={{
          style: {
            background: 'var(--bg-surface)',
            color: 'var(--text-primary)',
            border: '1px solid var(--border-light)',
          },
        }}
      />
    </div>
  );
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="page-center">
        <div className="spinner" />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

const router = createBrowserRouter([
  {
    path: '/',
    element: <AppLayout />,
    children: [
      { index: true, element: <LandingPage /> },
      { path: 'login', element: <LoginPage /> },
      { path: 'register', element: <RegisterPage /> },
      { path: 'analyze', element: <AnalyzePage /> },
      { path: 'accuracy', element: <AccuracyPage /> },
      { path: 'method', element: <MethodPage /> },
      { path: 'terms', element: <TermsPage /> },
      { path: 'privacy', element: <PrivacyPage /> },
      {
        path: 'dashboard',
        element: (
          <RequireAuth>
            <DashboardPage />
          </RequireAuth>
        ),
      },
      {
        path: 'history',
        element: (
          <RequireAuth>
            <HistoryPage />
          </RequireAuth>
        ),
      },
      { path: 'biomass', element: <BiomassPage /> },
      { path: 'economics', element: <EconomicsPage /> },
      { path: 'carbon', element: <CarbonPage /> },
      { path: 'assistant', element: <AssistantPage /> },
      { path: 'optimizer', element: <OptimizerPage /> },
      { path: 'classification', element: <ClassificationPage /> },
      { path: 'detection', element: <DetectionPage /> },
      { path: 'segmentation', element: <SegmentationPage /> },
      { path: 'predictor', element: <YieldPredictorPage /> },
      { path: 'simulator', element: <SimulatorPage /> },
      { path: 'quality', element: <QualityPage /> },
      { path: 'map', element: <MapPage /> },
      { path: 'reports', element: <ReportsPage /> },
      { path: 'admin', element: <AdminResearchPage /> },
      {
        path: 'settings',
        element: (
          <RequireAuth>
            <SettingsPage />
          </RequireAuth>
        ),
      },
      {
        path: 'profile',
        element: (
          <RequireAuth>
            <ProfilePage />
          </RequireAuth>
        ),
      },
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
]);

export function AppRouter() {
  return <RouterProvider router={router} />;
}
