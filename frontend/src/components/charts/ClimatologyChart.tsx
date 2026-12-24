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
      <BarChart data={data} margin={{ top: 6, right: 4, left: -18, bottom: 0 }}>
        <XAxis
          dataKey="month"
          tick={{ fill: '#64748B', fontSize: 10 }}
          axisLine={{ stroke: '#E2E8F0' }}
          tickLine={false}
        />
        <YAxis
          tick={{ fill: '#64748B', fontSize: 10 }}
          axisLine={false}
          tickLine={false}
          unit="mm"
        />
        <RechartsTooltip
          cursor={{ fill: 'rgba(13, 148, 136, 0.08)' }}
          contentStyle={{
            backgroundColor: '#0B1E3B',
            border: 'none',
            borderRadius: '8px',
            color: '#FFFFFF',
            fontSize: '12px',
            padding: '8px 10px',
          }}
          formatter={(val: number) => [`${val} mm/day`, 'Avg Rainfall']}
        />
        <Bar
          dataKey="meanMm"
          fill="#0D9488"
          radius={[4, 4, 0, 0]}
          isAnimationActive
          animationDuration={750}
          animationEasing="ease-out"
        />
      </BarChart>
    </ResponsiveContainer>
  );
};

export default ClimatologyChart;
