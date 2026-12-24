import React, { Suspense, lazy, useEffect } from 'react';
import { AnimatePresence, MotionConfig } from 'framer-motion';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { ApiStatusBanner } from './components/common/LoadingErrorStates';
import { SiteFooter } from './components/layout/Footer';
import { Navbar } from './components/layout/Navbar';
import { PageFade } from './components/motion/SaaSMotion';
import { RescueNetProvider } from './context/RescueNetContext';

const loadLandingPage = () =>
  import('./pages/LandingPage').then((m) => ({ default: m.LandingPage }));
const loadAssessmentPage = () =>
  import('./pages/LocationDetailsPage').then((m) => ({ default: m.LocationDetailsPage }));
const loadDashboardPage = () =>
  import('./pages/AnalyticsDashboardPage').then((m) => ({ default: m.AnalyticsDashboardPage }));
const loadAssistantPage = () =>
  import('./pages/ChatbotPage').then((m) => ({ default: m.ChatbotPage }));

const LandingPage = lazy(loadLandingPage);
const LocationDetailsPage = lazy(loadAssessmentPage);
const AnalyticsDashboardPage = lazy(loadDashboardPage);
const ChatbotPage = lazy(loadAssistantPage);

const ROUTE_PRELOADERS: Record<string, () => Promise<unknown>> = {
  '/': loadLandingPage,
  '/assessment': loadAssessmentPage,
  '/dashboard': loadDashboardPage,
  '/assistant': loadAssistantPage,
};

export function preloadRoute(path: string): void {
  const loader = ROUTE_PRELOADERS[path];
  if (loader) {
    void loader();
  }
}

const SubtleRouteFallback: React.FC = () => (
  <div
    className="flex min-h-[42vh] items-center justify-center bg-[#F6F8FB] px-4 py-12"
    aria-busy="true"
    aria-label="Loading section"
  >
    <div className="h-6 w-6 animate-spin rounded-full border-2 border-slate-200 border-t-[#0D9488]" />
  </div>
);

const AppRoutes: React.FC = () => {
  const location = useLocation();

  useEffect(() => {
    try {
      window.scrollTo({ top: 0, behavior: 'auto' });
    } catch {
      // Ignore unimplemented window.scrollTo in non-browser environments
    }
  }, [location.pathname]);

  // Warm the remaining 3 lazy route chunks quietly when the browser is idle
  // so page transitions feel instant with zero flashing fallback states.
  useEffect(() => {
    const win = window as Window & {
      requestIdleCallback?: (cb: () => void, opts?: { timeout: number }) => number;
      cancelIdleCallback?: (id: number) => void;
    };
    const warmAll = () => {
      void loadLandingPage();
      void loadAssessmentPage();
      void loadDashboardPage();
      void loadAssistantPage();
    };

    if (typeof win.requestIdleCallback === 'function') {
      const id = win.requestIdleCallback(warmAll, { timeout: 1500 });
      return () => win.cancelIdleCallback?.(id);
    }

    const timer = window.setTimeout(warmAll, 700);
    return () => window.clearTimeout(timer);
  }, []);

  const normalizedKey = location.pathname === '/location' ? '/assessment' : location.pathname;
  const isAssistantRoute = normalizedKey === '/assistant';
  const pageFadeKey = normalizedKey === '/' ? `home-${location.key}` : normalizedKey;

  return (
    <div
      className={`flex flex-col bg-[#F5F8FC] text-[#0F172A] ${
        isAssistantRoute ? 'h-[100dvh] overflow-hidden' : 'min-h-screen'
      }`}
    >
      <Navbar onPrefetchRoute={preloadRoute} />
      <ApiStatusBanner compact />
      <main
        className={`relative flex-1 bg-[#F5F8FC] ${
          isAssistantRoute ? 'flex min-h-0 flex-col overflow-hidden' : ''
        }`}
      >
        <AnimatePresence mode="wait">
          <PageFade
            key={pageFadeKey}
            routeKey={pageFadeKey}
            className={isAssistantRoute ? 'flex min-h-0 flex-1 flex-col overflow-hidden' : ''}
          >
            <Suspense fallback={<SubtleRouteFallback />}>
              <Routes location={location}>
                <Route path="/" element={<LandingPage key={location.key} />} />
                <Route path="/assessment" element={<LocationDetailsPage />} />
                <Route path="/location" element={<LocationDetailsPage />} />
                <Route path="/dashboard" element={<AnalyticsDashboardPage />} />
                <Route path="/assistant" element={<ChatbotPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </Suspense>
          </PageFade>
        </AnimatePresence>
      </main>
      {!isAssistantRoute && <SiteFooter />}
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <MotionConfig reducedMotion="user">
      <RescueNetProvider>
        <BrowserRouter
          future={{
            v7_startTransition: true,
            v7_relativeSplatPath: true,
          }}
        >
          <AppRoutes />
        </BrowserRouter>
      </RescueNetProvider>
    </MotionConfig>
  );
};

export default App;
