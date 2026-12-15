import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Menu, Waves, X } from 'lucide-react';
import { SMOOTH_EASE, SPATIAL_SPRING } from '../motion/spatialMotionPresets';

const NAV_LINKS = [
  { to: '/', label: 'Home' },
  { to: '/map', label: 'Enter Location' },
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/assistant', label: 'AI Assistant' },
];

export const Navbar: React.FC = () => {
  const { pathname } = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const shouldReduceMotion = useReducedMotion();
  const liftProps = shouldReduceMotion
    ? {}
    : {
        whileHover: { y: -2, scale: 1.03 },
        whileTap: { y: 0, scale: 0.98 },
        transition: SPATIAL_SPRING,
      };

  return (
    <motion.header
      initial={shouldReduceMotion ? undefined : { opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, ease: SMOOTH_EASE }}
      className="sticky top-0 z-50 px-4 pt-4 sm:px-6 sm:pt-5"
    >
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 rounded-full border border-white/25 bg-[#040814]/88 px-3.5 py-2 shadow-[0_12px_40px_rgba(0,0,0,0.82),inset_0_1px_0_rgba(255,255,255,0.12)] backdrop-blur-2xl sm:px-5">
        <Link to="/" className="group flex shrink-0 items-center">
          <img
            src="/rescuenet-logo.jpg"
            alt="RescueNet-AI"
            className="h-12 w-[155px] object-contain sm:h-[54px] sm:w-[180px] lg:h-[62px] lg:w-[200px]"
          />
          <span className="sr-only">RescueNet-AI</span>
        </Link>

        <nav aria-label="Primary navigation" className="hidden items-center gap-1 md:flex">
          {NAV_LINKS.map(({ to, label }, idx) => {
            const active = pathname === to;
            return (
              <React.Fragment key={to}>
                {idx > 0 && (
                  <span aria-hidden="true" className="mx-1 h-3 w-px bg-white/15" />
                )}
                <motion.div {...liftProps} className="relative">
                  <Link
                    to={to}
                    className={`relative z-10 block rounded-full px-3.5 py-1 text-xs font-semibold tracking-wide transition-all duration-200 sm:text-sm ${
                      active
                        ? 'text-[#020308] font-bold'
                        : 'text-[#F4FAFF] hover:text-[#00D9FF] hover:drop-shadow-[0_0_10px_rgba(0,217,255,0.55)]'
                    }`}
                  >
                    {active && (
                      <motion.span
                        layoutId="nav-active-pill"
                        transition={SPATIAL_SPRING}
                        className="absolute inset-0 -z-10 rounded-full bg-white shadow-[0_0_20px_rgba(255,255,255,0.45),0_0_18px_rgba(0,217,255,0.42)]"
                      />
                    )}
                    {label}
                  </Link>
                </motion.div>
              </React.Fragment>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          <div
            aria-hidden="true"
            className="hidden h-7 w-7 items-center justify-center rounded-full border border-white/15 bg-white/[0.04] text-slate-300 md:flex"
          >
            <Waves className="h-3.5 w-3.5 text-[#00D9FF]" />
          </div>

          <motion.button
            type="button"
            onClick={() => setMobileOpen((o) => !o)}
            aria-label="Toggle navigation menu"
            whileTap={shouldReduceMotion ? undefined : { scale: 0.94 }}
            className="rounded-full border border-white/15 p-1.5 text-slate-200 hover:bg-white/10 hover:text-white md:hidden"
          >
            {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </motion.button>
        </div>
      </div>

      <AnimatePresence>
        {mobileOpen && (
          <motion.nav
            key="mobile-nav"
            aria-label="Mobile navigation"
            initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: -6, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: -6, scale: 0.98 }}
            transition={{ duration: 0.2, ease: SMOOTH_EASE }}
            className="mx-auto mt-2 flex max-w-5xl flex-col gap-1 rounded-2xl border border-white/15 bg-black/90 p-2 shadow-2xl backdrop-blur-2xl md:hidden"
          >
            {NAV_LINKS.map(({ to, label }) => {
              const active = pathname === to;
              return (
                <Link
                  key={to}
                  to={to}
                  onClick={() => setMobileOpen(false)}
                  className={`rounded-xl px-3.5 py-2 text-xs font-medium tracking-wide transition ${
                    active
                      ? 'bg-white text-[#020308]'
                      : 'text-slate-300 hover:bg-white/10 hover:text-white'
                  }`}
                >
                  {label}
                </Link>
              );
            })}
          </motion.nav>
        )}
      </AnimatePresence>
    </motion.header>
  );
};
