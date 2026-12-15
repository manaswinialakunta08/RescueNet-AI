import React from 'react';
import { AlertTriangle, Loader2, ServerOff } from 'lucide-react';
import { useRescueNet } from '../../context/RescueNetContext';

export const LoadingPanel: React.FC<{ message?: string }> = ({ message = 'Loading verified data...' }) => (
  <div className="glass-panel flex flex-col items-center justify-center rounded-2xl p-10 text-center">
    <Loader2 className="h-8 w-8 animate-spin text-cyan-400" />
    <p className="mt-3 text-sm text-slate-300">{message}</p>
  </div>
);

export const ErrorPanel: React.FC<{ title?: string; message: string; onRetry?: () => void }> = ({
  title = 'Unable to Load Data',
  message,
  onRetry,
}) => (
  <div className="rounded-2xl border border-rose-500/30 bg-rose-950/20 p-6">
    <div className="flex items-start gap-3">
      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" />
      <div className="flex-1">
        <h3 className="font-semibold text-rose-200">{title}</h3>
        <p className="mt-1 text-sm text-rose-100/80">{message}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-3 rounded-lg border border-rose-400/30 bg-rose-500/15 px-3 py-1.5 text-xs font-medium text-rose-100 hover:bg-rose-500/25"
          >
            Retry
          </button>
        )}
      </div>
    </div>
  </div>
);

export const ApiStatusBanner: React.FC = () => {
  const { apiStatus } = useRescueNet();
  if (!apiStatus || apiStatus.backendReachable) return null;

  return (
    <div className="border-b border-amber-500/20 bg-amber-950/25 px-4 py-2 text-xs text-amber-100">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ServerOff className="h-4 w-4 shrink-0 text-amber-400" />
          <span>
            <strong>FastAPI HTTP backend not connected ({apiStatus.baseUrl}):</strong> Displaying verified static GIS &amp; archived datasets (through Dec 2025). Live inference &amp; flood-risk endpoints remain honestly marked Unavailable.
          </span>
        </div>
      </div>
    </div>
  );
};
