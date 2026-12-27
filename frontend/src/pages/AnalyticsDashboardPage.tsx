import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Activity,
  AlertCircle,
  ArrowRight,
  CloudRain,
  Droplets,
  Info,
  MapPin,
  Waves,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { DataStatusBadge } from '../components/common/DataStatusBadge';
import { ErrorPanel, LoadingPanel } from '../components/common/LoadingErrorStates';
import { WeatherFloodRiskPanel } from '../components/dashboard/WeatherFloodRiskPanel';
import {
  AmbientOrbs,
  CountUpNumber,
  SAAS_EASE,
  ScrollReveal,
} from '../components/motion/SaaSMotion';
import { useRescueNet } from '../context/RescueNetContext';
import { useWeatherFloodRisk } from '../hooks/useWeatherFloodRisk';
import { analyzeLocation } from '../services/analysisService';
import {
  loadVerifiedAdminHierarchy,
  loadVerifiedStaticData,
  type CachedStaticData,
} from '../services/locationService';

const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const CHART_TOOLTIP_STYLE = {
  backgroundColor: '#0B1E3B',
  border: 'none',
  borderRadius: '10px',
  color: '#FFFFFF',
  fontSize: '14px',
  fontFamily: 'IBM Plex Mono, monospace',
  padding: '10px 14px',
  boxShadow: '0 10px 24px rgba(11, 30, 59, 0.28)',
};

type PrimaryChartTab = 'rainfall' | 'water' | 'discharge' | 'historical';

