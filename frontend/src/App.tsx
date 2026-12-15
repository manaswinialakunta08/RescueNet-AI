import React, { useEffect } from 'react';
import { AnimatePresence, MotionConfig } from 'framer-motion';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { Navbar } from './components/layout/Navbar';
import { PageTransition } from './components/motion/PageTransition';
import { RadarCursor } from './components/motion/RadarCursor';
import { RescueNetProvider } from './context/RescueNetContext';
import { AnalyticsDashboardPage } from './pages/AnalyticsDashboardPage';
import { ChatbotPage } from './pages/ChatbotPage';
import { LandingPage } from './pages/LandingPage';
import { LocationDetailsPage } from './pages/LocationDetailsPage';
import { LocationSelectionPage } from './pages/LocationSelectionPage';

const AppShell: React.FC = () => {
  const location = useLocation();
  const isHome = location.pathname === '/';

  useEffect(() => {
    try {
      window.scrollTo(0, 0);
    } catch {
      // Ignore unimplemented window.scrollTo in non-browser environments
    }
  }, [location.pathname]);

  return (
    <div
      className={`relative flex flex-col bg-[#020308] text-white ${
        isHome ? 'min-h-screen' : 'h-screen overflow-hidden'
      }`}
    >
      {/* Global desktop futuristic radar cursor */}
      <RadarCursor enabled />

      {/* Signature thin white rounded outer display border */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-2 z-[60] rounded-[20px] border border-white/20 shadow-[inset_0_0_24px_rgba(255,255,255,0.03)] sm:inset-3 sm:rounded-[28px]"
      />
      <Navbar />
      <main className={isHome ? 'relative flex-1' : 'relative flex-1 overflow-hidden'}>
        <AnimatePresence mode="wait" initial={false}>
          <PageTransition
            key={location.pathname}
            className={isHome ? 'min-h-full w-full' : 'h-full w-full'}
          >
            <Routes location={location}>
              <Route path="/" element={<LandingPage />} />
              <Route path="/map" element={<LocationSelectionPage />} />
              <Route path="/location" element={<LocationDetailsPage />} />
              <Route path="/dashboard" element={<AnalyticsDashboardPage />} />
              <Route path="/assistant" element={<ChatbotPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </PageTransition>
        </AnimatePresence>
      </main>
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <MotionConfig reducedMotion="user">
      <RescueNetProvider>
        <BrowserRouter>
          <AppShell />
        </BrowserRouter>
      </RescueNetProvider>
    </MotionConfig>
  );
};

export default App;
