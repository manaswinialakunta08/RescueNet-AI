import React from 'react';
import type { DataProvenanceTag } from '../../types/api';

const STYLE_MAP: Record<DataProvenanceTag, { pill: string; dot: string }> = {
  'Current observation': {
    pill: 'border-teal-200/80 bg-teal-50 text-teal-800',
    dot: 'bg-teal-500',
  },
  'Archived observation': {
    pill: 'border-sky-200/80 bg-sky-50 text-sky-800',
    dot: 'bg-sky-500',
  },
  Forecast: {
    pill: 'border-cyan-200/80 bg-cyan-50 text-cyan-800',
    dot: 'bg-cyan-500',
  },
  'Historical record': {
    pill: 'border-slate-200 bg-slate-100/90 text-slate-700',
    dot: 'bg-slate-400',
  },
  'Official reference': {
    pill: 'border-navy-700/20 bg-slate-100 text-[#0F294A]',
    dot: 'bg-[#0F294A]',
  },
  Unavailable: {
    pill: 'border-amber-200/90 bg-amber-50 text-amber-800',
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
      className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${style.pill}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} aria-hidden="true" />
      {label}
    </span>
  );
};