export const AnalyticsDashboardPage: React.FC = () => {
  const { selectedLocation, analysisResult, setAnalysisResult } = useRescueNet();
  const [staticData, setStaticData] = useState<CachedStaticData | null>(null);
  const [loadingStatic, setLoadingStatic] = useState(true);
  const [loadingLoc, setLoadingLoc] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [activeTab, setActiveTab] = useState<PrimaryChartTab>('rainfall');
  const [selectedDistrictFilter, setSelectedDistrictFilter] = useState<string>('Mulugu');
  const [selectedWlStation, setSelectedWlStation] = useState<string>('');
  const [selectedDischargeStation, setSelectedDischargeStation] = useState<string>('BAYYARAM');

  const [districtCoordsMap, setDistrictCoordsMap] = useState<
    Record<string, { lat: number; lon: number }>
  >({});

  const fetchStatic = useCallback(async () => {
    setLoadingStatic(true);
    setError(null);
    try {
      const bundle = await loadVerifiedStaticData();
      setStaticData(bundle);
      if (selectedLocation?.district) {
        setSelectedDistrictFilter(selectedLocation.district);
      } else if (bundle.imdSummary.district_overall.length > 0) {
        setSelectedDistrictFilter(bundle.imdSummary.district_overall[0].district);
      }
      if (bundle.stations.water_level.length > 0) {
        setSelectedWlStation(bundle.stations.water_level[0].station);
      }
      if (bundle.stations.discharge.length > 0) {
        const bay = bundle.stations.discharge.find((s) => s.station === 'BAYYARAM');
        setSelectedDischargeStation((bay ?? bundle.stations.discharge[0]).station);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load monitoring datasets.');
    } finally {
      setLoadingStatic(false);
    }
  }, [selectedLocation?.district]);

  useEffect(() => {
    void fetchStatic();
  }, [fetchStatic]);

  useEffect(() => {
    let active = true;
    void loadVerifiedAdminHierarchy()
      .then((hier) => {
        if (!active) return;
        const map: Record<string, { lat: number; lon: number }> = {};
        for (const d of hier.districts) {
          map[d.name.toLowerCase()] = { lat: d.lat, lon: d.lon };
        }
        setDistrictCoordsMap(map);
      })
      .catch(() => {
        // Optional fallback coordinate lookup only; selectedLocation works independently
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedLocation) return;
    if (
      analysisResult &&
      analysisResult.location.latitude === selectedLocation.latitude &&
      analysisResult.location.longitude === selectedLocation.longitude &&
      analysisResult.location.district === selectedLocation.district
    ) {
      return;
    }
    setLoadingLoc(true);
    void analyzeLocation(selectedLocation)
      .then((res) => {
        setAnalysisResult(res);
        setLoadingLoc(false);
      })
      .catch(() => {
        setLoadingLoc(false);
      });
  }, [selectedLocation, analysisResult, setAnalysisResult]);

  const activeDistrictName = selectedLocation?.district || selectedDistrictFilter;

  const activeRiskTarget = useMemo(() => {
    if (selectedLocation) {
      return {
        latitude: selectedLocation.latitude,
        longitude: selectedLocation.longitude,
        district: selectedLocation.district,
        mandal: selectedLocation.nearest_tehsil_context,
        place_name: selectedLocation.place_name ?? null,
        label: selectedLocation.place_name || selectedLocation.district || 'Selected Location',
      };
    }
    const distCoords = districtCoordsMap[selectedDistrictFilter.toLowerCase()];
    if (distCoords) {
      return {
        latitude: distCoords.lat,
        longitude: distCoords.lon,
        district: selectedDistrictFilter,
        mandal: null,
        place_name: null,
        label: `${selectedDistrictFilter} District`,
      };
    }
    return null;
  }, [selectedLocation, districtCoordsMap, selectedDistrictFilter]);

  const {
    assessment: weatherRisk,
    loading: loadingRisk,
    error: riskError,
    errorKind: riskErrorKind,
    retry: retryWeatherRisk,
  } = useWeatherFloodRisk(activeRiskTarget);

  const districtNames = useMemo(
    () =>
      (staticData?.imdSummary.district_overall ?? [])
        .map((d) => d.district)
        .sort((a, b) => a.localeCompare(b)),
    [staticData]
  );

  const activeDistrictStats = useMemo(
    () =>
      staticData?.imdSummary.district_overall.find(
        (d) => d.district.toLowerCase() === activeDistrictName.toLowerCase()
      ) ?? null,
    [staticData, activeDistrictName]
  );

  const activeDistrictFloodSummary = useMemo(
    () =>
      staticData?.ndemDistrictSummary.find(
        (d) => d.district.toLowerCase() === activeDistrictName.toLowerCase()
      ) ?? null,
    [staticData, activeDistrictName]
  );

  const monthlyRainfallData = useMemo(
    () =>
      (staticData?.imdSummary.monthly_summary ?? []).map((m) => ({
        month: MONTH_NAMES[m.month - 1] || `M${m.month}`,
        meanMm: Number(m.mean_mm.toFixed(2)),
        rainyPct: Number(m.rainy_day_pct.toFixed(1)),
      })),
    [staticData]
  );

  const districtDailyData = useMemo(() => {
    if (analysisResult && analysisResult.rainfall.recentDailySeries.length > 0) {
      return analysisResult.rainfall.recentDailySeries.map((pt) => ({
        label: pt.date.slice(5),
        meanMm: Number(pt.rainfall_mean_mm.toFixed(2)),
        maxMm: Number(pt.rainfall_max_mm.toFixed(2)),
      }));
    }
    const pts = staticData?.imdSummary.recent_district_daily[selectedDistrictFilter] ?? [];
    return pts.map((pt) => ({
      label: pt.date.slice(5),
      meanMm: Number(pt.rainfall_mean_mm.toFixed(2)),
      maxMm: Number(pt.rainfall_max_mm.toFixed(2)),
    }));
  }, [analysisResult, staticData, selectedDistrictFilter]);

  const activeWlStationObj = useMemo(
    () =>
      staticData?.stations.water_level.find((w) => w.station === selectedWlStation) ??
      staticData?.stations.water_level[0] ??
      null,
    [staticData, selectedWlStation]
  );

  const waterSeries = useMemo(() => {
    if (analysisResult && analysisResult.waterLevel.recentHourlySeries.length > 0) {
      return analysisResult.waterLevel.recentHourlySeries.map((pt) => ({
        label: pt.timestamp.slice(5, 16),
        levelM: pt.value,
      }));
    }
    return (activeWlStationObj?.recent_series ?? []).map((pt) => ({
      label: pt.timestamp.slice(5, 16),
      levelM: pt.value,
    }));
  }, [analysisResult, activeWlStationObj]);

  const activeDischargeObj = useMemo(
    () =>
      staticData?.stations.discharge.find((s) => s.station === selectedDischargeStation) ??
      staticData?.stations.discharge[0] ??
      null,
    [staticData, selectedDischargeStation]
  );

  const dischargeSeries = useMemo(() => {
    if (analysisResult && analysisResult.historicalDischargeNote.recentSeries.length > 0) {
      return analysisResult.historicalDischargeNote.recentSeries.map((pt) => ({
        label: pt.timestamp.slice(0, 10),
        dischargeM3s: pt.value,
      }));
    }
    return (activeDischargeObj?.recent_series ?? []).map((pt) => ({
      label: pt.timestamp.slice(0, 10),
      dischargeM3s: pt.value,
    }));
  }, [analysisResult, activeDischargeObj]);

  const topDistrictsData = useMemo(() => {
    return [...(staticData?.imdSummary.district_overall ?? [])]
      .sort((a, b) => b.mean_daily_mm - a.mean_daily_mm)
      .slice(0, 8)
      .map((d) => ({
        name: d.district.length > 14 ? `${d.district.slice(0, 13)}…` : d.district,
        meanMm: Number(d.mean_daily_mm.toFixed(2)),
      }));
  }, [staticData]);

  if (loadingStatic || loadingLoc) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <LoadingPanel message="Loading Telangana environmental monitoring data..." />
      </div>
    );
  }

  if (error || !staticData) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-14 sm:px-6 lg:px-8">
        <ErrorPanel
          title="Unable to Load Dashboard Data"
          message={error || 'Verified datasets are unavailable.'}
          onRetry={fetchStatic}
        />
      </div>
    );
  }

  const activeRainStationLabel = analysisResult
    ? analysisResult.rainfall.stationName
    : `${selectedDistrictFilter} district summary`;
  const activeWaterStationLabel = analysisResult
    ? analysisResult.waterLevel.stationName
    : activeWlStationObj?.station ?? '—';

  const latestRainfallValue =
    analysisResult?.rainfall.latestValueMm !== null &&
    analysisResult?.rainfall.latestValueMm !== undefined
      ? analysisResult.rainfall.latestValueMm
      : null;

  const latestWaterValue =
    analysisResult?.waterLevel.latestLevelM !== null &&
    analysisResult?.waterLevel.latestLevelM !== undefined
      ? analysisResult.waterLevel.latestLevelM
      : activeWlStationObj
      ? activeWlStationObj.latest_value
      : null;

  const polygonCountValue = analysisResult
    ? analysisResult.historicalFlood.districtPolygonCount
    : activeDistrictFloodSummary
    ? activeDistrictFloodSummary.primary_polygon_count
    : 1949;

  const tabs: Array<{ id: PrimaryChartTab; label: string }> = [
    { id: 'rainfall', label: 'Rainfall Trends' },
    { id: 'water', label: 'Water Levels' },
    { id: 'discharge', label: 'River Discharge' },
    { id: 'historical', label: 'Seasonal Analysis' },
  ];

  return (
    <div className="bg-[#F5F8FC] text-[#0F172A]">
      {/* Page Header */}
      <section className="relative overflow-hidden border-b border-slate-200/80 bg-white">
        <AmbientOrbs variant="light" />
        <div className="relative mx-auto flex max-w-7xl flex-col justify-between gap-6 px-4 py-10 sm:px-6 md:flex-row md:items-end lg:px-8 lg:py-12">
          <div>
            <p className="rn-eyebrow">Environmental Overview</p>
            <h1 className="rn-page-title mt-3 text-[#0B1E3B]">
              {selectedLocation
                ? `${selectedLocation.place_name || selectedLocation.district} — Dashboard`
                : 'Monitoring Dashboard'}
            </h1>
            <p className="rn-body mt-2.5 max-w-2xl text-slate-600">
              {selectedLocation
                ? `Showing available observations and historical records for ${selectedLocation.district ?? 'Telangana'} District.`
                : 'Statewide rainfall, river water-level trends, historical discharge records, and district-level insights.'}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {!selectedLocation && districtNames.length > 0 && (
              <select
                aria-label="Filter dashboard district"
                value={selectedDistrictFilter}
                onChange={(e) => setSelectedDistrictFilter(e.target.value)}
                className="h-12 rounded-xl border border-slate-300 bg-white px-4 text-[15px] font-semibold text-[#0B1E3B] shadow-sm transition focus:border-[#0D9488] focus:outline-none focus:ring-2 focus:ring-teal-100"
              >
                {districtNames.map((name) => (
                  <option key={name} value={name}>
                    {name} District
                  </option>
                ))}
              </select>
            )}
            <Link
              to="/assessment"
              className="rn-btn group inline-flex h-12 items-center gap-2 rounded-xl bg-[#0B1E3B] px-5 text-[16px] font-semibold text-white shadow-sm hover:bg-[#0F766E]"
            >
              <MapPin className="h-4 w-4 text-teal-300 transition-transform duration-200 group-hover:-translate-y-0.5" />
              <span>{selectedLocation ? 'Update Location' : 'Select Location'}</span>
              <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" />
            </Link>
          </div>
        </div>
      </section>

      <div className="mx-auto max-w-7xl space-y-8 px-4 py-10 sm:px-6 lg:px-8 lg:py-12">
        {/* Unified 4-KPI Monitoring Bar */}
        <motion.section
          key={activeDistrictName}
          initial={{ opacity: 0.65, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.32, ease: SAAS_EASE }}
          aria-label="Key monitoring statistics"
          className="saas-panel overflow-hidden"
        >
          <div className="grid grid-cols-1 divide-y divide-slate-200/80 sm:grid-cols-2 sm:divide-y-0 lg:grid-cols-4 lg:divide-x">
            <div className="p-6 transition-colors hover:bg-slate-50/60 sm:border-b sm:border-r sm:border-slate-200/80 lg:border-b-0 lg:border-r-0">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[15px] font-semibold text-slate-600">Weather-Based Risk</span>
                <DataStatusBadge
                  label={
                    loadingRisk && !weatherRisk
                      ? 'Estimated (NWP)'
                      : riskError || !weatherRisk || weatherRisk.risk_level === 'INSUFFICIENT_DATA'
                      ? 'Unavailable'
                      : 'Estimated (NWP)'
                  }
                />
              </div>
              <p
                data-testid="kpi-weather-risk-value"
                className={`mt-4 font-mono font-bold leading-none tracking-tight ${
                  weatherRisk?.risk_level === 'INSUFFICIENT_DATA'
                    ? 'text-[22px] text-slate-700 xl:text-[24px]'
                    : riskError || !weatherRisk
                    ? 'text-[30px] text-[#0B1E3B] xl:text-[34px]'
                    : weatherRisk.risk_level === 'CRITICAL'
                    ? 'text-[30px] text-rose-700 xl:text-[34px]'
                    : weatherRisk.risk_level === 'HIGH'
                    ? 'text-[30px] text-orange-700 xl:text-[34px]'
                    : weatherRisk.risk_level === 'MODERATE'
                    ? 'text-[30px] text-amber-700 xl:text-[34px]'
                    : 'text-[30px] text-[#0F766E] xl:text-[34px]'
                }`}
              >
                {loadingRisk && !weatherRisk
                  ? 'Assessing…'
                  : riskError || !weatherRisk
                  ? 'Unavailable'
                  : weatherRisk.risk_level === 'INSUFFICIENT_DATA'
                  ? 'INSUFFICIENT DATA'
                  : weatherRisk.risk_level}
              </p>
              <p className="mt-2.5 text-[13.5px] leading-snug text-slate-500">
                {loadingRisk && !weatherRisk
                  ? 'Checking weather feed · ML Flood Classification: Unavailable'
                  : riskError
                  ? 'Weather feed unavailable · ML Flood Classification: Unavailable'
                  : weatherRisk?.risk_level === 'INSUFFICIENT_DATA'
                  ? 'Insufficient or stale data · ML Flood Classification: Unavailable'
                  : weatherRisk && weatherRisk.risk_score !== null
                  ? `Index: ${weatherRisk.risk_score}/100 · ML Flood Classification: Unavailable`
                  : 'ML Flood Classification: Unavailable'}
              </p>
            </div>

            <div className="p-6 transition-colors hover:bg-slate-50/60 sm:border-b sm:border-slate-200/80 lg:border-b-0">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[15px] font-semibold text-slate-600">Rainfall</span>
                <DataStatusBadge label="Archived observation" />
              </div>
              <p className="rn-stat-num mt-4 text-[#0F766E]">
                {latestRainfallValue !== null ? (
                  <CountUpNumber value={latestRainfallValue} decimals={1} suffix=" mm" />
                ) : (
                  <CountUpNumber value={staticData.stations.rainfall.length} suffix=" gauges" />
                )}
              </p>
              <p className="mt-2.5 truncate text-[14.5px] text-slate-600">{activeRainStationLabel}</p>
            </div>

            <div className="p-6 transition-colors hover:bg-slate-50/60 sm:border-r sm:border-slate-200/80 lg:border-r-0">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[15px] font-semibold text-slate-600">River Water Level</span>
                <DataStatusBadge label="Archived observation" />
              </div>
              <p className="rn-stat-num mt-4 text-[#0B1E3B]">
                {latestWaterValue !== null ? (
                  <CountUpNumber value={latestWaterValue} decimals={2} suffix=" m" />
                ) : (
                  'Unavailable'
                )}
              </p>
              <p className="mt-2.5 truncate text-[14.5px] text-slate-600">
                {activeWaterStationLabel} ({staticData.stations.water_level.length} gauges)
              </p>
            </div>

            <div className="p-6 transition-colors hover:bg-slate-50/60">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[15px] font-semibold text-slate-600">Past Flood Records</span>
                <DataStatusBadge label="Historical record" />
              </div>
              <p className="rn-stat-num mt-4 text-[#0B1E3B]">
                <CountUpNumber value={polygonCountValue} />
              </p>
              <p className="mt-2.5 text-[14.5px] text-slate-600">
                {analysisResult
                  ? `${analysisResult.historicalFlood.districtFootprintAreaKm2.toFixed(1)} km² in district`
                  : activeDistrictFloodSummary
                  ? `${activeDistrictFloodSummary.flood_footprint_area_km2.toFixed(1)} km² in ${activeDistrictName}`
                  : '1998–2022 archive across Telangana'}
              </p>
            </div>
          </div>
        </motion.section>

        {/* Weather-Based Flood Risk Assessment (Live Backend Endpoint) */}
        <WeatherFloodRiskPanel
          locationLabel={activeRiskTarget?.label || `${activeDistrictName} District`}
          loading={loadingRisk}
          error={riskError}
          errorKind={riskErrorKind}
          assessment={weatherRisk}
          onRetry={retryWeatherRisk}
        />

        {/* Primary Interactive Visualization Workspace */}
        <section className="saas-panel rn-lift overflow-hidden">
          <div className="flex flex-col justify-between gap-4 border-b border-slate-200/80 px-6 pt-6 pb-5 sm:flex-row sm:items-center sm:px-7">
            <div className="flex flex-wrap gap-1.5 rounded-xl bg-[#F5F8FC] p-1.5">
              {tabs.map((tab) => {
                const isActive = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveTab(tab.id)}
                    className={`relative rounded-lg px-4 py-2 text-[15px] font-semibold transition-colors ${
                      isActive ? 'text-white' : 'text-slate-600 hover:text-[#0B1E3B]'
                    }`}
                  >
                    {isActive && (
                      <motion.span
                        layoutId="dashboard-active-tab"
                        transition={{ duration: 0.26, ease: SAAS_EASE }}
                        className="absolute inset-0 rounded-lg bg-[#0B1E3B] shadow-sm"
                        aria-hidden="true"
                      />
                    )}
                    <span className="relative z-10">{tab.label}</span>
                  </button>
                );
              })}
            </div>

            {activeTab === 'water' && !selectedLocation && staticData.stations.water_level.length > 0 && (
              <select
                aria-label="Select river gauge"
                value={activeWlStationObj?.station || ''}
                onChange={(e) => setSelectedWlStation(e.target.value)}
                className="h-11 rounded-xl border border-slate-300 bg-white px-4 text-[15px] font-semibold text-[#0B1E3B] transition focus:border-[#0D9488] focus:outline-none focus:ring-2 focus:ring-teal-100"
              >
                {staticData.stations.water_level.map((w) => (
                  <option key={w.station} value={w.station}>
                    {w.station} ({w.district})
                  </option>
                ))}
              </select>
            )}

            {activeTab === 'discharge' && !selectedLocation && staticData.stations.discharge.length > 0 && (
              <select
                aria-label="Select discharge gauge"
                value={activeDischargeObj?.station || ''}
                onChange={(e) => setSelectedDischargeStation(e.target.value)}
                className="h-11 rounded-xl border border-slate-300 bg-white px-4 text-[15px] font-semibold text-[#0B1E3B] transition focus:border-[#0D9488] focus:outline-none focus:ring-2 focus:ring-teal-100"
              >
                {staticData.stations.discharge.map((s) => (
                  <option key={s.station} value={s.station}>
                    {s.station}
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="p-6 sm:p-7">
            <AnimatePresence mode="wait">
              {activeTab === 'rainfall' && (
                <motion.div
                  key={`rainfall-${activeDistrictName}`}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.25, ease: SAAS_EASE }}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <CloudRain className="mt-1 h-6 w-6 text-[#0D9488]" />
                      <div>
                        <h2 className="rn-card-title text-[#0B1E3B]">
                          Rainfall Trends ({activeDistrictName})
                        </h2>
                        <p className="mt-1 text-[15px] text-slate-600">
                          Daily district average compared against peak local rainfall (mm/day)
                        </p>
                      </div>
                    </div>
                    <DataStatusBadge label="Historical record" />
                  </div>

                  <div className="mt-6 h-80 w-full">
                    {districtDailyData.length > 0 ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={districtDailyData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E5EBF2" vertical={false} />
                          <XAxis dataKey="label" tick={{ fill: '#475569', fontSize: 12 }} axisLine={{ stroke: '#CBD5E1' }} tickLine={false} minTickGap={16} />
                          <YAxis tick={{ fill: '#475569', fontSize: 12 }} axisLine={false} tickLine={false} width={58} unit=" mm" />
                          <RechartsTooltip contentStyle={CHART_TOOLTIP_STYLE} cursor={{ fill: 'rgba(13, 148, 136, 0.08)' }} />
                          <Legend wrapperStyle={{ fontSize: '14px', paddingTop: '12px' }} />
                          <Bar dataKey="meanMm" name="District Average (mm)" fill="#0D9488" radius={[5, 5, 0, 0]} isAnimationActive animationDuration={650} animationEasing="ease-out" />
                          <Bar dataKey="maxMm" name="Local Peak (mm)" fill="#0B1E3B" radius={[5, 5, 0, 0]} isAnimationActive animationDuration={750} animationEasing="ease-out" />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <div className="flex h-full items-center justify-center rounded-xl bg-[#F5F8FC] text-[15px] text-slate-600">
                        No recent daily rainfall records are available for this district.
                      </div>
                    )}
                  </div>
                </motion.div>
              )}

              {activeTab === 'water' && (
                <motion.div
                  key={`water-${activeWaterStationLabel}`}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.25, ease: SAAS_EASE }}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <Waves className="mt-1 h-6 w-6 text-[#0D9488]" />
                      <div>
                        <h2 className="rn-card-title text-[#0B1E3B]">
                          Water-Level Trends ({activeWaterStationLabel})
                        </h2>
                        <p className="mt-1 text-[15px] text-slate-600">
                          Recent archived river stage readings in metres (m)
                        </p>
                      </div>
                    </div>
                    <DataStatusBadge label="Archived observation" />
                  </div>

                  <div className="mt-6 h-80 w-full">
                    {waterSeries.length > 0 ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart data={waterSeries}>
                          <defs>
                            <linearGradient id="saasWlFill" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="5%" stopColor="#0D9488" stopOpacity={0.28} />
                              <stop offset="95%" stopColor="#0D9488" stopOpacity={0.02} />
                            </linearGradient>
                          </defs>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E5EBF2" vertical={false} />
                          <XAxis dataKey="label" tick={{ fill: '#475569', fontSize: 12 }} axisLine={{ stroke: '#CBD5E1' }} tickLine={false} minTickGap={18} />
                          <YAxis tick={{ fill: '#475569', fontSize: 12 }} axisLine={false} tickLine={false} width={58} domain={['auto', 'auto']} unit=" m" />
                          <RechartsTooltip contentStyle={CHART_TOOLTIP_STYLE} />
                          <Legend wrapperStyle={{ fontSize: '14px', paddingTop: '12px' }} />
                          <Area type="monotone" dataKey="levelM" name="Water Level (m)" stroke="#0D9488" strokeWidth={2.5} fill="url(#saasWlFill)" isAnimationActive animationDuration={700} animationEasing="ease-out" />
                        </AreaChart>
                      </ResponsiveContainer>
                    ) : (
                      <div className="flex h-full items-center justify-center rounded-xl bg-[#F5F8FC] text-[15px] text-slate-600">
                        Water-level trend data is unavailable for this station.
                      </div>
                    )}
                  </div>
                </motion.div>
              )}

              {activeTab === 'discharge' && (
                <motion.div
                  key={`discharge-${activeDischargeObj?.station ?? 'default'}`}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.25, ease: SAAS_EASE }}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <Activity className="mt-1 h-6 w-6 text-[#0B1E3B]" />
                      <div>
                        <h2 className="rn-card-title text-[#0B1E3B]">
                          Historical River Discharge (2003–2008)
                        </h2>
                        <p className="mt-1 text-[15px] text-slate-600">
                          {analysisResult
                            ? `${analysisResult.historicalDischargeNote.stationName} · Recorded ${analysisResult.historicalDischargeNote.dateRange}`
                            : `${activeDischargeObj?.station ?? 'BAYYARAM'} · Historical manual river flow readings (m³/s)`}
                        </p>
                      </div>
                    </div>
                    <DataStatusBadge label="Historical record" />
                  </div>

                  <div className="mt-6 h-80 w-full">
                    {dischargeSeries.length > 0 ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={dischargeSeries}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E5EBF2" vertical={false} />
                          <XAxis dataKey="label" tick={{ fill: '#475569', fontSize: 12 }} axisLine={{ stroke: '#CBD5E1' }} tickLine={false} minTickGap={18} />
                          <YAxis tick={{ fill: '#475569', fontSize: 12 }} axisLine={false} tickLine={false} width={66} unit=" m³/s" />
                          <RechartsTooltip contentStyle={CHART_TOOLTIP_STYLE} />
                          <Legend wrapperStyle={{ fontSize: '14px', paddingTop: '12px' }} />
                          <Bar dataKey="dischargeM3s" name="Discharge (m³/s)" fill="#0B1E3B" radius={[5, 5, 0, 0]} isAnimationActive animationDuration={680} animationEasing="ease-out" />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <div className="flex h-full items-center justify-center rounded-xl bg-[#F5F8FC] text-[15px] text-slate-600">
                        Historical discharge data is unavailable for this station.
                      </div>
                    )}
                  </div>

                  <p className="mt-4 flex items-center gap-2.5 rounded-xl bg-[#F5F8FC] px-4 py-3 text-[15px] text-slate-600">
                    <Info className="h-5 w-5 shrink-0 text-[#0D9488]" />
                    This river discharge archive ends in March 2008 and does not represent current live river flow.
                  </p>
                </motion.div>
              )}

              {activeTab === 'historical' && (
                <motion.div
                  key="historical-monthly"
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.25, ease: SAAS_EASE }}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <Droplets className="mt-1 h-6 w-6 text-[#0D9488]" />
                      <div>
                        <h2 className="rn-card-title text-[#0B1E3B]">
                          Seasonal Rainfall Pattern Across Telangana
                        </h2>
                        <p className="mt-1 text-[15px] text-slate-600">
                          Average daily rainfall by month ({staticData.imdSummary.archive_range?.join(' to ') || '2005–2025'})
                        </p>
                      </div>
                    </div>
                    <DataStatusBadge label="Historical record" />
                  </div>

                  <div className="mt-6 h-80 w-full">
                    {monthlyRainfallData.length > 0 ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart data={monthlyRainfallData}>
                          <defs>
                            <linearGradient id="saasHistFill" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="5%" stopColor="#0B1E3B" stopOpacity={0.22} />
                              <stop offset="95%" stopColor="#0B1E3B" stopOpacity={0.01} />
                            </linearGradient>
                          </defs>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E5EBF2" vertical={false} />
                          <XAxis dataKey="month" tick={{ fill: '#475569', fontSize: 12 }} axisLine={{ stroke: '#CBD5E1' }} tickLine={false} />
                          <YAxis tick={{ fill: '#475569', fontSize: 12 }} axisLine={false} tickLine={false} width={58} unit=" mm" />
                          <RechartsTooltip contentStyle={CHART_TOOLTIP_STYLE} />
                          <Legend wrapperStyle={{ fontSize: '14px', paddingTop: '12px' }} />
                          <Area type="monotone" dataKey="meanMm" name="Mean Daily Rainfall (mm)" stroke="#0B1E3B" strokeWidth={2.5} fill="url(#saasHistFill)" isAnimationActive animationDuration={720} animationEasing="ease-out" />
                        </AreaChart>
                      </ResponsiveContainer>
                    ) : (
                      <div className="flex h-full items-center justify-center rounded-xl bg-[#F5F8FC] text-[15px] text-slate-600">
                        Monthly seasonal summary is unavailable.
                      </div>
                    )}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </section>

        {/* Secondary 2-Column Analytical Layout */}
        <ScrollReveal className="grid grid-cols-1 gap-7 lg:grid-cols-12">
          <section className="saas-panel rn-lift p-6 sm:p-7 lg:col-span-7">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="rn-card-title text-[#0B1E3B]">
                  {topDistrictsData.length > 0 ? 'Highest Average Rainfall Districts' : 'Monthly Rainfall Overview'}
                </h2>
                <p className="mt-1 text-[15px] text-slate-600">
                  Long-term daily mean rainfall from archived weather records (mm/day)
                </p>
              </div>
              <DataStatusBadge label="Historical record" />
            </div>

            <div className="mt-6 h-72 w-full">
              {topDistrictsData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={topDistrictsData} layout="vertical" margin={{ left: 16, right: 18 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5EBF2" horizontal={false} />
                    <XAxis type="number" tick={{ fill: '#475569', fontSize: 12 }} axisLine={{ stroke: '#CBD5E1' }} tickLine={false} unit=" mm" />
                    <YAxis type="category" dataKey="name" tick={{ fill: '#1E293B', fontSize: 12.5, fontWeight: 500 }} axisLine={false} tickLine={false} width={118} />
                    <RechartsTooltip contentStyle={CHART_TOOLTIP_STYLE} cursor={{ fill: 'rgba(13, 148, 136, 0.08)' }} />
                    <Bar dataKey="meanMm" name="Daily Mean (mm)" fill="#0F766E" radius={[0, 5, 5, 0]} isAnimationActive animationDuration={700} animationEasing="ease-out" />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex h-full items-center justify-center rounded-xl bg-[#F5F8FC] text-[15px] text-slate-600">
                  District comparison data is currently unavailable.
                </div>
              )}
            </div>
          </section>

          <section className="saas-panel rn-lift flex flex-col justify-between p-6 sm:p-7 lg:col-span-5">
            <div>
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h2 className="rn-card-title text-[#0B1E3B]">Environmental Insights</h2>
                  <p className="mt-1 text-[15px] text-slate-600">
                    Summary for {activeDistrictName} District
                  </p>
                </div>
                <span className="rounded-lg bg-teal-50 px-3 py-1 font-mono text-[12px] font-semibold text-[#0F766E]">
                  {activeDistrictName}
                </span>
              </div>

              <AnimatePresence mode="wait">
                <motion.dl
                  key={activeDistrictName}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.22, ease: SAAS_EASE }}
                  className="mt-6 divide-y divide-slate-100"
                >
                  <div className="flex items-center justify-between gap-4 py-3.5">
                    <dt className="text-[15.5px] text-slate-600">Average daily rainfall</dt>
                    <dd className="font-mono text-[16px] font-bold tabular-nums text-[#0B1E3B]">
                      {activeDistrictStats ? `${activeDistrictStats.mean_daily_mm.toFixed(2)} mm` : 'Unavailable'}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-4 py-3.5">
                    <dt className="text-[15.5px] text-slate-600">Highest recorded daily mean</dt>
                    <dd className="font-mono text-[16px] font-bold tabular-nums text-[#0B1E3B]">
                      {activeDistrictStats ? `${activeDistrictStats.max_daily_mean_mm.toFixed(1)} mm` : 'Unavailable'}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-4 py-3.5">
                    <dt className="text-[15.5px] text-slate-600">Heavy rainfall days logged</dt>
                    <dd className="font-mono text-[16px] font-bold tabular-nums text-[#0F766E]">
                      {activeDistrictStats ? `${activeDistrictStats.heavy_days} days` : 'Unavailable'}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-4 py-3.5">
                    <dt className="text-[15.5px] text-slate-600">Very heavy rain days</dt>
                    <dd className="font-mono text-[16px] font-bold tabular-nums text-[#0B1E3B]">
                      {activeDistrictStats ? `${activeDistrictStats.very_heavy_days} days` : 'Unavailable'}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-4 py-3.5">
                    <dt className="text-[15.5px] text-slate-600">Historically flood-affected area</dt>
                    <dd className="font-mono text-[16px] font-bold tabular-nums text-[#0B1E3B]">
                      {activeDistrictFloodSummary
                        ? `${activeDistrictFloodSummary.flood_footprint_area_km2.toFixed(1)} km²`
                        : 'None recorded'}
                    </dd>
                  </div>
                </motion.dl>
              </AnimatePresence>
            </div>

            <div className="mt-6 flex items-start gap-3 rounded-xl border border-amber-200/80 bg-amber-50/75 p-4 text-[14.5px] text-amber-900">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
              <p className="leading-relaxed">
                Live rainfall forecasts and real-time flood warnings are currently unavailable. Use the Assessment tool for station-level context and safety contacts.
              </p>
            </div>
          </section>
        </ScrollReveal>

        {/* Historical Snapshot Strip */}
        <ScrollReveal>
          <section className="saas-panel p-6 sm:p-7">
            <div className="grid grid-cols-1 gap-7 divide-y divide-slate-100 md:grid-cols-2 md:divide-x md:divide-y-0">
              <div className="md:pr-7">
                <h2 className="rn-card-title !text-[20px] text-[#0B1E3B]">
                  Water-Level Monitoring ({activeWaterStationLabel})
                </h2>
                <p className="mt-2 text-[15.5px] leading-relaxed text-slate-600">
                  {activeWlStationObj
                    ? `Latest archived water level at ${activeWlStationObj.station} (${activeWlStationObj.district}) is ${activeWlStationObj.latest_value.toFixed(2)} m. ${staticData.stations.water_level.length} river stations are included in the archive.`
                    : 'No river water-level stations are currently loaded.'}
                </p>
              </div>
              <div className="pt-6 md:pl-7 md:pt-0">
                <h2 className="rn-card-title !text-[20px] text-[#0B1E3B]">
                  River Discharge Archive (2003–2008)
                </h2>
                <p className="mt-2 text-[15.5px] leading-relaxed text-slate-600">
                  {activeDischargeObj
                    ? `Historical daily flow records from ${activeDischargeObj.station} cover 2003–2008 (${activeDischargeObj.obs_count} readings) and are provided strictly as historical reference.`
                    : 'Historical river discharge archive is currently unavailable.'}
                </p>
              </div>
            </div>
          </section>
        </ScrollReveal>
      </div>
    </div>
  );
};
