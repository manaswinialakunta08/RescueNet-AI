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
      <div className="relative flex h-full items-center justify-center overflow-hidden bg-[#F7F7F5] px-4 text-[#202020]">
        <FloatingAtmosphere variant="subtle" />
        <SpatialCard
          revealMode="mount"
          floatSeed={1}
          tiltDegrees={2.2}
          className="relative z-10 max-w-md rounded-2xl border border-[#E8E9E6] bg-white p-8 text-center shadow-sm"
        >
          <SpatialFloat seed={2} amplitude={3.5}>
            <MapPin className="mx-auto h-9 w-9 text-[#347F76]" />
          </SpatialFloat>
          <h1 className="mt-4 font-serif text-2xl font-bold leading-[1.1] tracking-[-0.028em] text-[#202020]">Select a Location to View Dashboard</h1>
          <p className="mt-2.5 text-sm font-medium leading-relaxed text-[#454545]">
            Choose a Telangana district, mandal, or place to inspect flood-risk status, rainfall, river water levels, and river discharge records.
          </p>
          <motion.div {...buttonLift} className="mt-6 inline-block">
            <Link
              to="/map"
              className="inline-flex items-center gap-2 rounded-full bg-[#347F76] px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-[#2B6B63]"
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
      <div className="h-full bg-[#F7F7F5] px-4 py-12 text-[#202020]">
        <div className="mx-auto max-w-4xl">
          <LoadingPanel message="Loading verified flood-risk and environmental datasets..." />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="h-full bg-[#F7F7F5] px-4 py-12 text-[#202020]">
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
    <div className="relative h-full w-full overflow-y-auto bg-[#F7F7F5] text-[#202020]">
      <FloatingAtmosphere variant="subtle" />
      <div className="relative z-10 mx-auto max-w-6xl space-y-8 px-6 py-8 sm:px-8 lg:py-10">
        {/* Minimal Selected Location Header */}
        <motion.div
          initial="hidden"
          animate="visible"
          variants={pageRevealVariants}
          className="flex flex-col justify-between gap-4 border-b border-[#E8E9E6] pb-6 sm:flex-row sm:items-end"
        >
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#347F76]">
              RescueNet-AI Dashboard
            </p>
            <h1 className="mt-1.5 font-serif text-2xl font-bold leading-[1.08] tracking-[-0.03em] text-[#202020] sm:text-3xl">
              {info.location.place_name || info.location.district || 'Selected Location'}
            </h1>
            <p className="mt-1 text-sm font-medium text-[#454545]">
              {info.location.nearest_tehsil_context && !info.location.nearest_tehsil_context.includes('~')
                ? `${info.location.nearest_tehsil_context} Mandal, `
                : ''}
              {info.location.district ? `${info.location.district} District, Telangana` : 'Telangana'}
              {' · '}
              <span className="tabular-nums text-xs font-semibold text-[#555555]">
                {info.location.latitude.toFixed(4)}°N, {info.location.longitude.toFixed(4)}°E
              </span>
            </p>
          </div>

          <motion.div {...buttonLift}>
            <Link
              to="/map"
              className="inline-flex items-center justify-center rounded-full border border-[#E8E9E6] bg-white px-5 py-2.5 text-sm font-semibold text-[#202020] shadow-sm transition hover:border-[#347F76]/40 hover:bg-[#DCEFEB]/40"
            >
              Change Location
            </Link>
          </motion.div>
        </motion.div>

        {/* 1. FLOOD RISK ASSESSMENT (Most Prominent Section) */}
        <SpatialCard
          revealMode="mount"
          floatSeed={1}
          floatAmplitude={3.5}
          tiltDegrees={1.4}
          aria-labelledby="heading-flood-risk"
          className="rounded-2xl border border-[#E8E9E6] bg-white p-6 shadow-[0_1px_2px_rgba(32,32,32,0.03)] transition-colors hover:border-[#347F76]/35 sm:p-8"
        >
          <div className="flex flex-col justify-between gap-4 border-b border-[#E8E9E6] pb-6 sm:flex-row sm:items-center">
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-[#DCEFEB] bg-[#DCEFEB]/60 text-[#347F76]">
                <ShieldAlert className="h-6 w-6" />
              </div>
              <div>
                <h2 id="heading-flood-risk" className="font-sans text-xl font-bold leading-[1.2] tracking-tight text-[#202020] sm:text-2xl">
                  Flood Risk Assessment
                </h2>
                <p className="text-xs font-medium text-[#555555]">
                  Source:{' '}
                  {info.backendConnected
                    ? 'Live FastAPI Backend & Verified Environmental Datasets'
                    : 'Verified Local Environmental Datasets Archive'}
                </p>
              </div>
            </div>

            <div className="inline-flex items-center gap-2.5 self-start rounded-full border border-[#E8E9E6] bg-[#F7F7F5] px-4 py-2 sm:self-auto">
              <span className="h-2.5 w-2.5 rounded-full bg-[#555555]" />
              <span className="text-sm font-semibold text-[#202020]">
                Classification Unavailable
              </span>
            </div>
          </div>

          <div className="mt-6">
            <p className="text-base font-semibold text-[#202020] sm:text-lg">
              {info.floodRiskStatus.message}
            </p>
            <p className="mt-1.5 text-sm font-medium text-[#454545]">
              {info.floodRiskStatus.reason}
            </p>
          </div>

          {/* Verified Contributing Factors */}
          <div className="mt-7 grid grid-cols-1 gap-4 border-t border-[#E8E9E6] pt-6 md:grid-cols-3">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#347F76]">
                Rainfall Factor
              </p>
              <p className="mt-1.5 text-sm font-semibold text-[#202020]">
                {info.rainfall.latestValueMm !== null
                  ? `${info.rainfall.latestValueMm} mm latest gauge (${info.rainfall.stationName})`
                  : 'Rainfall gauge archive unavailable locally'}
              </p>
              <p className="mt-1 text-xs font-medium text-[#454545]">
                IMD district daily mean:{' '}
                {info.rainfall.districtDailyAverageMm !== null
                  ? `${info.rainfall.districtDailyAverageMm} mm/day`
                  : 'Unavailable'}
              </p>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#277FA8]">
                Water-Level Factor
              </p>
              <p className="mt-1.5 text-sm font-semibold text-[#202020]">
                {info.waterLevel.latestLevelM !== null
                  ? `${info.waterLevel.latestLevelM.toFixed(2)} m at ${info.waterLevel.stationName}`
                  : 'River water-level archive unavailable locally'}
              </p>
              <p className="mt-1 text-xs font-medium text-[#454545]">
                {info.officialWarnings.districtCwcStations.length > 0
                  ? `${info.officialWarnings.districtCwcStations.length} CWC reference gauge(s) in district (no overlap with telemetry gauge)`
                  : 'No calibrated CWC flood-danger threshold mapped to this telemetry gauge'}
              </p>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#347F76]">
                Historical Flood Footprint
              </p>
              <p className="mt-1.5 text-sm font-semibold text-[#202020]">
                {info.historicalFlood.dataAvailable === false
                  ? 'NDEM flood polygons unavailable locally'
                  : info.historicalFlood.pointInsidePolygon
                    ? 'Inside mapped 1998–2022 inundation area'
                    : `${info.historicalFlood.nearbyCount} mapped polygon(s) within 5 km`}
              </p>
              <p className="mt-1 text-xs font-medium text-[#454545]">
                NDEM satellite footprints lack event dates and depths
              </p>
            </div>
          </div>
        </SpatialCard>

        {/* 2. RAINFALL MONITORING */}
        <SpatialCard
          revealMode="mount"
          floatSeed={2}
          floatAmplitude={4.8}
          tiltDegrees={1.2}
          aria-labelledby="heading-rainfall"
          className="rounded-2xl border border-[#E8E9E6] bg-white p-6 shadow-[0_1px_2px_rgba(32,32,32,0.03)] transition-colors hover:border-[#347F76]/35 sm:p-8"
        >
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
            <div className="flex items-center gap-3">
              <CloudRain className="h-6 w-6 text-[#347F76]" />
              <div>
                <h2 id="heading-rainfall" className="font-sans text-lg font-semibold leading-[1.2] tracking-tight text-[#202020] sm:text-xl">
                  Rainfall Monitoring
                </h2>
                <p className="text-xs font-medium text-[#454545]">
                  {info.rainfall.distanceKm !== null
                    ? `Nearest station: ${info.rainfall.stationName} (${info.rainfall.distanceKm} km away)`
                    : `Station: ${info.rainfall.stationName}`}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap gap-6 text-sm">
              <div>
                <span className="block text-xs font-semibold text-[#555555]">Latest Gauge Reading</span>
                <span className="tabular-nums text-lg font-bold text-[#347F76]">
                  {info.rainfall.latestValueMm !== null ? `${info.rainfall.latestValueMm} mm` : 'Unavailable'}
                </span>
              </div>
              <div>
                <span className="block text-xs font-semibold text-[#555555]">District Daily Mean</span>
                <span className="tabular-nums text-lg font-bold text-[#202020]">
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
                  <CartesianGrid strokeDasharray="3 3" stroke="#E8E9E6" />
                  <XAxis
                    dataKey="date"
                    stroke="#E8E9E6"
                    tick={{ fontSize: 11, fill: '#454545', fontWeight: 500 }}
                    tickFormatter={(v: string) => v.slice(5)}
                  />
                  <YAxis stroke="#E8E9E6" tick={{ fontSize: 11, fill: '#454545', fontWeight: 500 }} unit=" mm" />
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: '#FFFFFF',
                      borderColor: '#E8E9E6',
                      borderRadius: '10px',
                      color: '#202020',
                      fontSize: 12,
                      fontWeight: 600,
                      boxShadow: '0 4px 14px rgba(32,32,32,0.08)',
                    }}
                  />
                  <Bar
                    dataKey="rainfall_mean_mm"
                    fill="#347F76"
                    radius={[4, 4, 0, 0]}
                    name="District Daily Mean (mm)"
                  />
                </BarChart>
              </ResponsiveContainer>
            ) : hasHourlyRain ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={hourlyRainData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E8E9E6" />
                  <XAxis
                    dataKey="timestamp"
                    stroke="#E8E9E6"
                    tick={{ fontSize: 11, fill: '#454545', fontWeight: 500 }}
                    tickFormatter={(v: string) => v.slice(5, 16)}
                  />
                  <YAxis stroke="#E8E9E6" tick={{ fontSize: 11, fill: '#454545', fontWeight: 500 }} unit=" mm" />
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: '#FFFFFF',
                      borderColor: '#E8E9E6',
                      borderRadius: '10px',
                      color: '#202020',
                      fontSize: 12,
                      fontWeight: 600,
                      boxShadow: '0 4px 14px rgba(32,32,32,0.08)',
                    }}
                  />
                  <Bar
                    dataKey="value"
                    fill="#347F76"
                    radius={[4, 4, 0, 0]}
                    name="Gauge Rainfall (mm)"
                  />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] text-sm font-medium text-[#555555]">
                Rainfall time-series data is unavailable for this location.
              </div>
            )}
          </div>

          <div className="mt-4 flex flex-col justify-between gap-1 border-t border-[#E8E9E6] pt-3 text-xs font-medium text-[#555555] sm:flex-row">
            <span>
              Source: IMD 0.25° Gridded Rainfall ({info.rainfall.archiveRange ? `${info.rainfall.archiveRange[0]} to ${info.rainfall.archiveRange[1]}` : 'Archive unavailable locally'}) &amp; Telangana Rainfall Telemetry
            </span>
            <span className="tabular-nums font-semibold text-[#202020]">
              Latest gauge timestamp: {info.rainfall.latestTimestamp} (Archived)
            </span>
          </div>
        </SpatialCard>

        {/* 3. WATER-LEVEL MONITORING & 4. RIVER DISCHARGE */}
        <motion.div
          initial="hidden"
          animate="visible"
          variants={scrollStaggerVariants}
          className="grid grid-cols-1 gap-8 lg:grid-cols-2"
        >
          {/* 3. WATER-LEVEL MONITORING */}
          <SpatialCard
            revealMode="none"
            floatSeed={3}
            floatAmplitude={3.5}
            variants={scrollRiseVariants}
            tiltDegrees={1.4}
            aria-labelledby="heading-water-level"
            className="flex flex-col justify-between rounded-2xl border border-[#E8E9E6] bg-white p-6 shadow-[0_1px_2px_rgba(32,32,32,0.03)] transition-colors hover:border-[#277FA8]/40 sm:p-7"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <Waves className="h-6 w-6 text-[#277FA8]" />
                  <div>
                    <h2 id="heading-water-level" className="font-sans text-lg font-semibold leading-[1.2] tracking-tight text-[#202020] sm:text-xl">
                      Water-Level Monitoring
                    </h2>
                    <p className="text-xs font-medium text-[#454545]">
                      {info.waterLevel.stationName}
                      {info.waterLevel.riverName ? ` · ${info.waterLevel.riverName}` : ''}
                      {info.waterLevel.distanceKm !== null ? ` (${info.waterLevel.distanceKm} km away)` : ''}
                    </p>
                  </div>
                </div>

                <div className="text-right">
                  <span className="block text-xs font-semibold text-[#555555]">Latest Level</span>
                  <span className="tabular-nums text-lg font-bold text-[#277FA8]">
                    {info.waterLevel.latestLevelM !== null ? `${info.waterLevel.latestLevelM.toFixed(2)} m` : 'Unavailable'}
                  </span>
                </div>
              </div>

              <div className="mt-5 h-56 w-full">
                {waterSeries.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={waterSeries}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E8E9E6" />
                      <XAxis
                        dataKey="timestamp"
                        stroke="#E8E9E6"
                        tick={{ fontSize: 10, fill: '#454545', fontWeight: 500 }}
                        tickFormatter={(v: string) => v.slice(5, 16)}
                      />
                      <YAxis domain={['auto', 'auto']} stroke="#E8E9E6" tick={{ fontSize: 10, fill: '#454545', fontWeight: 500 }} unit=" m" />
                      <RechartsTooltip
                        contentStyle={{
                          backgroundColor: '#FFFFFF',
                          borderColor: '#E8E9E6',
                          borderRadius: '10px',
                          color: '#202020',
                          fontSize: 12,
                          fontWeight: 600,
                          boxShadow: '0 4px 14px rgba(32,32,32,0.08)',
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="value"
                        stroke="#277FA8"
                        fill="#277FA8"
                        fillOpacity={0.14}
                        name="Water Level (m)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] text-sm font-medium text-[#555555]">
                    Water-level time-series data is unavailable for this station.
                  </div>
                )}
              </div>
            </div>

            <div className="mt-4 space-y-1 border-t border-[#E8E9E6] pt-3 text-xs font-medium text-[#555555]">
              <div>Source: Telangana River Water-Level Telemetry</div>
              <div className="tabular-nums font-semibold text-[#202020]">
                Latest timestamp: {info.waterLevel.latestTimestamp} (Archived)
              </div>
            </div>
          </SpatialCard>

          {/* 4. RIVER DISCHARGE */}
          <SpatialCard
            revealMode="none"
            floatSeed={5}
            floatAmplitude={3.5}
            variants={scrollRiseVariants}
            tiltDegrees={1.4}
            aria-labelledby="heading-river-discharge"
            className="flex flex-col justify-between rounded-2xl border border-[#E8E9E6] bg-white p-6 shadow-[0_1px_2px_rgba(32,32,32,0.03)] transition-colors hover:border-[#347F76]/35 sm:p-7"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <Activity className="h-6 w-6 text-[#347F76]" />
                  <div>
                    <h2 id="heading-river-discharge" className="font-sans text-lg font-semibold leading-[1.2] tracking-tight text-[#202020] sm:text-xl">
                      River Discharge
                    </h2>
                    <p className="text-xs font-medium text-[#454545]">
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
                  <span className="block text-xs font-semibold text-[#555555]">Latest Archived Flow</span>
                  <span className="tabular-nums text-lg font-bold text-[#347F76]">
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
                      <CartesianGrid strokeDasharray="3 3" stroke="#E8E9E6" />
                      <XAxis
                        dataKey="timestamp"
                        stroke="#E8E9E6"
                        tick={{ fontSize: 10, fill: '#454545', fontWeight: 500 }}
                        tickFormatter={(v: string) => v.slice(2, 10)}
                      />
                      <YAxis stroke="#E8E9E6" tick={{ fontSize: 10, fill: '#454545', fontWeight: 500 }} unit=" m³/s" />
                      <RechartsTooltip
                        contentStyle={{
                          backgroundColor: '#FFFFFF',
                          borderColor: '#E8E9E6',
                          borderRadius: '10px',
                          color: '#202020',
                          fontSize: 12,
                          fontWeight: 600,
                          boxShadow: '0 4px 14px rgba(32,32,32,0.08)',
                        }}
                      />
                      <Bar
                        dataKey="value"
                        fill="#347F76"
                        radius={[3, 3, 0, 0]}
                        name="River Discharge (m³/s)"
                      />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] text-sm font-medium text-[#555555]">
                    River discharge time-series data is unavailable for this station.
                  </div>
                )}
              </div>
            </div>

            <div className="mt-4 space-y-1 border-t border-[#E8E9E6] pt-3 text-xs font-medium text-[#555555]">
              <div className="flex items-center gap-1.5 font-semibold text-[#277FA8]">
                <Droplets className="h-3.5 w-3.5 shrink-0" />
                <span>Historical Archive Only ({info.historicalDischargeNote.dateRange}) — Not Current</span>
              </div>
              <div className="tabular-nums font-semibold text-[#202020]">
                Latest archived timestamp: {info.historicalDischargeNote.latestTimestamp} ({info.historicalDischargeNote.obsCount} records)
              </div>
            </div>
          </SpatialCard>
        </motion.div>
      </div>
    </div>
  );
};
