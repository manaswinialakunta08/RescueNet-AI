import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowRight, Menu, X } from 'lucide-react';
import { SAAS_EASE } from '../motion/SaaSMotion';

export const NAV_LINKS = [
  { to: '/', label: 'Home' },
  { to: '/assessment', label: 'Assessment' },
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/assistant', label: 'AI Assistant' },
] as const;

interface NavbarProps {
  onPrefetchRoute?: (path: string) => void;
}

export const Navbar: React.FC<NavbarProps> = ({ onPrefetchRoute }) => {
  const { pathname } = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  const isRouteActive = (to: string) => {
    if (to === '/assessment') {
      return pathname === '/assessment' || pathname === '/location';
    }
    return pathname === to;
  };

  return (
    <header
      className={`sticky top-0 z-40 border-b transition-all duration-300 ${
        scrolled
          ? 'border-slate-200/90 bg-white/95 shadow-[0_4px_18px_-10px_rgba(11,30,59,0.14)] backdrop-blur-md'
          : 'border-slate-200/70 bg-white/90 backdrop-blur-md'
      }`}
    >
      <div className="mx-auto flex h-[74px] max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        {/* Brand */}
        <Link
          to="/"
          onMouseEnter={() => onPrefetchRoute?.('/')}
          onFocus={() => onPrefetchRoute?.('/')}
          className="group flex shrink-0 items-center gap-3"
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0B1E3B] p-1.5 shadow-sm transition duration-300 group-hover:scale-105 group-hover:bg-[#0F766E]">
            <img
              src="/rescuenet-r-logo.png"
              alt="RescueNet-AI R monogram logo"
              className="h-full w-full object-contain brightness-0 invert"
            />
          </div>
          <div className="leading-tight">
            <span className="block font-display text-[19px] font-bold tracking-[-0.025em] text-[#0B1E3B] transition-colors group-hover:text-[#0F766E]">
              RescueNet<span className="text-[#0D9488]">-AI</span>
            </span>
            <span className="hidden font-mono text-[11px] font-semibold uppercase tracking-[0.09em] text-slate-500 sm:block">
              Hydro-Intelligence
            </span>
          </div>
        </Link>

        {/* Desktop Single-Row 4-Item Primary Navigation: Home -> Assessment -> Dashboard -> AI Assistant */}
        <nav
          aria-label="Primary navigation"
          className="hidden items-center gap-1 rounded-full border border-slate-200/90 bg-[#F5F8FC] p-1.5 md:flex"
        >
          {NAV_LINKS.map(({ to, label }) => {
            const active = isRouteActive(to);
            return (
              <Link
                key={to}
                to={to}
                onMouseEnter={() => onPrefetchRoute?.(to)}
                onFocus={() => onPrefetchRoute?.(to)}
                aria-current={active ? 'page' : undefined}
                className={`group relative whitespace-nowrap rounded-full px-5 py-2 text-[16px] font-medium tracking-[-0.005em] transition-all duration-200 ${
                  active
                    ? 'font-semibold text-[#0B1E3B]'
                    : 'text-slate-600 hover:-translate-y-px hover:bg-white/70 hover:text-[#0B1E3B]'
                }`}
              >
                {active && (
                  <motion.span
                    layoutId="navbar-active-pill"
                    transition={{ duration: 0.34, ease: SAAS_EASE }}
                    className="absolute inset-0 rounded-full bg-white shadow-sm ring-1 ring-slate-200/90"
                    aria-hidden="true"
                  />
                )}
                <span className="relative z-10 inline-flex items-center gap-2">
                  {active && (
                    <motion.span
                      layoutId="navbar-active-dot"
                      transition={{ duration: 0.34, ease: SAAS_EASE }}
                      className="h-2 w-2 rounded-full bg-[#0D9488]"
                      aria-hidden="true"
                    />
                  )}
                  {label}
                </span>
              </Link>
            );
          })}
        </nav>

        {/* Primary Action (outside <nav> to keep strictly 4 nav items) */}
        <div className="hidden items-center md:flex">
          <Link
            to="/assessment"
            onMouseEnter={() => onPrefetchRoute?.('/assessment')}
            onFocus={() => onPrefetchRoute?.('/assessment')}
            className="rn-btn group inline-flex items-center gap-2 rounded-xl bg-[#0B1E3B] px-5 py-2.5 text-[16px] font-semibold text-white shadow-sm hover:bg-[#0F766E]"
          >
            <span>Get Started</span>
            <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" />
          </Link>
        </div>

        {/* Mobile Menu Button */}
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-label="Toggle navigation menu"
          aria-expanded={mobileOpen}
          className="rn-btn inline-flex items-center justify-center rounded-xl border border-slate-200 bg-white p-2.5 text-[#0B1E3B] hover:bg-slate-50 md:hidden"
        >
          {mobileOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
        </button>
      </div>

      {/* Smooth Animated Mobile Navigation Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <motion.nav
            aria-label="Mobile navigation"
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.22, ease: SAAS_EASE }}
            className="border-t border-slate-200 bg-white px-4 py-4 shadow-lg md:hidden"
          >
            <div className="flex flex-col gap-1.5">
              {NAV_LINKS.map(({ to, label }) => {
                const active = isRouteActive(to);
                return (
                  <Link
                    key={to}
                    to={to}
                    aria-current={active ? 'page' : undefined}
                    onClick={() => setMobileOpen(false)}
                    className={`flex items-center gap-2.5 rounded-xl px-4 py-3 text-[17px] font-medium transition-all duration-200 ${
                      active
                        ? 'bg-teal-50 font-semibold text-[#0F766E]'
                        : 'text-slate-700 hover:bg-slate-50 hover:text-[#0B1E3B]'
                    }`}
                  >
                    {active && <span className="h-2 w-2 rounded-full bg-[#0D9488]" aria-hidden="true" />}
                    {label}
                  </Link>
                );
              })}
              <Link
                to="/assessment"
                onClick={() => setMobileOpen(false)}
                className="rn-btn mt-2 inline-flex items-center justify-center gap-2 rounded-xl bg-[#0B1E3B] px-5 py-3.5 text-[16px] font-semibold text-white hover:bg-[#0F766E]"
              >
                Get Started
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </motion.nav>
        )}
      </AnimatePresence>
    </header>
  );
};
