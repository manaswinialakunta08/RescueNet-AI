import React from 'react';
import type { DataProvenanceTag } from '../../types/api';

const STYLE_MAP: Record<DataProvenanceTag, string> = {
  'Current observation': 'border-[#DCEFEB] bg-[#DCEFEB] text-[#347F76]',
  'Archived observation': 'border-[#E8F2F7] bg-[#E8F2F7] text-[#277FA8]',
  Forecast: 'border-[#DCEFEB] bg-[#DCEFEB]/80 text-[#347F76]',
  'Historical record': 'border-[#E8E9E6] bg-[#F7F7F5] text-[#454545]',
  'Official reference': 'border-[#E8F2F7] bg-[#E8F2F7]/85 text-[#277FA8]',
  Unavailable: 'border-[#E8E9E6] bg-[#F7F7F5] text-[#555555]',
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
