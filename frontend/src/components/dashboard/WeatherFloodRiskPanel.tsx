import React from 'react';
import { motion } from 'framer-motion';
import {
  AlertTriangle,
  Clock,
  CloudRain,
  Database,
  History,
  Info,
  Loader2,
  RefreshCw,
  ShieldAlert,
  Waves,
} from 'lucide-react';
import { DataStatusBadge } from '../common/DataStatusBadge';
import { SAAS_EASE } from '../motion/SaaSMotion';
import type { WeatherFloodRiskLevel, WeatherFloodRiskResponse } from '../../types/api';

interface WeatherFloodRiskPanelProps {
  locationLabel: string;
  loading: boolean;
  error: string | null;
  errorKind?: string | null;
  assessment: WeatherFloodRiskResponse | null;
  onRetry: () => void;
}

const RISK_STYLE: Record<
  WeatherFloodRiskLevel,
  { badge: string; dot: string; label: string; border: string; bg: string }
> = {
  LOW: {
    badge: 'bg-teal-50 text-teal-900 border-teal-300',
    dot: 'bg-teal-600',
    label: 'LOW',
    border: 'border-teal-200/90',
    bg: 'bg-teal-50/35',
  },
  MODERATE: {
    badge: 'bg-amber-50 text-amber-900 border-amber-300',
    dot: 'bg-amber-500',
    label: 'MODERATE',
    border: 'border-amber-200/90',
    bg: 'bg-amber-50/35',
  },
  HIGH: {
    badge: 'bg-orange-50 text-orange-950 border-orange-300',
    dot: 'bg-orange-500',
    label: 'HIGH',
    border: 'border-orange-200/90',
    bg: 'bg-orange-50/35',
  },
  CRITICAL: {
    badge: 'bg-rose-50 text-rose-950 border-rose-300',
    dot: 'bg-rose-600',
    label: 'CRITICAL',
    border: 'border-rose-300',
    bg: 'bg-rose-50/45',
  },
  INSUFFICIENT_DATA: {
    badge: 'bg-slate-100 text-slate-800 border-slate-300',
    dot: 'bg-slate-500',
    label: 'INSUFFICIENT DATA',
    border: 'border-slate-300',
    bg: 'bg-slate-50/80',
  },
};

