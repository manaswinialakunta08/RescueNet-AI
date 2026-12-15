import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Bot,
  CloudRain,
  Globe,
  History,
  Layers,
  LayoutDashboard,
  MapPin,
  ShieldAlert,
  Waves,
} from 'lucide-react';
import { DataStatusBadge } from '../components/common/DataStatusBadge';
import { ErrorPanel, LoadingPanel } from '../components/common/LoadingErrorStates';
import { Earth3DMap, type EarthBaseMode } from '../components/maps/Earth3DMap';
import { useRescueNet } from '../context/RescueNetContext';
import { analyzeLocation } from '../services/analysisService';
import { loadVerifiedStaticData } from '../services/locationService';

export const LocationDetailsPage: React.FC = () => {
  const { selectedLocation, analysisResult, setAnalysisResult } = useRescueNet();
  const [staticData, setStaticData] = useState<Awaited<ReturnType<typeof loadVerifiedStaticData>> | null>(null);
  const [staticReady, setStaticReady] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [baseMode, setBaseMode] = useState<EarthBaseMode>('satellite');
  const [showInundation, setShowInundation] = useState(true);
  const [showStations, setShowStations] = useState(true);

  useEffect(() => {
    void loadVerifiedStaticData()
      .then((res) => {
        setStaticData(res);
        setStaticReady(true);
      })
      .catch(() => {
        setStaticReady(true);
      });
  }, []);

  useEffect(() => {
    if (!selectedLocation) return;
    if (
      analysisResult &&
      analysisResult.location.latitude === selectedLocation.latitude &&
      analysisResult.location.longitude === selectedLocation.longitude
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
        setError(err instanceof Error ? err.message : 'Unable to load details for this location.');
        setLoading(false);
      });
  }, [selectedLocation, analysisResult, setAnalysisResult]);

  if (!selectedLocation) {
    return (
      <div className="flex h-full items-center justify-center px-4">
        <div className="glass-panel max-w-md rounded-2xl p-8 text-center">
          <MapPin className="mx-auto h-9 w-9 text-cyan-400" />
          <h1 className="mt-3 text-2xl font-bold text-white">No Location Selected Yet</h1>
          <p className="mt-2 text-sm text-slate-300">
            Select your town, village, or district on the Telangana 3D map to see rainfall, river levels, flood history, and safety advice.
          </p>
          <Link
            to="/map"
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-6 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
          >
            Select Your Location
          </Link>
        </div>
      </div>
    );
  }

  if (loading || !analysisResult || !staticReady) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <LoadingPanel message="Loading location map and environmental details..." />
      </div>
    );
  }

  if (error) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <ErrorPanel message={error} />
      </div>
    );
  }

  const info = analysisResult;

  return (
    <div className="relative h-full w-full overflow-hidden bg-[#040915]">
      {/* Persistent Full-Screen 3D Earth Map Focused on Selected Location */}
      <Earth3DMap
        districts={staticData?.districts ?? { type: 'FeatureCollection', features: [] }}
        ndem={staticData?.ndem ?? null}
        stations={staticData?.stations ?? null}
        selectedDistrict={info.location.district}
        pinCoords={[info.location.latitude, info.location.longitude]}
        flyToTarget={{
          lat: info.location.latitude,
          lon: info.location.longitude,
          zoom: 11.2,
          pitch: 54,
          ts: 1,
        }}
        baseMode={baseMode}
        enable3DTerrain
        showDistrictsLayer
        showInundationLayer={showInundation}
        showStationsLayer={showStations}
        interactive
      />

      {/* Top-Left Map Layer Toggles */}
      <div className="absolute left-3 top-3 z-20 flex flex-wrap gap-1.5 sm:left-5 sm:top-5">
        <button
          type="button"
          onClick={() => setBaseMode((m) => (m === 'satellite' ? 'terrain' : 'satellite'))}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700/80 bg-[#0b1326]/90 px-3 py-2 text-xs font-medium text-white shadow-xl backdrop-blur-md hover:border-cyan-400/50"
        >
          {baseMode === 'satellite' ? <Layers className="h-3.5 w-3.5 text-cyan-400" /> : <Globe className="h-3.5 w-3.5 text-cyan-400" />}
          {baseMode === 'satellite' ? 'Terrain View' : 'Satellite View'}
        </button>

        <button
          type="button"
          onClick={() => setShowInundation((v) => !v)}
          className={`rounded-xl border px-3 py-2 text-xs font-medium shadow-xl backdrop-blur-md ${
            showInundation
              ? 'border-teal-400/50 bg-teal-500/20 text-teal-100'
              : 'border-slate-700/80 bg-[#0b1326]/90 text-slate-300'
          }`}
        >
          Flood History (1998–2022)
        </button>

        <button
          type="button"
          onClick={() => setShowStations((v) => !v)}
          className={`hidden rounded-xl border px-3 py-2 text-xs font-medium shadow-xl backdrop-blur-md sm:inline-flex ${
            showStations
              ? 'border-cyan-400/50 bg-cyan-500/20 text-cyan-100'
              : 'border-slate-700/80 bg-[#0b1326]/90 text-slate-300'
          }`}
        >
          Stations
        </button>
      </div>

      {/* Right / Bottom Floating Glass Details Drawer */}
      <aside className="glass-panel absolute bottom-3 left-3 right-3 z-20 max-h-[58vh] space-y-4 overflow-y-auto rounded-2xl p-5 shadow-2xl sm:bottom-5 sm:left-auto sm:right-5 sm:top-5 sm:max-h-[calc(100%-2.5rem)] sm:w-[440px]">
        {/* Location Header */}
        <div className="border-b border-white/15 pb-3.5">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h1 className="text-xl font-bold text-[#F4FAFF]">
                {info.location.place_name || info.location.district || 'Selected Location'}
              </h1>
              <p className="mt-0.5 text-xs font-medium text-[#00D9FF]">
                {info.location.district ? `${info.location.district} District` : 'Outside Telangana'} ·{' '}
                <span className="tabular-nums text-slate-200">
                  {info.location.latitude.toFixed(4)}, {info.location.longitude.toFixed(4)}
                </span>
              </p>
            </div>
            <Link
              to="/map"
              className="shrink-0 rounded-lg border border-white/25 px-2.5 py-1 text-xs font-semibold text-[#F4FAFF] hover:border-[#00D9FF]/60"
            >
              Change
            </Link>
          </div>
          {info.location.nearest_river_context && (
            <p className="mt-1.5 text-xs font-medium text-[#00D9FF]">
              Nearby River Station: {info.location.nearest_river_context}
            </p>
          )}
        </div>

        {/* Official Warnings & Flood Risk */}
        <div className="rounded-xl border border-amber-500/35 bg-[#1a1308]/90 p-3.5">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-sm font-bold text-[#F4FAFF]">
              <AlertTriangle className="h-4 w-4 text-amber-400" />
              Official Warnings
            </span>
            <DataStatusBadge label="Unavailable" />
          </div>
          <p className="mt-1.5 text-sm font-semibold text-amber-100">{info.floodRiskStatus.message}</p>
          <p className="mt-1 text-xs font-medium leading-relaxed text-slate-100">{info.officialWarnings.summary}</p>
        </div>

        {/* Nearby Rainfall */}
        <div className="rounded-xl border border-white/20 bg-[#050a18]/90 p-3.5">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-sm font-bold text-[#F4FAFF]">
              <CloudRain className="h-4 w-4 text-[#00D9FF]" />
              Nearby Rainfall
            </span>
            <DataStatusBadge label="Archived observation" />
          </div>
          <p className="mt-1.5 text-sm font-medium leading-relaxed text-slate-100">{info.rainfall.plainSummary}</p>
          <p className="mt-1.5 text-xs font-medium text-slate-200">
            <strong className="font-semibold text-[#F4FAFF]">Forecast:</strong> {info.rainfall.forecastSummary}
          </p>
          <p className="mt-1 text-[11px] font-medium text-slate-200">{info.rainfall.caveatNote}</p>
        </div>

        {/* Nearby River Water Level */}
        <div className="rounded-xl border border-white/20 bg-[#050a18]/90 p-3.5">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-sm font-bold text-[#F4FAFF]">
              <Waves className="h-4 w-4 text-[#00D9FF]" />
              River Water Level
            </span>
            <DataStatusBadge label="Archived observation" />
          </div>
          <p className="mt-1.5 text-sm font-medium leading-relaxed text-slate-100">{info.waterLevel.plainSummary}</p>
          <p className="mt-1 text-[11px] font-medium text-slate-200">{info.historicalDischargeNote.plainSummary}</p>
        </div>

        {/* Historical Flood Areas */}
        <div className="rounded-xl border border-white/20 bg-[#050a18]/90 p-3.5">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-sm font-bold text-[#F4FAFF]">
              <History className="h-4 w-4 text-[#00D9FF]" />
              Historical Flood Areas
            </span>
            <DataStatusBadge label="Historical record" />
          </div>
          <p className="mt-1.5 text-sm font-medium leading-relaxed text-slate-100">{info.historicalFlood.plainSummary}</p>
          <p className="mt-1 text-[11px] font-medium text-slate-200">{info.historicalFlood.limitationNote}</p>
        </div>

        {/* Safety Advice */}
        <div className="rounded-xl border border-white/20 bg-[#050a18]/90 p-3.5">
          <div className="flex items-center gap-1.5 text-sm font-bold text-[#F4FAFF]">
            <ShieldAlert className="h-4 w-4 text-[#00D9FF]" />
            Safety Guidance
          </div>
          <ul className="mt-2 space-y-1.5 text-xs font-medium text-slate-200">
            {info.safetyGuidance.map((item) => (
              <li key={item.title}>
                • <strong className="font-semibold text-[#F4FAFF]">{item.title}:</strong> {item.detail}
              </li>
            ))}
          </ul>
        </div>

        {/* Actions */}
        <div className="flex gap-2 pt-1">
          <Link
            to="/dashboard"
            className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-cyan-500 px-4 py-2.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
          >
            <LayoutDashboard className="h-4 w-4" />
            View Trends
          </Link>
          <Link
            to="/assistant"
            className="flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-teal-400/40 bg-teal-500/15 px-4 py-2.5 text-xs font-semibold text-teal-100 hover:bg-teal-500/25"
          >
            <Bot className="h-4 w-4" />
            Ask AI
          </Link>
        </div>
      </aside>
    </div>
  );
};
