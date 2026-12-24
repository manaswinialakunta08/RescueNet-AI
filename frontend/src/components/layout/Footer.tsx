import React from 'react';
import { Link } from 'react-router-dom';
import { PhoneCall } from 'lucide-react';
import { NAV_LINKS } from './Navbar';

export const SiteFooter: React.FC = () => {
  return (
    <footer className="border-t border-slate-200/80 bg-white text-slate-600">
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-8 md:flex-row md:items-start">
          <div className="max-w-md">
            <Link to="/" className="inline-flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0B1E3B] p-1.5">
                <img
                  src="/rescuenet-r-logo.png"
                  alt=""
                  aria-hidden="true"
                  className="h-full w-full object-contain brightness-0 invert"
                />
              </div>
              <span className="font-display text-sm font-bold text-[#0B1E3B]">RescueNet-AI</span>
            </Link>
            <p className="mt-3 text-xs leading-relaxed text-slate-500">
              Informational flood monitoring and hydrological insights for Telangana using verified
              rainfall, river level, discharge, and historical flood archives. Always follow official
              alerts from IMD, CWC, and state authorities during emergencies.
            </p>
          </div>

          <div className="flex flex-col gap-6 sm:flex-row sm:gap-12">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Platform
              </p>
              <nav aria-label="Footer navigation" className="mt-3 flex flex-col gap-2">
                {NAV_LINKS.map((link) => (
                  <Link
                    key={link.to}
                    to={link.to}
                    className="text-xs font-medium text-slate-600 transition hover:text-[#0F766E]"
                  >
                    {link.label}
                  </Link>
                ))}
              </nav>
            </div>

            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Emergency Helplines
              </p>
              <div className="mt-3 space-y-2 text-xs">
                <p className="flex items-center gap-2 font-medium text-[#0B1E3B]">
                  <PhoneCall className="h-3.5 w-3.5 text-[#0D9488]" />
                  <span>District Control: 1077</span>
                </p>
                <p className="flex items-center gap-2 font-medium text-[#0B1E3B]">
                  <PhoneCall className="h-3.5 w-3.5 text-[#0D9488]" />
                  <span>National Emergency: 112</span>
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-8 flex flex-col justify-between gap-2 border-t border-slate-100 pt-6 text-[11px] text-slate-400 sm:flex-row">
          <p>© {new Date().getFullYear()} RescueNet-AI · Telangana Flood Risk Management</p>
          <p>Grounded in verified public datasets · No live warnings issued</p>
        </div>
      </div>
    </footer>
  );
};
