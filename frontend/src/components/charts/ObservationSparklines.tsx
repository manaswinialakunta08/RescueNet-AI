import React from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
} from 'recharts';

const MINI_TOOLTIP = {
  backgroundColor: '#0B1E3B',
  border: 'none',
  borderRadius: '6px',
  color: '#FFFFFF',
  fontSize: '11px',
  padding: '4px 8px',
};

export interface SparklinePoint {
  val: number;
  date?: string;
  t?: string;
}

export const RainfallSparkline: React.FC<{ data: SparklinePoint[] }> = ({ data }) => (
  <ResponsiveContainer width="100%" height="100%">
    <BarChart data={data}>
      <RechartsTooltip contentStyle={MINI_TOOLTIP} />
      <Bar dataKey="val" fill="#0D9488" radius={[2, 2, 0, 0]} isAnimationActive animationDuration={650} />
    </BarChart>
  </ResponsiveContainer>
);

export const WaterLevelSparkline: React.FC<{ data: SparklinePoint[] }> = ({ data }) => (
  <ResponsiveContainer width="100%" height="100%">
    <AreaChart data={data}>
      <RechartsTooltip contentStyle={MINI_TOOLTIP} />
      <Area type="monotone" dataKey="val" stroke="#0B1E3B" strokeWidth={2} fill="#CCFBF1" isAnimationActive animationDuration={650} />
    </AreaChart>
  </ResponsiveContainer>
);
