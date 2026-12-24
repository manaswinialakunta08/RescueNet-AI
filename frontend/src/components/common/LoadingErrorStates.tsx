import React from 'react';
import { AlertTriangle, CheckCircle2, Info, Loader2 } from 'lucide-react';
import { useRescueNet } from '../../context/RescueNetContext';

export const LoadingPanel: React.FC<{ message?: string }> = ({
  message = 'Loading Telangana monitoring records...',
}) => (
  <div className="saas-panel flex flex-col items-center justify-center px-6 py-16 text-center">
    <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-teal-50 text-[#0D9488]">
      <Loader2 className="h-6 w-6 animate-spin" />
    </div>
    <p className="mt-4 text-[17px] font-semibold text-[#0F294A]">{message}</p>
    <p className="mt-1.5 text-[15px] text-slate-600">Preparing verified environmental observations.</p>
  </div>
);

export const ErrorPanel: React.FC<{ title?: string; message: string; onRetry?: () => void }> = ({
  title = 'Unable to Load Data',
  message,
  onRetry,
}) => (
  <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-6">
    <div className="flex items-start gap-4">
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-rose-100 text-rose-700">
        <AlertTriangle className="h-5 w-5" />
      </div>
      <div className="flex-1">
        <h3 className="font-display text-[20px] font-bold text-rose-950">{title}</h3>
        <p className="mt-1.5 text-[16px] text-rose-800">{message}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="rn-btn mt-4 rounded-xl bg-[#0B1E3B] px-5 py-2.5 text-[16px] font-semibold text-white hover:bg-[#132E54]"
          >
            Retry
          </button>
        )}
      </div>
    </div>
  </div>
);

export const ApiStatusBanner: React.FC<{ compact?: boolean }> = ({ compact = false }) => {
  const { apiStatus } = useRescueNet();
  if (!apiStatus) return null;

  if (apiStatus.backendReachable) {
    if (compact) return null;
    return (
      <div className="border-b border-teal-200/70 bg-teal-50/70 px-4 py-2.5 text-[14px] text-teal-900 sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-7xl items-center gap-2.5">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-[#0D9488]" />
          <span>Live analysis service connected. Official alerts remain sourced from IMD &amp; CWC.</span>
        </div>
      </div>
    );
  }

  return (
    <div className="border-b border-slate-200/80 bg-[#EFF4F9] px-4 py-2.5 text-[14px] text-slate-700 sm:px-6 lg:px-8">
      <div className="mx-auto flex max-w-7xl items-center justify-center gap-2.5 text-center sm:justify-start sm:text-left">
        <Info className="h-4 w-4 shrink-0 text-[#0D9488]" />
        <span>
          <strong className="font-semibold text-[#0B1E3B]">Archived Data Mode:</strong> Displaying verified historical Telangana datasets. Live forecasts and alerts are currently unavailable.
        </span>
      </div>
    </div>
  );
};
