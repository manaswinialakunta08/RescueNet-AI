import React from 'react';
import type { DataProvenanceTag } from '../../types/api';

const STYLE_MAP: Record<DataProvenanceTag, string> = {
  'Current observation': 'border-emerald-400/35 bg-emerald-500/10 text-emerald-200',
  'Archived observation': 'border-sky-400/35 bg-sky-500/10 text-sky-200',
  Forecast: 'border-cyan-400/40 bg-cyan-500/15 text-cyan-200',
  'Historical record': 'border-slate-500/40 bg-slate-800/80 text-slate-200',
  'Official reference': 'border-teal-400/35 bg-teal-500/10 text-teal-200',
  Unavailable: 'border-amber-400/35 bg-amber-500/10 text-amber-200',
};

export const DataStatusBadge: React.FC<{ label: DataProvenanceTag; detail?: string }> = ({
  label,
  detail,
}) => {
  return (
    <span
      title={detail}
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${STYLE_MAP[label]}`}
    >
      {label}
    </span>
  );
};
