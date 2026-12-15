import React from 'react';
import { AlertTriangle, Loader2, ServerOff } from 'lucide-react';
import { useRescueNet } from '../../context/RescueNetContext';
import { SpatialCard } from '../motion/SpatialSurface';

export const LoadingPanel: React.FC<{ message?: string }> = ({ message = 'Loading verified data...' }) => (
  <SpatialCard
    revealMode="mount"
    floatSeed={1}
    floatAmplitude={3}
    tiltDegrees={0.8}
    className="flex flex-col items-center justify-center rounded-2xl border border-[#E8E9E6] bg-white p-10 text-center shadow-sm"
  >
    <Loader2 className="h-7 w-7 animate-spin text-[#347F76]" />
    <p className="mt-3 text-sm font-medium text-[#454545]">{message}</p>
  </SpatialCard>
);

export const ErrorPanel: React.FC<{ title?: string; message: string; onRetry?: () => void }> = ({
  title = 'Unable to Load Data',
  message,
  onRetry,
}) => (
  <SpatialCard
    revealMode="mount"
    floatSeed={2}
    floatAmplitude={3}
    tiltDegrees={0.8}
    className="rounded-2xl border border-rose-200 bg-rose-50/70 p-6 shadow-sm"
  >
    <div className="flex items-start gap-3">
      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
      <div className="flex-1">
        <h3 className="font-semibold text-rose-900">{title}</h3>
        <p className="mt-1 text-sm text-rose-800">{message}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-3 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-medium text-rose-800 transition hover:bg-rose-100"
          >
            Retry
          </button>
        )}
      </div>
    </div>
  </SpatialCard>
);

export const ApiStatusBanner: React.FC = () => {
  const { apiStatus } = useRescueNet();
  if (!apiStatus || apiStatus.backendReachable) return null;

  return (
    <div className="border-b border-[#E8E9E6] bg-[#F7F7F5] px-4 py-2 text-xs font-medium text-[#202020]">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ServerOff className="h-4 w-4 shrink-0 text-[#277FA8]" />
          <span>
            <strong>FastAPI HTTP backend not connected ({apiStatus.baseUrl}):</strong> Displaying verified static GIS &amp; archived datasets (through Dec 2025). Live inference &amp; flood-risk endpoints remain honestly marked Unavailable.
          </span>
        </div>
      </div>
    </div>
  );
};
