import React from 'react';
import { Link } from 'react-router-dom';
import { PhoneCall } from 'lucide-react';
import { NAV_LINKS } from './Navbar';

export const SiteFooter: React.FC = () => {
  return (
    <footer className="border-t border-slate-200/80 bg-white text-slate-600">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-10 md:flex-row md:items-start">
          <div className="max-w-lg">
            <Link to="/" className="inline-flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0B1E3B] p-1.5">
                <img
                  src="/rescuenet-r-logo.png"
                  alt=""
                  aria-hidden="true"
                  className="h-full w-full object-contain brightness-0 invert"
                />
              </div>
              <span className="font-display text-[19px] font-bold tracking-[-0.025em] text-[#0B1E3B]">
                RescueNet<span className="text-[#0D9488]">-AI</span>
              </span>
            </Link>
            <p className="mt-4 text-[15px] leading-relaxed text-slate-600">
              Informational flood monitoring and hydrological insights for Telangana using verified
              rainfall, river level, discharge, and historical flood archives. Always follow official
              alerts from IMD, CWC, and state authorities during emergencies.
            </p>
          </div>

          <div className="flex flex-col gap-8 sm:flex-row sm:gap-16">
            <div>
              <p className="font-mono text-[13px] font-semibold uppercase tracking-[0.1em] text-slate-500">
                Platform
              </p>
              <nav aria-label="Footer navigation" className="mt-4 flex flex-col gap-2.5">
                {NAV_LINKS.map((link) => (
                  <Link
                    key={link.to}
                    to={link.to}
                    className="text-[16px] font-medium text-slate-700 transition hover:text-[#0F766E]"
                  >
                    {link.label}
                  </Link>
                ))}
              </nav>
            </div>

            <div>
              <p className="font-mono text-[13px] font-semibold uppercase tracking-[0.1em] text-slate-500">
                Emergency Helplines
              </p>
              <div className="mt-4 space-y-3 text-[15px]">
                <p className="flex items-center gap-2.5 font-medium text-[#0B1E3B]">
                  <PhoneCall className="h-4 w-4 text-[#0D9488]" />
                  <span>
                    District Control:{' '}
                    <span className="font-mono text-[16px] font-bold text-[#0F766E]">1077</span>
                  </span>
                </p>
                <p className="flex items-center gap-2.5 font-medium text-[#0B1E3B]">
                  <PhoneCall className="h-4 w-4 text-[#0D9488]" />
                  <span>
                    National Emergency:{' '}
                    <span className="font-mono text-[16px] font-bold text-[#0F766E]">112</span>
                  </span>
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-10 flex flex-col justify-between gap-2 border-t border-slate-100 pt-6 text-[14px] text-slate-500 sm:flex-row">
          <p>© {new Date().getFullYear()} RescueNet-AI · Telangana Flood Risk Management</p>
          <p>Grounded in verified public datasets · No live warnings issued</p>
        </div>
      </div>
    </footer>
  );
};
