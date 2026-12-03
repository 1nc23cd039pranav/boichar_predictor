/**
 * router.tsx - Route-level code-split router using React.lazy + Suspense.
 */
import { lazy, Suspense, type ReactNode } from 'react';
import { createBrowserRouter, RouterProvider, Outlet, Navigate, useLocation } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import { useAuth } from './context/useAuth';
import { Nav } from './components/Nav';
import { Footer } from './components/layout/Footer';
import { Container } from './components/layout/Container';
import { Skeleton } from './components/ui/Skeleton';
import { ErrorBoundary, RouteErrorFallback } from './components/ErrorBoundary';

// Route-level code-split pages (keeps initial mobile bundle tiny)
const LandingPage = lazy(() => import('./pages/LandingPage').then((m) => ({ default: m.LandingPage })));
const AnalyzePage = lazy(() => import('./pages/AnalyzePage').then((m) => ({ default: m.AnalyzePage })));
const LoginPage = lazy(() => import('./pages/LoginPage').then((m) => ({ default: m.LoginPage })));
const RegisterPage = lazy(() => import('./pages/RegisterPage').then((m) => ({ default: m.RegisterPage })));
const DashboardPage = lazy(() => import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })));
const HistoryPage = lazy(() => import('./pages/HistoryPage').then((m) => ({ default: m.HistoryPage })));
const BiomassPage = lazy(() => import('./pages/BiomassPage').then((m) => ({ default: m.BiomassPage })));
const CarbonPage = lazy(() => import('./pages/CarbonPage').then((m) => ({ default: m.CarbonPage })));
const OptimizerPage = lazy(() => import('./pages/OptimizerPage').then((m) => ({ default: m.OptimizerPage })));
const ProfilePage = lazy(() => import('./pages/ProfilePage').then((m) => ({ default: m.ProfilePage })));
const AccuracyPage = lazy(() => import('./pages/AccuracyPage').then((m) => ({ default: m.AccuracyPage })));
const MethodPage = lazy(() => import('./pages/MethodPage').then((m) => ({ default: m.MethodPage })));
const TermsPage = lazy(() => import('./pages/LegalPages').then((m) => ({ default: m.TermsPage })));
const PrivacyPage = lazy(() => import('./pages/LegalPages').then((m) => ({ default: m.PrivacyPage })));
const ClassificationPage = lazy(() => import('./pages/ClassificationPage').then((m) => ({ default: m.ClassificationPage })));
const DetectionPage = lazy(() => import('./pages/DetectionPage').then((m) => ({ default: m.DetectionPage })));
const SegmentationPage = lazy(() => import('./pages/SegmentationPage').then((m) => ({ default: m.SegmentationPage })));
const YieldPredictorPage = lazy(() => import('./pages/YieldPredictorPage').then((m) => ({ default: m.YieldPredictorPage })));
const SimulatorPage = lazy(() => import('./pages/SimulatorPage').then((m) => ({ default: m.SimulatorPage })));
const QualityPage = lazy(() => import('./pages/QualityPage').then((m) => ({ default: m.QualityPage })));
const MapPage = lazy(() => import('./pages/MapPage').then((m) => ({ default: m.MapPage })));
const ReportsPage = lazy(() => import('./pages/ReportsPage').then((m) => ({ default: m.ReportsPage })));
const SettingsPage = lazy(() => import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })));
const AdminResearchPage = lazy(() => import('./pages/AdminResearchPage').then((m) => ({ default: m.AdminResearchPage })));
const FarmChatPage = lazy(() => import('./pages/FarmChatPage').then((m) => ({ default: m.FarmChatPage })));

function RouteFallback() {
  return (
    <div className="page-content">
      <Container>
        <Skeleton height={300} label="Loading page module" />
      </Container>
    </div>
  );
}

function AppLayout() {
  const { user } = useAuth();
  const location = useLocation();
  const isAdminRoute = location.pathname.startsWith('/admin');
  const isAdminSession = user?.role === 'admin';

  // Keep active Admin session strictly inside /admin (no farmer tools shown to Admin)
  if (isAdminSession && !isAdminRoute) {
    return <Navigate to="/admin" replace />;
  }

  return (
    <div className="app-shell">
      <Nav />
      <main id="main-content" className="main-content" tabIndex={-1}>
        <ErrorBoundary>
          <Suspense fallback={<RouteFallback />}>
            <Outlet />
          </Suspense>
        </ErrorBoundary>
      </main>
      {!isAdminRoute && !isAdminSession && <Footer />}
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
  const { user, token, loading } = useAuth();
  if (loading) {
    return (
      <div className="page-center">
        <div className="spinner" />
      </div>
    );
  }
  if (!user || !token) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

const router = createBrowserRouter([
  {
    path: '/',
    element: <AppLayout />,
    errorElement: <RouteErrorFallback />,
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
      {
        path: 'farm-chat',
        element: (
          <RequireAuth>
            <FarmChatPage />
          </RequireAuth>
        ),
      },
      { path: 'biomass', element: <BiomassPage /> },
      { path: 'carbon', element: <CarbonPage /> },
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
