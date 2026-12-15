import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion, useReducedMotion } from 'framer-motion';
import { Activity, CloudRain, Droplets, MapPin, ShieldAlert, Waves } from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ErrorPanel, LoadingPanel } from '../components/common/LoadingErrorStates';
import { FloatingAtmosphere } from '../components/motion/FloatingAtmosphere';
import { SpatialCard, SpatialFloat } from '../components/motion/SpatialSurface';
import {
  getButtonLiftProps,
  pageRevealVariants,
  scrollRiseVariants,
  scrollStaggerVariants,
} from '../components/motion/spatialMotionPresets';
import { useRescueNet } from '../context/RescueNetContext';
import { analyzeLocation } from '../services/analysisService';

export const AnalyticsDashboardPage: React.FC = () => {
  const { selectedLocation, analysisResult, setAnalysisResult } = useRescueNet();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const shouldReduceMotion = useReducedMotion();
  const buttonLift = getButtonLiftProps(shouldReduceMotion);

  useEffect(() => {
    if (!selectedLocation) return;
    if (
      analysisResult &&
      analysisResult.location.latitude === selectedLocation.latitude &&
      analysisResult.location.longitude === selectedLocation.longitude &&
      analysisResult.location.place_name === selectedLocation.place_name &&
      analysisResult.location.district === selectedLocation.district &&
      analysisResult.location.nearest_tehsil_context === selectedLocation.nearest_tehsil_context
    ) {
      return;
    }
    setLoading(true);
    setError(null);
    void analyzeLocation(selectedLocation)
      .then((res) => {
        setAnalysisResult(res);
        setLoading(false);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : 'Unable to load dashboard data.');
        setLoading(false);
      });
  }, [selectedLocation, analysisResult, setAnalysisResult]);

  if (!selectedLocation) {
    return (
      <div className="relative flex h-full items-center justify-center overflow-hidden bg-[#020308] px-4 text-white">
        <FloatingAtmosphere variant="subtle" showEclipseRing />
        <SpatialCard
          revealMode="mount"
          floatSeed={1}
          tiltDegrees={2.2}
          className="relative z-10 max-w-md rounded-3xl border border-white/25 bg-[#050a18]/90 p-8 text-center shadow-[0_24px_60px_rgba(0,0,0,0.85)] backdrop-blur-2xl"
        >
          <SpatialFloat seed={2} amplitude={3.5}>
            <MapPin className="mx-auto h-9 w-9 text-[#00D9FF] drop-shadow-[0_0_12px_rgba(0,217,255,0.45)]" />
          </SpatialFloat>
          <h1 className="mt-4 text-2xl font-bold text-[#F4FAFF]">Select a Location to View Dashboard</h1>
          <p className="mt-2.5 text-sm font-medium leading-relaxed text-slate-100">
            Choose a Telangana district, mandal, or place to inspect flood-risk status, rainfall, river water levels, and river discharge records.
          </p>
          <motion.div {...buttonLift} className="mt-6 inline-block">
            <Link
              to="/map"
              className="inline-flex items-center gap-2 rounded-full border border-white/80 bg-white px-6 py-3 text-sm font-semibold text-[#020308] shadow-[0_0_24px_rgba(255,255,255,0.22)] transition hover:bg-indigo-50"
            >
              Select Your Location
            </Link>
          </motion.div>
        </SpatialCard>
      </div>
    );
  }

  if (loading || !analysisResult) {
    return (
      <div className="h-full bg-[#020308] px-4 py-12 text-white">
        <div className="mx-auto max-w-4xl">
          <LoadingPanel message="Loading verified flood-risk and environmental datasets..." />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="h-full bg-[#020308] px-4 py-12 text-white">
        <div className="mx-auto max-w-4xl">
          <ErrorPanel message={error} />
        </div>
      </div>
    );
  }

  const info = analysisResult;
  const dailyRainData = info.rainfall.recentDailySeries.slice(-30);
  const hourlyRainData = info.rainfall.recentHourlySeries.slice(-30);
  const hasDailyRain = dailyRainData.length > 0;
  const hasHourlyRain = hourlyRainData.length > 0;

  const waterSeries = info.waterLevel.recentHourlySeries.slice(-36);
  const dischargeSeries = info.historicalDischargeNote.recentSeries.slice(-36);

  return (
    <div className="relative h-full w-full overflow-y-auto bg-[#020308] text-white">
      <FloatingAtmosphere variant="subtle" />
      <div className="relative z-10 mx-auto max-w-6xl space-y-8 px-6 py-8 sm:px-8 lg:py-10">
        {/* Minimal Selected Location Header */}
        <motion.div
          initial="hidden"
          animate="visible"
          variants={pageRevealVariants}
          className="flex flex-col justify-between gap-4 border-b border-white/15 pb-6 sm:flex-row sm:items-end"
        >
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#00D9FF]">
              RescueNet-AI Dashboard
            </p>
            <h1 className="mt-1.5 text-2xl font-bold tracking-wide text-[#F4FAFF] drop-shadow-[0_2px_18px_rgba(0,0,0,0.9)] sm:text-3xl">
              {info.location.place_name || info.location.district || 'Selected Location'}
            </h1>
            <p className="mt-1 text-sm font-medium text-slate-100">
              {info.location.nearest_tehsil_context && !info.location.nearest_tehsil_context.includes('~')
                ? `${info.location.nearest_tehsil_context} Mandal, `
                : ''}
              {info.location.district ? `${info.location.district} District, Telangana` : 'Telangana'}
              {' · '}
              <span className="tabular-nums text-xs font-medium text-slate-200">
                {info.location.latitude.toFixed(4)}°N, {info.location.longitude.toFixed(4)}°E
              </span>
            </p>
          </div>

          <motion.div {...buttonLift}>
            <Link
              to="/map"
              className="inline-flex items-center justify-center rounded-full border border-white/30 bg-[#050a18]/85 px-5 py-2.5 text-sm font-semibold text-[#F4FAFF] backdrop-blur-md transition hover:border-[#00D9FF]/60 hover:bg-[#081226]"
            >
              Change Location
            </Link>
          </motion.div>
        </motion.div>

        {/* 1. FLOOD RISK ASSESSMENT (Most Prominent Section) */}
        <SpatialCard
          revealMode="mount"
          tiltDegrees={1.4}
          aria-labelledby="heading-flood-risk"
          className="rounded-3xl border border-white/25 bg-[#050a18]/90 p-6 shadow-[0_24px_60px_rgba(0,0,0,0.85),inset_0_1px_0_rgba(255,255,255,0.08)] backdrop-blur-2xl transition-colors hover:border-white/40 sm:p-8"
        >
          <div className="flex flex-col justify-between gap-4 border-b border-white/15 pb-6 sm:flex-row sm:items-center">
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-white/25 bg-[#081226] text-[#00D9FF]">
                <ShieldAlert className="h-6 w-6" />
              </div>
              <div>
                <h2 id="heading-flood-risk" className="text-lg font-bold tracking-wide text-[#F4FAFF] sm:text-xl">
                  Flood Risk Assessment
                </h2>
                <p className="text-xs font-medium text-slate-200">
                  Source:{' '}
                  {info.backendConnected
                    ? 'Live FastAPI Backend & Verified Environmental Datasets'
                    : 'Verified Local Environmental Datasets Archive'}
                </p>
              </div>
            </div>

            <div className="inline-flex items-center gap-2.5 self-start rounded-full border border-[#00D9FF]/35 bg-[#020612]/90 px-4 py-2 sm:self-auto">
              <span className="h-2.5 w-2.5 rounded-full bg-[#00D9FF]" />
              <span className="text-sm font-semibold text-[#00D9FF]">
                Classification Unavailable
              </span>
            </div>
          </div>

          <div className="mt-6">
            <p className="text-base font-semibold text-[#F4FAFF] sm:text-lg">
              {info.floodRiskStatus.message}
            </p>
            <p className="mt-1.5 text-sm font-medium text-slate-100">
              {info.floodRiskStatus.reason}
            </p>
          </div>

          {/* Verified Contributing Factors */}
          <div className="mt-7 grid grid-cols-1 gap-4 border-t border-white/15 pt-6 md:grid-cols-3">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#00D9FF]">
                Rainfall Factor
              </p>
              <p className="mt-1.5 text-sm font-semibold text-[#F4FAFF]">
                {info.rainfall.latestValueMm !== null
                  ? `${info.rainfall.latestValueMm} mm latest gauge (${info.rainfall.stationName})`
                  : 'Rainfall gauge archive unavailable locally'}
              </p>
              <p className="mt-1 text-xs font-medium text-slate-200">
                IMD district daily mean:{' '}
                {info.rainfall.districtDailyAverageMm !== null
                  ? `${info.rainfall.districtDailyAverageMm} mm/day`
                  : 'Unavailable'}
              </p>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#00D9FF]">
                Water-Level Factor
              </p>
              <p className="mt-1.5 text-sm font-semibold text-[#F4FAFF]">
                {info.waterLevel.latestLevelM !== null
                  ? `${info.waterLevel.latestLevelM.toFixed(2)} m at ${info.waterLevel.stationName}`
                  : 'River water-level archive unavailable locally'}
              </p>
              <p className="mt-1 text-xs font-medium text-slate-200">
                {info.officialWarnings.districtCwcStations.length > 0
                  ? `${info.officialWarnings.districtCwcStations.length} CWC reference gauge(s) in district (no overlap with telemetry gauge)`
                  : 'No calibrated CWC flood-danger threshold mapped to this telemetry gauge'}
              </p>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#00D9FF]">
                Historical Flood Footprint
              </p>
              <p className="mt-1.5 text-sm font-semibold text-[#F4FAFF]">
                {info.historicalFlood.dataAvailable === false
                  ? 'NDEM flood polygons unavailable locally'
                  : info.historicalFlood.pointInsidePolygon
                    ? 'Inside mapped 1998–2022 inundation area'
                    : `${info.historicalFlood.nearbyCount} mapped polygon(s) within 5 km`}
              </p>
              <p className="mt-1 text-xs font-medium text-slate-200">
                NDEM satellite footprints lack event dates and depths
              </p>
            </div>
          </div>
        </SpatialCard>

        {/* 2. RAINFALL MONITORING */}
        <SpatialCard
          revealMode="scroll"
          tiltDegrees={1.2}
          aria-labelledby="heading-rainfall"
          className="rounded-3xl border border-white/20 bg-[#050a18]/90 p-6 shadow-[0_20px_50px_rgba(0,0,0,0.82),inset_0_1px_0_rgba(255,255,255,0.06)] backdrop-blur-2xl transition-colors hover:border-white/35 sm:p-8"
        >
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
            <div className="flex items-center gap-3">
              <CloudRain className="h-6 w-6 text-[#00D9FF]" />
              <div>
                <h2 id="heading-rainfall" className="text-base font-bold tracking-wide text-[#F4FAFF] sm:text-lg">
                  Rainfall Monitoring
                </h2>
                <p className="text-xs font-medium text-slate-200">
                  {info.rainfall.distanceKm !== null
                    ? `Nearest station: ${info.rainfall.stationName} (${info.rainfall.distanceKm} km away)`
                    : `Station: ${info.rainfall.stationName}`}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap gap-6 text-sm">
              <div>
                <span className="block text-xs font-medium text-slate-200">Latest Gauge Reading</span>
                <span className="tabular-nums text-lg font-bold text-[#00D9FF]">
                  {info.rainfall.latestValueMm !== null ? `${info.rainfall.latestValueMm} mm` : 'Unavailable'}
                </span>
              </div>
              <div>
                <span className="block text-xs font-medium text-slate-200">District Daily Mean</span>
                <span className="tabular-nums text-lg font-bold text-[#F4FAFF]">
                  {info.rainfall.districtDailyAverageMm !== null
                    ? `${info.rainfall.districtDailyAverageMm} mm`
                    : 'Unavailable'}
                </span>
              </div>
            </div>
          </div>

          <div className="mt-6 h-60 w-full">
            {hasDailyRain ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dailyRainData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.14)" />
                  <XAxis
                    dataKey="date"
                    tick={{ fontSize: 11, fill: '#e2e8f0', fontWeight: 500 }}
                    tickFormatter={(v: string) => v.slice(5)}
                  />
                  <YAxis tick={{ fontSize: 11, fill: '#e2e8f0', fontWeight: 500 }} unit=" mm" />
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: '#040915',
                      borderColor: 'rgba(0,217,255,0.5)',
                      color: '#F4FAFF',
                      fontSize: 12,
                      fontWeight: 500,
                    }}
                  />
                  <Bar
                    dataKey="rainfall_mean_mm"
                    fill="#00D9FF"
                    radius={[4, 4, 0, 0]}
                    name="District Daily Mean (mm)"
                  />
                </BarChart>
              </ResponsiveContainer>
            ) : hasHourlyRain ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={hourlyRainData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.14)" />
                  <XAxis
                    dataKey="timestamp"
                    tick={{ fontSize: 11, fill: '#e2e8f0', fontWeight: 500 }}
                    tickFormatter={(v: string) => v.slice(5, 16)}
                  />
                  <YAxis tick={{ fontSize: 11, fill: '#e2e8f0', fontWeight: 500 }} unit=" mm" />
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: '#040915',
                      borderColor: 'rgba(0,217,255,0.5)',
                      color: '#F4FAFF',
                      fontSize: 12,
                      fontWeight: 500,
                    }}
                  />
                  <Bar
                    dataKey="value"
                    fill="#00D9FF"
                    radius={[4, 4, 0, 0]}
                    name="Gauge Rainfall (mm)"
                  />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center rounded-xl border border-white/15 bg-[#050a18]/90 text-sm font-medium text-slate-200">
                Rainfall time-series data is unavailable for this location.
              </div>
            )}
          </div>

          <div className="mt-4 flex flex-col justify-between gap-1 border-t border-[#00D9FF]/15 pt-3 text-xs font-medium text-slate-200 sm:flex-row">
            <span>
              Source: IMD 0.25° Gridded Rainfall ({info.rainfall.archiveRange ? `${info.rainfall.archiveRange[0]} to ${info.rainfall.archiveRange[1]}` : 'Archive unavailable locally'}) &amp; Telangana Rainfall Telemetry
            </span>
            <span className="tabular-nums text-[#F4FAFF]">
              Latest gauge timestamp: {info.rainfall.latestTimestamp} (Archived)
            </span>
          </div>
        </SpatialCard>

        {/* 3. WATER-LEVEL MONITORING & 4. RIVER DISCHARGE */}
        <motion.div
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, amount: 0.1 }}
          variants={scrollStaggerVariants}
          className="grid grid-cols-1 gap-8 lg:grid-cols-2"
        >
          {/* 3. WATER-LEVEL MONITORING */}
          <SpatialCard
            revealMode="none"
            variants={scrollRiseVariants}
            tiltDegrees={1.4}
            aria-labelledby="heading-water-level"
            className="flex flex-col justify-between rounded-3xl border border-white/20 bg-[#050a18]/90 p-6 shadow-[0_20px_50px_rgba(0,0,0,0.82),inset_0_1px_0_rgba(255,255,255,0.06)] backdrop-blur-2xl transition-colors hover:border-white/35 sm:p-7"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <Waves className="h-6 w-6 text-[#00D9FF]" />
                  <div>
                    <h2 id="heading-water-level" className="text-base font-bold tracking-wide text-[#F4FAFF] sm:text-lg">
                      Water-Level Monitoring
                    </h2>
                    <p className="text-xs font-medium text-slate-200">
                      {info.waterLevel.stationName}
                      {info.waterLevel.riverName ? ` · ${info.waterLevel.riverName}` : ''}
                      {info.waterLevel.distanceKm !== null ? ` (${info.waterLevel.distanceKm} km away)` : ''}
                    </p>
                  </div>
                </div>

                <div className="text-right">
                  <span className="block text-xs font-medium text-slate-200">Latest Level</span>
                  <span className="tabular-nums text-lg font-bold text-[#00D9FF]">
                    {info.waterLevel.latestLevelM !== null ? `${info.waterLevel.latestLevelM.toFixed(2)} m` : 'Unavailable'}
                  </span>
                </div>
              </div>

              <div className="mt-5 h-56 w-full">
                {waterSeries.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={waterSeries}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.14)" />
                      <XAxis
                        dataKey="timestamp"
                        tick={{ fontSize: 10, fill: '#e2e8f0', fontWeight: 500 }}
                        tickFormatter={(v: string) => v.slice(5, 16)}
                      />
                      <YAxis domain={['auto', 'auto']} tick={{ fontSize: 10, fill: '#e2e8f0', fontWeight: 500 }} unit=" m" />
                      <RechartsTooltip
                        contentStyle={{
                          backgroundColor: '#040915',
                          borderColor: 'rgba(0,217,255,0.5)',
                          color: '#F4FAFF',
                          fontSize: 12,
                          fontWeight: 500,
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="value"
                        stroke="#00D9FF"
                        fill="#00D9FF"
                        fillOpacity={0.22}
                        name="Water Level (m)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center rounded-xl border border-white/15 bg-[#050a18]/90 text-sm font-medium text-slate-200">
                    Water-level time-series data is unavailable for this station.
                  </div>
                )}
              </div>
            </div>

            <div className="mt-4 space-y-1 border-t border-[#00D9FF]/15 pt-3 text-xs font-medium text-slate-200">
              <div>Source: Telangana River Water-Level Telemetry</div>
              <div className="tabular-nums text-[#F4FAFF]">
                Latest timestamp: {info.waterLevel.latestTimestamp} (Archived)
              </div>
            </div>
          </SpatialCard>

          {/* 4. RIVER DISCHARGE */}
          <SpatialCard
            revealMode="none"
            variants={scrollRiseVariants}
            tiltDegrees={1.4}
            aria-labelledby="heading-river-discharge"
            className="flex flex-col justify-between rounded-3xl border border-white/20 bg-[#050a18]/90 p-6 shadow-[0_20px_50px_rgba(0,0,0,0.82),inset_0_1px_0_rgba(255,255,255,0.06)] backdrop-blur-2xl transition-colors hover:border-white/35 sm:p-7"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <Activity className="h-6 w-6 text-[#00D9FF]" />
                  <div>
                    <h2 id="heading-river-discharge" className="text-base font-bold tracking-wide text-[#F4FAFF] sm:text-lg">
                      River Discharge
                    </h2>
                    <p className="text-xs font-medium text-slate-200">
                      {info.historicalDischargeNote.stationName}
                      {info.historicalDischargeNote.riverName
                        ? ` · ${info.historicalDischargeNote.riverName}`
                        : ''}
                      {info.historicalDischargeNote.distanceKm !== null
                        ? ` (${info.historicalDischargeNote.distanceKm} km away)`
                        : ''}
                    </p>
                  </div>
                </div>

                <div className="text-right">
                  <span className="block text-xs font-medium text-slate-200">Latest Archived Flow</span>
                  <span className="tabular-nums text-lg font-bold text-[#00D9FF]">
                    {info.historicalDischargeNote.latestValueM3s !== null
                      ? `${info.historicalDischargeNote.latestValueM3s.toFixed(2)} m³/s`
                      : 'Unavailable'}
                  </span>
                </div>
              </div>

              <div className="mt-5 h-56 w-full">
                {dischargeSeries.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={dischargeSeries}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.14)" />
                      <XAxis
                        dataKey="timestamp"
                        tick={{ fontSize: 10, fill: '#e2e8f0', fontWeight: 500 }}
                        tickFormatter={(v: string) => v.slice(2, 10)}
                      />
                      <YAxis tick={{ fontSize: 10, fill: '#e2e8f0', fontWeight: 500 }} unit=" m³/s" />
                      <RechartsTooltip
                        contentStyle={{
                          backgroundColor: '#040915',
                          borderColor: 'rgba(0,217,255,0.5)',
                          color: '#F4FAFF',
                          fontSize: 12,
                          fontWeight: 500,
                        }}
                      />
                      <Bar
                        dataKey="value"
                        fill="#00D9FF"
                        radius={[3, 3, 0, 0]}
                        name="River Discharge (m³/s)"
                      />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center rounded-xl border border-white/15 bg-[#050a18]/90 text-sm font-medium text-slate-200">
                    River discharge time-series data is unavailable for this station.
                  </div>
                )}
              </div>
            </div>

            <div className="mt-4 space-y-1 border-t border-[#00D9FF]/15 pt-3 text-xs font-medium text-slate-200">
              <div className="flex items-center gap-1.5 text-amber-300">
                <Droplets className="h-3.5 w-3.5 shrink-0" />
                <span>Historical Archive Only ({info.historicalDischargeNote.dateRange}) — Not Current</span>
              </div>
              <div className="tabular-nums text-[#F4FAFF]">
                Latest archived timestamp: {info.historicalDischargeNote.latestTimestamp} ({info.historicalDischargeNote.obsCount} records)
              </div>
            </div>
          </SpatialCard>
        </motion.div>
      </div>
    </div>
  );
};
