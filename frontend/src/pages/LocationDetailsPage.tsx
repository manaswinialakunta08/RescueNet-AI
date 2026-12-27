import React, { Suspense, lazy, useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Bot,
  CloudRain,
  History,
  Info,
  Layers,
  MapPin,
  ShieldCheck,
  Waves,
} from 'lucide-react';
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
  resolveSelectedLocation,
  type CachedStaticData,
} from '../services/locationService';
import type { TelanganaAdminHierarchy } from '../types/api';

const RainfallSparkline = lazy(() =>
  import('../components/charts/ObservationSparklines').then((m) => ({
    default: m.RainfallSparkline,
  }))
);
const WaterLevelSparkline = lazy(() =>
  import('../components/charts/ObservationSparklines').then((m) => ({
    default: m.WaterLevelSparkline,
  }))
);

export const LocationDetailsPage: React.FC = () => {
  const { selectedLocation, setSelectedLocation, analysisResult, setAnalysisResult } =
    useRescueNet();

  const [hierarchy, setHierarchy] = useState<TelanganaAdminHierarchy | null>(null);
  const [staticData, setStaticData] = useState<CachedStaticData | null>(null);
  const [loadingHierarchy, setLoadingHierarchy] = useState(true);
  const [hierarchyError, setHierarchyError] = useState<string | null>(null);

  const [districtName, setDistrictName] = useState<string>('');
  const [mandalName, setMandalName] = useState<string>('');
  const [villageKey, setVillageKey] = useState<string>('');

  const [loadingAnalysis, setLoadingAnalysis] = useState(false);
  const [analysisError, setAnalysisError] = useState<string | null>(null);

  const weatherRiskTarget = useMemo(
    () =>
      selectedLocation
        ? {
            latitude: selectedLocation.latitude,
            longitude: selectedLocation.longitude,
            district: selectedLocation.district,
            mandal: selectedLocation.nearest_tehsil_context,
            place_name: selectedLocation.place_name ?? null,
          }
        : null,
    [selectedLocation]
  );

  const {
    assessment: weatherRisk,
    loading: loadingRisk,
    error: riskError,
    errorKind: riskErrorKind,
    retry: retryWeatherRisk,
  } = useWeatherFloodRisk(weatherRiskTarget);

  const loadDirectory = useCallback(async () => {
    setLoadingHierarchy(true);
    setHierarchyError(null);
    try {
      const [h, s] = await Promise.all([
        loadVerifiedAdminHierarchy(),
        loadVerifiedStaticData(),
      ]);
      setHierarchy(h);
      setStaticData(s);
    } catch (err) {
      setHierarchyError(
        err instanceof Error
          ? err.message
          : 'Unable to load Telangana district and mandal directory.'
      );
    } finally {
      setLoadingHierarchy(false);
    }
  }, []);

  useEffect(() => {
    void loadDirectory();
  }, [loadDirectory]);

  useEffect(() => {
    if (selectedLocation?.district) {
      setDistrictName(selectedLocation.district);
    }
  }, [selectedLocation?.district]);

  useEffect(() => {
    if (!selectedLocation) return;
    if (
      analysisResult &&
      analysisResult.location.latitude === selectedLocation.latitude &&
      analysisResult.location.longitude === selectedLocation.longitude &&
      analysisResult.location.place_name === selectedLocation.place_name &&
      analysisResult.location.district === selectedLocation.district
    ) {
      return;
    }
    setLoadingAnalysis(true);
    setAnalysisError(null);
    void analyzeLocation(selectedLocation)
      .then((res) => {
        setAnalysisResult(res);
        setLoadingAnalysis(false);
      })
      .catch((err: unknown) => {
        setAnalysisError(
          err instanceof Error ? err.message : 'Unable to complete assessment.'
        );
        setLoadingAnalysis(false);
      });
  }, [selectedLocation, analysisResult, setAnalysisResult]);

  const districtOptions = useMemo(() => {
    if (!hierarchy) return [];
    return [...hierarchy.districts].sort((a, b) => a.name.localeCompare(b.name));
  }, [hierarchy]);

  const selectedDistrictObj = useMemo(
    () => districtOptions.find((d) => d.name === districtName) ?? null,
    [districtOptions, districtName]
  );

  const mandalOptions = useMemo(() => {
    if (!selectedDistrictObj) return [];
    return [...selectedDistrictObj.mandals].sort((a, b) => a.name.localeCompare(b.name));
  }, [selectedDistrictObj]);

  const selectedMandalObj = useMemo(
    () => mandalOptions.find((m) => m.name === mandalName) ?? null,
    [mandalOptions, mandalName]
  );

  const villageOptions = useMemo(() => {
    if (!selectedMandalObj) return [];
    return selectedMandalObj.villages.map((tup, idx) => {
      const hasExact =
        tup.length >= 5 && typeof tup[3] === 'number' && typeof tup[4] === 'number';
      return {
        key: `${tup[0]}-${idx}`,
        name: tup[1],
        pin: tup[2],
        hasExact,
        lat: hasExact ? (tup[3] as number) : selectedMandalObj.lat,
        lon: hasExact ? (tup[4] as number) : selectedMandalObj.lon,
      };
    });
  }, [selectedMandalObj]);

  const handleAssessSelection = () => {
    if (!selectedDistrictObj || !staticData) return;

    const chosenVillage = villageOptions.find((v) => v.key === villageKey) ?? null;
    const lat =
      chosenVillage?.lat ?? selectedMandalObj?.lat ?? selectedDistrictObj.lat;
    const lon =
      chosenVillage?.lon ?? selectedMandalObj?.lon ?? selectedDistrictObj.lon;
    const placeLabel =
      chosenVillage?.name ?? selectedMandalObj?.name ?? selectedDistrictObj.name;
    const addressDetail = selectedMandalObj
      ? `${selectedMandalObj.name} Mandal, ${selectedDistrictObj.name} District`
      : `${selectedDistrictObj.name} District`;

    const loc = resolveSelectedLocation(
      lat,
      lon,
      'search',
      staticData,
      placeLabel,
      addressDetail
    );
    if (!loc.district) {
      loc.district = selectedDistrictObj.name;
      loc.d_code_lgd = selectedDistrictObj.lgd;
      loc.inside_telangana_boundary = true;
    }
    if (selectedMandalObj) {
      loc.nearest_tehsil_context = selectedMandalObj.name;
    }
    loc.precision_note =
      chosenVillage && !chosenVillage.hasExact && selectedMandalObj
        ? `Estimated coordinates based on ${selectedMandalObj.name} mandal center.`
        : 'Resolved from Telangana administrative directory.';

    setSelectedLocation(loc);
    setAnalysisResult(null);
  };

  const rainfallSparkline = useMemo(
    () =>
      (analysisResult?.rainfall.recentDailySeries ?? []).slice(-18).map((pt) => ({
        date: pt.date.slice(5),
        val: Number(pt.rainfall_mean_mm.toFixed(2)),
      })),
    [analysisResult]
  );

  const waterSparkline = useMemo(
    () =>
      (analysisResult?.waterLevel.recentHourlySeries ?? []).slice(-24).map((pt) => ({
        t: pt.timestamp.slice(11, 16),
        val: pt.value,
      })),
    [analysisResult]
  );

  return (
    <div className="bg-[#F5F8FC] text-[#0F172A]">
      {/* Page Header */}
      <section className="relative overflow-hidden border-b border-slate-200/80 bg-white">
        <AmbientOrbs variant="light" />
        <div className="relative mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 lg:py-12">
          <p className="rn-eyebrow">Location-Based Check</p>
          <h1 className="rn-page-title mt-3 text-[#0B1E3B]">Flood Assessment</h1>
          <p className="rn-body mt-2.5 max-w-2xl text-slate-600">
            Select your district, mandal, and village to view available rainfall readings, river levels, historical flood records, and safety guidance.
          </p>
        </div>
      </section>

      <div className="mx-auto max-w-7xl space-y-8 px-4 py-10 sm:px-6 lg:px-8 lg:py-12">
        {/* Guided 3-Step Selector */}
        {loadingHierarchy ? (
          <LoadingPanel message="Loading Telangana districts, mandals, and village records..." />
        ) : hierarchyError ? (
          <ErrorPanel
            title="Unable to Load Administrative Directory"
            message={hierarchyError}
            onRetry={loadDirectory}
          />
        ) : (
          <ScrollReveal>
            <section className="saas-panel p-6 sm:p-8">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-[16px] font-bold text-[#0B1E3B]">
                  <MapPin className="h-5 w-5 text-[#0D9488]" />
                  <span>Select Location</span>
                </div>
                <span className="font-mono text-[13px] font-semibold text-slate-500">
                  {hierarchy?.counts.districts ?? 33} districts · {hierarchy?.counts.mandals ?? 617} mandals
                </span>
              </div>

              <div className="grid grid-cols-1 gap-5 md:grid-cols-12 md:items-end">
                <div className="md:col-span-3">
                  <label
                    htmlFor="assess-district"
                    className="mb-2 block text-[15.5px] font-semibold text-slate-700"
                  >
                    1. District
                  </label>
                  <select
                    id="assess-district"
                    value={districtName}
                    onChange={(e) => {
                      setDistrictName(e.target.value);
                      setMandalName('');
                      setVillageKey('');
                    }}
                    className="h-12 w-full rounded-xl border border-slate-300 bg-white px-3.5 text-[15.5px] font-medium text-[#0F172A] transition focus:border-[#0D9488] focus:outline-none focus:ring-2 focus:ring-teal-100"
                  >
                    <option value="">Choose district...</option>
                    {districtOptions.map((d) => (
                      <option key={d.lgd} value={d.name}>
                        {d.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="md:col-span-3">
                  <label
                    htmlFor="assess-mandal"
                    className="mb-2 block text-[15.5px] font-semibold text-slate-700"
                  >
                    2. Mandal {selectedDistrictObj ? `(${mandalOptions.length})` : ''}
                  </label>
                  <select
                    id="assess-mandal"
                    disabled={!selectedDistrictObj}
                    value={mandalName}
                    onChange={(e) => {
                      setMandalName(e.target.value);
                      setVillageKey('');
                    }}
                    className="h-12 w-full rounded-xl border border-slate-300 bg-white px-3.5 text-[15.5px] font-medium text-[#0F172A] transition disabled:bg-slate-100 disabled:text-slate-400 focus:border-[#0D9488] focus:outline-none focus:ring-2 focus:ring-teal-100"
                  >
                    <option value="">
                      {selectedDistrictObj ? 'Choose mandal...' : 'Select district first'}
                    </option>
                    {mandalOptions.map((m) => (
                      <option key={m.code} value={m.name}>
                        {m.name} ({m.villages.length})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="md:col-span-3">
                  <label
                    htmlFor="assess-village"
                    className="mb-2 block text-[15.5px] font-semibold text-slate-700"
                  >
                    3. Village / Place {selectedMandalObj ? `(${villageOptions.length})` : ''}
                  </label>
                  <select
                    id="assess-village"
                    disabled={!selectedMandalObj}
                    value={villageKey}
                    onChange={(e) => setVillageKey(e.target.value)}
                    className="h-12 w-full rounded-xl border border-slate-300 bg-white px-3.5 text-[15.5px] font-medium text-[#0F172A] transition disabled:bg-slate-100 disabled:text-slate-400 focus:border-[#0D9488] focus:outline-none focus:ring-2 focus:ring-teal-100"
                  >
                    <option value="">
                      {selectedMandalObj
                        ? 'All mandal places (or pick one)...'
                        : 'Select mandal first'}
                    </option>
                    {villageOptions.map((v) => (
                      <option key={v.key} value={v.key}>
                        {v.name} {v.hasExact ? '' : '(Approx.)'}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="md:col-span-3">
                  <button
                    type="button"
                    disabled={!selectedDistrictObj}
                    onClick={handleAssessSelection}
                    className="rn-btn inline-flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-[#0B1E3B] px-5 text-[16px] font-semibold text-white shadow-sm hover:bg-[#0F766E] disabled:cursor-not-allowed disabled:bg-slate-300"
                  >
                    View Assessment
                  </button>
                </div>
              </div>
            </section>
          </ScrollReveal>
        )}

        <AnimatePresence mode="wait">
          {!selectedLocation && !loadingAnalysis && (
            <motion.div
              key="empty-assessment"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.3, ease: SAAS_EASE }}
              className="saas-panel px-6 py-16 text-center"
            >
              <div className="rn-float-soft mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-teal-50 text-[#0F766E]">
                <ShieldCheck className="h-7 w-7" />
              </div>
              <h2 className="rn-card-title mt-5 text-[#0B1E3B]">
                Choose a location to generate your assessment
              </h2>
              <p className="rn-body mx-auto mt-2.5 max-w-xl text-slate-600">
                Select a district above (and optionally narrow down to a mandal and village), then click{' '}
                <strong className="font-semibold text-[#0B1E3B]">View Assessment</strong> to review nearby environmental observations and limitations.
              </p>
            </motion.div>
          )}

          {loadingAnalysis && (
            <motion.div
              key="loading-assessment"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
            >
              <LoadingPanel message="Checking nearest station readings, rainfall history, and flood records..." />
            </motion.div>
          )}

          {analysisError && !loadingAnalysis && (
            <motion.div
              key="error-assessment"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.25 }}
            >
              <ErrorPanel title="Unable to Complete Assessment" message={analysisError} />
            </motion.div>
          )}

          {analysisResult && !loadingAnalysis && (
            <motion.div
              key={`result-${analysisResult.location.place_name}-${analysisResult.location.latitude}-${analysisResult.location.longitude}`}
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.36, ease: SAAS_EASE }}
              className="space-y-8"
            >
              {/* Selected Location Header */}
              <div className="hero-navy-surface relative flex flex-col justify-between gap-6 overflow-hidden rounded-2xl p-7 text-white sm:flex-row sm:items-center sm:p-9">
                <AmbientOrbs variant="dark" />
                <div className="relative z-10">
                  <p className="inline-flex items-center gap-2 font-mono text-[13px] font-semibold uppercase tracking-[0.08em] text-teal-300">
                    <MapPin className="h-4 w-4" />
                    Selected Location Assessment
                  </p>
                  <h2 className="rn-section-title mt-2 text-white">
                    {analysisResult.location.place_name || analysisResult.location.district}
                  </h2>
                  <p className="mt-2 text-[15.5px] text-slate-200">
                    {analysisResult.location.district} District ·{' '}
                    <span className="font-mono font-semibold text-teal-200">
                      {analysisResult.location.latitude.toFixed(4)}°N,{' '}
                      {analysisResult.location.longitude.toFixed(4)}°E
                    </span>
                  </p>
                  <p className="mt-1.5 text-[14px] text-slate-300">
                    {analysisResult.location.precision_note}
                  </p>
                </div>

                <div className="relative z-10 flex flex-wrap gap-3">
                  <Link
                    to="/dashboard"
                    className="rn-btn inline-flex items-center gap-2 rounded-xl border border-white/25 bg-white/10 px-5 py-3 text-[16px] font-semibold text-white backdrop-blur-sm hover:bg-white/20"
                  >
                    <BarChart3 className="h-4 w-4 text-teal-300" />
                    View Charts
                  </Link>
                  <Link
                    to="/assistant"
                    className="rn-btn group inline-flex items-center gap-2 rounded-xl bg-white px-5 py-3 text-[16px] font-semibold text-[#0B1E3B] hover:bg-teal-50"
                  >
                    <Bot className="h-4 w-4 text-[#0F766E]" />
                    Ask AI
                    <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" />
                  </Link>
                </div>
              </div>

              {/* Live Weather-Based Flood Risk Assessment (shared with Dashboard) */}
              <WeatherFloodRiskPanel
                locationLabel={
                  analysisResult.location.place_name ||
                  analysisResult.location.district ||
                  'Selected Location'
                }
                loading={loadingRisk}
                error={riskError}
                errorKind={riskErrorKind}
                assessment={weatherRisk}
                onRetry={retryWeatherRisk}
              />

              {/* Honest ML Classifier Status Banner */}
              <div className="rounded-2xl border border-amber-200 bg-amber-50/85 p-6 transition-shadow hover:shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="flex items-start gap-3.5">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-amber-100 text-amber-700">
                      <AlertTriangle className="h-6 w-6" />
                    </div>
                    <div>
                      <h3 className="rn-card-title !text-[20px] text-amber-950">
                        ML Flood Classification: Unavailable
                      </h3>
                      <p className="mt-1.5 text-[15.5px] leading-relaxed text-amber-900">
                        {analysisResult.floodRiskStatus.message}{' '}
                        {analysisResult.floodRiskStatus.reason}
                      </p>
                    </div>
                  </div>
                  <DataStatusBadge label="Unavailable" />
                </div>
              </div>

              {/* Unified 2x2 Environmental Observations Panel */}
              <div className="saas-panel overflow-hidden">
                <div className="grid grid-cols-1 divide-y divide-slate-200/80 md:grid-cols-2 md:divide-x">
                  {/* Rainfall */}
                  <div className="p-7 transition-colors hover:bg-slate-50/50">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <CloudRain className="h-5 w-5 text-[#0D9488]" />
                        <h3 className="rn-card-title !text-[20px] text-[#0B1E3B]">
                          Rainfall Observations
                        </h3>
                      </div>
                      <DataStatusBadge label="Archived observation" />
                    </div>
                    <p className="rn-stat-num mt-5 text-[#0F766E]">
                      {analysisResult.rainfall.latestValueMm !== null ? (
                        <CountUpNumber
                          value={analysisResult.rainfall.latestValueMm}
                          decimals={1}
                          suffix=" mm"
                        />
                      ) : (
                        'Unavailable'
                      )}
                    </p>
                    <p className="mt-2 text-[15px] font-semibold text-slate-700">
                      Nearest station: {analysisResult.rainfall.stationName}
                      {analysisResult.rainfall.distanceKm !== null
                        ? ` (${analysisResult.rainfall.distanceKm.toFixed(1)} km away)`
                        : ''}
                    </p>
                    {rainfallSparkline.length > 0 && (
                      <div className="mt-4 h-20 w-full">
                        <Suspense fallback={<div className="h-full w-full rounded bg-[#F5F8FC]" />}>
                          <RainfallSparkline data={rainfallSparkline} />
                        </Suspense>
                      </div>
                    )}
                    <p className="mt-4 text-[15.5px] leading-relaxed text-slate-600">
                      {analysisResult.rainfall.plainSummary}
                    </p>
                    <p className="mt-2.5 text-[14px] text-slate-500">
                      District daily average:{' '}
                      <span className="font-mono font-semibold text-slate-700">
                        {analysisResult.rainfall.districtDailyAverageMm !== null
                          ? `${analysisResult.rainfall.districtDailyAverageMm.toFixed(2)} mm/day`
                          : 'Unavailable'}
                      </span>
                    </p>
                  </div>

                  {/* River Water Level */}
                  <div className="p-7 transition-colors hover:bg-slate-50/50">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <Waves className="h-5 w-5 text-[#0D9488]" />
                        <h3 className="rn-card-title !text-[20px] text-[#0B1E3B]">
                          River Water Level
                        </h3>
                      </div>
                      <DataStatusBadge label="Archived observation" />
                    </div>
                    <p className="rn-stat-num mt-5 text-[#0B1E3B]">
                      {analysisResult.waterLevel.latestLevelM !== null ? (
                        <CountUpNumber
                          value={analysisResult.waterLevel.latestLevelM}
                          decimals={2}
                          suffix=" m"
                        />
                      ) : (
                        'Unavailable'
                      )}
                    </p>
                    <p className="mt-2 text-[15px] font-semibold text-slate-700">
                      Nearest gauge: {analysisResult.waterLevel.stationName}
                      {analysisResult.waterLevel.distanceKm !== null
                        ? ` (${analysisResult.waterLevel.distanceKm.toFixed(1)} km away)`
                        : ''}
                    </p>
                    {waterSparkline.length > 0 && (
                      <div className="mt-4 h-20 w-full">
                        <Suspense fallback={<div className="h-full w-full rounded bg-[#F5F8FC]" />}>
                          <WaterLevelSparkline data={waterSparkline} />
                        </Suspense>
                      </div>
                    )}
                    <p className="mt-4 text-[15.5px] leading-relaxed text-slate-600">
                      {analysisResult.waterLevel.plainSummary}
                    </p>
                    <p className="mt-2.5 text-[14px] text-slate-500">
                      {analysisResult.waterLevel.forecastSummary}
                    </p>
                  </div>

                  {/* Historical River Discharge */}
                  <div className="p-7 transition-colors hover:bg-slate-50/50 md:border-t md:border-slate-200/80">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <History className="h-5 w-5 text-[#0B1E3B]" />
                        <h3 className="rn-card-title !text-[20px] text-[#0B1E3B]">
                          Historical River Discharge
                        </h3>
                      </div>
                      <DataStatusBadge label="Historical record" />
                    </div>
                    <p className="rn-stat-num mt-5 text-[#0B1E3B]">
                      {analysisResult.historicalDischargeNote.latestValueM3s !== null ? (
                        <CountUpNumber
                          value={analysisResult.historicalDischargeNote.latestValueM3s}
                          decimals={2}
                          suffix={` ${analysisResult.historicalDischargeNote.unit}`}
                        />
                      ) : (
                        'Unavailable'
                      )}
                    </p>
                    <p className="mt-2 text-[15px] font-semibold text-slate-700">
                      {analysisResult.historicalDischargeNote.stationName} ·{' '}
                      <span className="font-mono text-[14px] text-slate-600">
                        {analysisResult.historicalDischargeNote.dateRange}
                      </span>
                    </p>
                    <p className="mt-4 text-[15.5px] leading-relaxed text-slate-600">
                      {analysisResult.historicalDischargeNote.plainSummary}
                    </p>
                  </div>

                  {/* Past Flood Records */}
                  <div className="p-7 transition-colors hover:bg-slate-50/50 md:border-t md:border-slate-200/80">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <Layers className="h-5 w-5 text-[#0D9488]" />
                        <h3 className="rn-card-title !text-[20px] text-[#0B1E3B]">
                          Historical Flood Context
                        </h3>
                      </div>
                      <DataStatusBadge label="Historical record" />
                    </div>
                    <p className="rn-stat-num mt-5 text-[#0B1E3B]">
                      <CountUpNumber
                        value={analysisResult.historicalFlood.districtFootprintAreaKm2}
                        decimals={1}
                      />{' '}
                      <span className="text-[20px] font-semibold text-slate-500">km²</span>
                    </p>
                    <p className="mt-2 text-[15px] font-semibold text-slate-700">
                      {analysisResult.historicalFlood.pointInsidePolygon
                        ? 'Point falls within a past flood-affected zone (1998–2022)'
                        : `${analysisResult.historicalFlood.nearbyCount} nearby affected zones within 5 km`}
                    </p>
                    <p className="mt-4 text-[15.5px] leading-relaxed text-slate-600">
                      {analysisResult.historicalFlood.plainSummary}
                    </p>
                  </div>
                </div>
              </div>

              {/* Limitations & Safety Guidance */}
              <ScrollReveal className="grid grid-cols-1 gap-7 lg:grid-cols-2">
                <div className="saas-panel rn-lift p-7">
                  <div className="flex items-center gap-2.5 border-b border-slate-100 pb-4">
                    <Info className="h-5 w-5 text-[#0D9488]" />
                    <h3 className="rn-card-title !text-[20px] text-[#0B1E3B]">
                      Official Reference Levels &amp; Limitations
                    </h3>
                  </div>
                  <p className="mt-4 text-[15.5px] leading-relaxed text-slate-600">
                    {analysisResult.officialWarnings.summary}
                  </p>
                  <p className="mt-3 text-[14.5px] leading-relaxed text-slate-500">
                    {analysisResult.historicalFlood.limitationNote}
                  </p>

                  {analysisResult.officialWarnings.districtCwcStations.length > 0 && (
                    <div className="mt-5 overflow-x-auto rounded-xl border border-slate-200">
                      <table className="w-full text-left text-[14.5px]">
                        <thead className="bg-[#F5F8FC] text-[13px] font-semibold uppercase tracking-wide text-slate-600">
                          <tr>
                            <th className="px-4 py-3">Station</th>
                            <th className="px-4 py-3">Warning</th>
                            <th className="px-4 py-3">Danger</th>
                            <th className="px-4 py-3">Peak (HFL)</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {analysisResult.officialWarnings.districtCwcStations.map((st) => (
                            <tr key={st.station_name} className="transition-colors hover:bg-slate-50">
                              <td className="px-4 py-3 font-semibold text-[#0B1E3B]">
                                {st.station_name}
                              </td>
                              <td className="px-4 py-3 font-mono font-medium tabular-nums text-slate-600">
                                {st.warning_level ?? '—'} {st.unit}
                              </td>
                              <td className="px-4 py-3 font-mono font-bold tabular-nums text-rose-700">
                                {st.danger_level} {st.unit}
                              </td>
                              <td className="px-4 py-3 font-mono font-medium tabular-nums text-slate-800">
                                {st.hfl} {st.unit}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <div className="saas-panel rn-lift p-7">
                  <div className="flex items-center gap-2.5 border-b border-slate-100 pb-4">
                    <ShieldCheck className="h-5 w-5 text-[#0D9488]" />
                    <h3 className="rn-card-title !text-[20px] text-[#0B1E3B]">
                      Safety &amp; Preparedness Guidance
                    </h3>
                  </div>
                  <ul className="mt-4 divide-y divide-slate-100">
                    {analysisResult.safetyGuidance.map((item) => (
                      <li key={item.title} className="py-4 first:pt-1 last:pb-0">
                        <p className="text-[16.5px] font-bold text-[#0B1E3B]">{item.title}</p>
                        <p className="mt-1 text-[15px] leading-relaxed text-slate-600">
                          {item.detail}
                        </p>
                      </li>
                    ))}
                  </ul>
                </div>
              </ScrollReveal>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
};