function formatTimestamp(iso: string | null | undefined): string {
  if (!iso) return 'Unavailable';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatMm(val: number | null | undefined): string {
  return val !== null && val !== undefined && Number.isFinite(val) ? `${val.toFixed(1)} mm` : 'Unavailable';
}

function formatProvenanceLabel(raw: string): string {
  const map: Record<string, string> = {
    live_nwp_estimate: 'NWP reanalysis estimate',
    forecast_nwp: 'NWP forecast',
    live_gauge_observation: 'Live gauge observation',
    live_gauge_observation_stale: 'Stale gauge observation',
    live_gauge_observation_vs_official_cwc_threshold: 'Live gauge vs CWC SOP',
    official_reference: 'Official SOP reference',
    historical_archive_1998_2022: 'NDEM 1998–2022 archive',
    unavailable: 'Unavailable',
  };
  return map[raw] ?? raw;
}

export const WeatherFloodRiskPanel: React.FC<WeatherFloodRiskPanelProps> = ({
  locationLabel,
  loading,
  error,
  errorKind,
  assessment,
  onRetry,
}) => {
  return (
    <section
      aria-label="Weather-Based Flood Risk Assessment"
      className="saas-panel overflow-hidden border-t-4 border-t-[#0D9488]"
    >
      {/* Panel Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-slate-200/80 px-6 py-5 sm:flex-row sm:items-center sm:px-7">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="rn-card-title text-[#0B1E3B]">
              Weather-Based Flood Risk Assessment
            </h2>
            <span className="rounded-full border border-slate-200 bg-slate-100 px-3 py-0.5 font-mono text-[11.5px] font-semibold uppercase tracking-[0.04em] text-slate-700">
              Rule-Based Assessment
            </span>
          </div>
          <p className="mt-1 text-[14.5px] text-slate-600">
            Transparent weather &amp; threshold check for <strong className="font-semibold text-[#0B1E3B]">{locationLabel}</strong>. Not an official IMD/CWC flood alert.
          </p>
        </div>

        <button
          type="button"
          onClick={onRetry}
          disabled={loading}
          className="rn-btn inline-flex h-10 shrink-0 items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-4 text-[14.5px] font-semibold text-[#0B1E3B] hover:border-[#0D9488] hover:text-[#0F766E] disabled:cursor-not-allowed disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          <span>{loading ? 'Assessing…' : 'Refresh'}</span>
        </button>
      </div>

      {/* Body States */}
      <div className="p-6 sm:p-7">
        {loading && !assessment && (
          <div className="flex flex-col items-center justify-center py-10 text-center">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-50 text-[#0D9488]">
              <Loader2 className="h-5 w-5 animate-spin" />
            </div>
            <p className="mt-3 text-[16px] font-semibold text-[#0B1E3B]">
              Evaluating weather-based flood risk…
            </p>
            <p className="mt-1 text-[14.5px] text-slate-500">
              Checking recent precipitation estimates, forecast rainfall, and official threshold registries.
            </p>
          </div>
        )}

        {!loading && error && (
          <div
            role="alert"
            className="rounded-xl border border-rose-200 bg-rose-50/75 p-5 text-rose-950"
          >
            <div className="flex items-start gap-3.5">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
              <div className="flex-1">
                <p className="font-display text-[17px] font-bold">
                  {errorKind === 'invalid_location'
                    ? 'Invalid Location Coordinates'
                    : 'Weather Risk Assessment Unavailable'}
                </p>
                <p className="mt-1 text-[15px] text-rose-900">{error}</p>
                <p className="mt-2 text-[13.5px] text-rose-800/90">
                  No risk level is assumed or fabricated when live weather assessment fails.
                </p>
                <button
                  type="button"
                  onClick={onRetry}
                  className="rn-btn mt-4 rounded-xl bg-[#0B1E3B] px-4 py-2 text-[14.5px] font-semibold text-white hover:bg-[#0F766E]"
                >
                  Retry Assessment
                </button>
              </div>
            </div>
          </div>
        )}

        {assessment && !error && (() => {
          const style = RISK_STYLE[assessment.risk_level] ?? RISK_STYLE.INSUFFICIENT_DATA;
          const isInsufficient = assessment.risk_level === 'INSUFFICIENT_DATA';
          const isWeatherStale = assessment.data_freshness.weather_is_stale === true;

          return (
            <motion.div
              key={`${assessment.location.latitude}-${assessment.location.longitude}-${assessment.assessment_timestamp}`}
              initial={{ opacity: 0.7, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25, ease: SAAS_EASE }}
              className="space-y-6"
            >
              {/* Top Risk Banner */}
              <div className={`rounded-2xl border p-5 sm:p-6 ${style.border} ${style.bg}`}>
                <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-3">
                      <span
                        data-testid="weather-risk-badge"
                        className={`inline-flex items-center gap-2 rounded-full border px-4 py-1.5 font-mono text-[14px] font-bold tracking-[0.04em] ${style.badge}`}
                      >
                        <span className={`h-2.5 w-2.5 rounded-full ${style.dot}`} aria-hidden="true" />
                        {style.label}
                      </span>

                      {isWeatherStale && (
                        <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-100 px-3 py-1 font-mono text-[12px] font-semibold text-amber-950">
                          <Clock className="h-3.5 w-3.5" />
                          Stale Weather Data
                        </span>
                      )}
                    </div>
                    <p className="max-w-3xl text-[15.5px] leading-relaxed text-[#0F172A]">
                      {assessment.explanation}
                    </p>
                  </div>

                  {/* Heuristic Index (never shown as % probability) */}
                  <div className="shrink-0 rounded-xl border border-slate-200/90 bg-white px-5 py-3.5 text-left shadow-sm md:min-w-[210px] md:text-right">
                    <p className="font-mono text-[11.5px] font-semibold uppercase tracking-[0.06em] text-slate-500">
                      Heuristic Risk Index
                    </p>
                    <p className="mt-1 font-mono text-[28px] font-bold leading-none tabular-nums text-[#0B1E3B]">
                      {assessment.risk_score !== null ? `${assessment.risk_score} / 100` : '—'}
                    </p>
                    <p className="mt-1.5 text-[12px] text-slate-500">
                      {isInsufficient
                        ? 'Not scored (insufficient data)'
                        : 'Additive index, not a probability'}
                    </p>
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-1.5 border-t border-slate-200/70 pt-3 font-mono text-[12.5px] text-slate-600">
                  <span title={assessment.assessment_timestamp}>
                    Assessed: {formatTimestamp(assessment.assessment_timestamp)}
                  </span>
                  <span>
                    Official Warnings:{' '}
                    {assessment.official_imd_warnings.available ? 'Connected' : 'Unavailable'}
                  </span>
                  <span>
                    ML Flood Classification: Unavailable
                  </span>
                </div>
              </div>

              {/* 4-Column Provenance Breakdown */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {/* Recent Precipitation (NWP Estimate) */}
                <div className="rounded-xl border border-slate-200/80 bg-white p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-slate-700">
                      <CloudRain className="h-4 w-4 text-indigo-600" />
                      Recent Rainfall
                    </span>
                    <DataStatusBadge
                      label={assessment.rainfall_observation.available ? 'Estimated (NWP)' : 'Unavailable'}
                    />
                  </div>
                  <p className="mt-3 font-mono text-[24px] font-bold tabular-nums text-[#0B1E3B]">
                    {formatMm(assessment.rainfall_observation.observed_24h_mm)}
                  </p>
                  <p className="mt-1 text-[13px] text-slate-600">
                    Past 24h · {assessment.rainfall_observation.imd_24h_category ?? 'Unavailable'}
                  </p>
                  <p className="mt-2 font-mono text-[12px] text-slate-500">
                    3d: {formatMm(assessment.rainfall_observation.observed_3d_mm)} · 7d: {formatMm(assessment.rainfall_observation.observed_7d_mm)}
                  </p>
                  <p className="mt-1.5 text-[12px] text-slate-500">
                    Open-Meteo NWP estimate (not an IMD ground gauge).
                  </p>
                </div>

                {/* Forecast Rainfall */}
                <div className="rounded-xl border border-slate-200/80 bg-white p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-slate-700">
                      <CloudRain className="h-4 w-4 text-cyan-600" />
                      Forecast Rainfall
                    </span>
                    <DataStatusBadge
                      label={assessment.forecast_rainfall.available ? 'Forecast' : 'Unavailable'}
                    />
                  </div>
                  <p className="mt-3 font-mono text-[24px] font-bold tabular-nums text-[#0F766E]">
                    {formatMm(assessment.forecast_rainfall.forecast_24h_mm)}
                  </p>
                  <p className="mt-1 text-[13px] text-slate-600">
                    Next 24h · {assessment.forecast_rainfall.imd_next_24h_category ?? 'Unavailable'}
                  </p>
                  <p className="mt-2 font-mono text-[12px] text-slate-500">
                    72h: {formatMm(assessment.forecast_rainfall.forecast_72h_mm)} · Peak/h: {formatMm(assessment.forecast_rainfall.forecast_max_hourly_mm)}
                  </p>
                </div>

                {/* River Water Level */}
                <div className="rounded-xl border border-slate-200/80 bg-white p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-slate-700">
                      <Waves className="h-4 w-4 text-[#0D9488]" />
                      River Level
                    </span>
                    <DataStatusBadge
                      label={
                        assessment.river_water_level.available && !assessment.river_water_level.is_stale
                          ? 'Current observation'
                          : 'Unavailable'
                      }
                    />
                  </div>
                  <p className="mt-3 font-mono text-[24px] font-bold tabular-nums text-[#0B1E3B]">
                    {assessment.river_water_level.available &&
                    assessment.river_water_level.water_level_m !== undefined
                      ? `${assessment.river_water_level.water_level_m.toFixed(2)} m`
                      : 'Unavailable'}
                  </p>
                  <p className="mt-1 text-[13px] text-slate-600">
                    {assessment.river_water_level.station_name
                      ? `${assessment.river_water_level.station_name} · ${assessment.river_water_level.status.replace(/_/g, ' ')}`
                      : 'No live river gauge feed connected.'}
                  </p>
                  {assessment.river_water_level.threshold_matched && (
                    <p className="mt-2 font-mono text-[12px] text-slate-500">
                      Warn: {assessment.river_water_level.warning_level ?? '—'} m · Danger:{' '}
                      {assessment.river_water_level.danger_level ?? '—'} m
                    </p>
                  )}
                </div>

                {/* Historical Flood Context */}
                <div className="rounded-xl border border-slate-200/80 bg-white p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-slate-700">
                      <History className="h-4 w-4 text-slate-500" />
                      Past Flood Maps
                    </span>
                    <DataStatusBadge
                      label={assessment.historical_context.available ? 'Historical record' : 'Unavailable'}
                    />
                  </div>
                  <p className="mt-3 font-mono text-[22px] font-bold text-[#0B1E3B]">
                    {!assessment.historical_context.available
                      ? 'Unavailable'
                      : assessment.historical_context.point_inside_ndem_polygon
                      ? 'Inside footprint'
                      : `${assessment.historical_context.nearby_polygon_count ?? 0} within 5 km`}
                  </p>
                  <p className="mt-1 text-[13px] text-slate-600">
                    NDEM 1998–2022 archive (context only; undated).
                  </p>
                </div>
              </div>

              {/* Contributing Factors + Data Sources & Freshness */}
              <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                <div className="rounded-xl border border-slate-200/80 bg-[#F9FBFD] p-5 lg:col-span-7">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-display text-[17px] font-bold text-[#0B1E3B]">
                      Contributing Factors
                    </h3>
                    <span className="font-mono text-[12px] text-slate-500">
                      Heuristic index breakdown
                    </span>
                  </div>

                  {assessment.contributing_factors.length > 0 ? (
                    <div className="mt-3 overflow-x-auto">
                      <table className="w-full min-w-[460px] text-left text-[13.5px]">
                        <thead>
                          <tr className="border-b border-slate-200 text-slate-500">
                            <th className="pb-2 pr-3 font-semibold">Factor</th>
                            <th className="pb-2 pr-3 font-semibold">Observed / Value</th>
                            <th className="pb-2 pr-3 font-semibold">Source Type</th>
                            <th className="pb-2 text-right font-semibold">Pts</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-200/60">
                          {assessment.contributing_factors.map((f, idx) => (
                            <tr key={`${f.factor}-${idx}`}>
                              <td className="py-2.5 pr-3 font-medium text-[#0B1E3B]">
                                {f.category}
                              </td>
                              <td className="py-2.5 pr-3 text-slate-700">{f.value}</td>
                              <td className="py-2.5 pr-3 font-mono text-[12px] text-slate-500">
                                {formatProvenanceLabel(f.provenance)}
                              </td>
                              <td className="py-2.5 text-right font-mono font-semibold tabular-nums text-[#0F766E]">
                                +{f.points}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p className="mt-3 text-[14.5px] text-slate-600">
                      No active weather or river factors available to score.
                    </p>
                  )}
                </div>

                <div className="rounded-xl border border-slate-200/80 bg-[#F9FBFD] p-5 lg:col-span-5">
                  <div className="flex items-center gap-2">
                    <Database className="h-4 w-4 text-[#0D9488]" />
                    <h3 className="font-display text-[17px] font-bold text-[#0B1E3B]">
                      Data Sources &amp; Freshness
                    </h3>
                  </div>

                  <ul className="mt-3 divide-y divide-slate-200/60 text-[13.5px]">
                    {assessment.data_sources.map((src) => (
                      <li key={src.name} className="flex items-center justify-between gap-3 py-2.5">
                        <div className="min-w-0">
                          <p className="truncate font-medium text-[#0B1E3B]">{src.name}</p>
                          <p className="font-mono text-[11.5px] text-slate-500">
                            {formatProvenanceLabel(src.provenance)}
                          </p>
                        </div>
                        <span
                          className={`shrink-0 rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold ${
                            src.status === 'AVAILABLE'
                              ? 'bg-teal-50 text-teal-800'
                              : src.status === 'STALE'
                              ? 'bg-amber-100 text-amber-900'
                              : 'bg-slate-200/80 text-slate-700'
                          }`}
                        >
                          {src.status}
                        </span>
                      </li>
                    ))}
                  </ul>

                  <p className="mt-3 flex items-center gap-2 rounded-lg bg-white px-3 py-2 font-mono text-[12px] text-slate-600">
                    <Clock className="h-3.5 w-3.5 shrink-0 text-[#0D9488]" />
                    <span>
                      Weather age:{' '}
                      {assessment.data_freshness.weather_age_hours !== null
                        ? `${assessment.data_freshness.weather_age_hours}h`
                        : 'Unavailable'}{' '}
                      (stale threshold: {assessment.data_freshness.stale_threshold_hours}h)
                    </span>
                  </p>
                </div>
              </div>

              {/* Warnings & Honest Scope Notice */}
              {assessment.warnings.length > 0 && (
                <div className="rounded-xl border border-amber-200/90 bg-amber-50/75 p-4 text-[14px] text-amber-950">
                  <div className="flex items-start gap-2.5">
                    <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                    <ul className="space-y-1">
                      {assessment.warnings.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}

              <p className="flex items-start gap-2 text-[13px] text-slate-500">
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#0D9488]" />
                <span>
                  {assessment.scoring_method} Official flood-occurrence ML classification remains{' '}
                  <strong className="font-semibold text-slate-700">Unavailable</strong>.
                </span>
              </p>
            </motion.div>
          );
        })()}
      </div>
    </section>
  );
};
