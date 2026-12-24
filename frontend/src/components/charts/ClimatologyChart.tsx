import React from 'react';
import {
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';

export interface MonthlyClimatologyPoint {
  month: string;
  meanMm: number;
}

const ClimatologyChart: React.FC<{ data: MonthlyClimatologyPoint[] }> = ({ data }) => {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 8, right: 6, left: -10, bottom: 2 }}>
        <XAxis
          dataKey="month"
          tick={{ fill: '#475569', fontSize: 12, fontWeight: 500 }}
          axisLine={{ stroke: '#CBD5E1' }}
          tickLine={false}
        />
        <YAxis
          tick={{ fill: '#475569', fontSize: 12, fontWeight: 500 }}
          axisLine={false}
          tickLine={false}
          unit="mm"
        />
        <RechartsTooltip
          cursor={{ fill: 'rgba(13, 148, 136, 0.08)' }}
          contentStyle={{
            backgroundColor: '#0B1E3B',
            border: 'none',
            borderRadius: '10px',
            color: '#FFFFFF',
            fontSize: '14px',
            fontFamily: 'IBM Plex Mono, monospace',
            padding: '10px 14px',
          }}
          formatter={(val: number) => [`${val} mm/day`, 'Avg Rainfall']}
        />
        <Bar
          dataKey="meanMm"
          fill="#0D9488"
          radius={[5, 5, 0, 0]}
          isAnimationActive
          animationDuration={750}
          animationEasing="ease-out"
        />
      </BarChart>
    </ResponsiveContainer>
  );
};

export default ClimatologyChart;
