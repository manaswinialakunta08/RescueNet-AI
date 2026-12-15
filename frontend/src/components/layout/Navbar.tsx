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
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 rounded-full border border-[#E8E9E6] bg-white/95 px-3.5 py-2 shadow-[0_2px_12px_rgba(37,37,37,0.05)] backdrop-blur-xl sm:px-5">
        <Link to="/" className="group flex shrink-0 items-center">
          <img
            src="/rescuenet-r-logo.png"
            alt="RescueNet-AI R monogram logo"
            className="h-10 w-10 object-contain sm:h-11 sm:w-11 lg:h-12 lg:w-12"
          />
          <span className="sr-only">RescueNet-AI</span>
        </Link>

        <nav aria-label="Primary navigation" className="hidden items-center gap-1 md:flex">
          {NAV_LINKS.map(({ to, label }, idx) => {
            const active = pathname === to;
            return (
              <React.Fragment key={to}>
                {idx > 0 && (
                  <span aria-hidden="true" className="mx-1 h-3 w-px bg-[#E8E9E6]" />
                )}
                <motion.div {...liftProps} className="relative">
                  <Link
                    to={to}
                    className={`relative z-10 block rounded-full px-3.5 py-1 text-xs font-semibold tracking-normal transition-all duration-200 sm:text-sm ${
                      active
                        ? 'text-[#202020]'
                        : 'text-[#454545] hover:text-[#347F76]'
                    }`}
                  >
                    {active && (
                      <motion.span
                        layoutId="nav-active-pill"
                        transition={SPATIAL_SPRING}
                        className="absolute inset-0 -z-10 rounded-full border border-[#E8E9E6] bg-[#F7F7F5]"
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
            className="hidden h-7 w-7 items-center justify-center rounded-full border border-[#E8E9E6] bg-[#F7F7F5] text-[#347F76] md:flex"
          >
            <Waves className="h-3.5 w-3.5 text-[#347F76]" />
          </div>

            <motion.button
              type="button"
              onClick={() => setMobileOpen((o) => !o)}
              aria-label="Toggle navigation menu"
              whileTap={shouldReduceMotion ? undefined : { scale: 0.94 }}
              className="rounded-full border border-[#E8E9E6] bg-[#F7F7F5] p-1.5 text-[#202020] hover:bg-[#DCEFEB]/50 md:hidden"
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
            className="mx-auto mt-2 flex max-w-5xl flex-col gap-1 rounded-2xl border border-[#E8E9E6] bg-white/98 p-2 shadow-md backdrop-blur-xl md:hidden"
          >
            {NAV_LINKS.map(({ to, label }) => {
              const active = pathname === to;
              return (
                <Link
                  key={to}
                  to={to}
                  onClick={() => setMobileOpen(false)}
                  className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                    active
                      ? 'bg-[#F7F7F5] text-[#202020]'
                      : 'text-[#454545] hover:bg-[#F7F7F5] hover:text-[#202020]'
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
