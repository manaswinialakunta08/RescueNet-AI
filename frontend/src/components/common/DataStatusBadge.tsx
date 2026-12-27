import React from 'react';
import type { DataProvenanceTag } from '../../types/api';

const STYLE_MAP: Record<DataProvenanceTag, { pill: string; dot: string }> = {
  'Current observation': {
    pill: 'border-teal-200/90 bg-teal-50 text-teal-800',
    dot: 'bg-teal-500',
  },
  'Archived observation': {
    pill: 'border-sky-200/90 bg-sky-50 text-sky-900',
    dot: 'bg-sky-500',
  },
  'Estimated (NWP)': {
    pill: 'border-indigo-200/90 bg-indigo-50 text-indigo-900',
    dot: 'bg-indigo-500',
  },
  Forecast: {
    pill: 'border-cyan-200/90 bg-cyan-50 text-cyan-900',
    dot: 'bg-cyan-500',
  },
  'Historical record': {
    pill: 'border-slate-200 bg-slate-100 text-slate-700',
    dot: 'bg-slate-400',
  },
  'Official reference': {
    pill: 'border-[#0B1E3B]/15 bg-slate-100 text-[#0B1E3B]',
    dot: 'bg-[#0B1E3B]',
  },
  Unavailable: {
    pill: 'border-amber-200 bg-amber-50 text-amber-900',
    dot: 'bg-amber-500',
  },
};

export const DataStatusBadge: React.FC<{ label: DataProvenanceTag; detail?: string }> = ({
  label,
  detail,
}) => {
  const style = STYLE_MAP[label];
  return (
    <span
      title={detail}
      className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-1 font-mono text-[12px] font-semibold tracking-[0.02em] ${style.pill}`}
    >
      <span className={`h-2 w-2 rounded-full ${style.dot}`} aria-hidden="true" />
      {label}
    </span>
  );
};
