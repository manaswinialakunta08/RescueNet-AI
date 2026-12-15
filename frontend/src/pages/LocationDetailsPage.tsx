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
import { SpatialCard } from '../components/motion/SpatialSurface';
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
      <div className="flex h-full items-center justify-center bg-[#F7F7F5] px-4">
        <SpatialCard
          revealMode="mount"
          floatSeed={1}
          floatAmplitude={4}
          tiltDegrees={1.2}
          className="max-w-md rounded-2xl border border-[#E8E9E6] bg-white p-8 text-center shadow-sm transition-colors hover:border-[#347F76]/35"
        >
          <MapPin className="mx-auto h-9 w-9 text-[#347F76]" />
          <h1 className="mt-3 font-serif text-2xl font-bold leading-[1.1] tracking-[-0.028em] text-[#202020]">No Location Selected Yet</h1>
          <p className="mt-2 text-sm font-medium text-[#454545]">
            Select your town, village, or district on the Telangana 3D map to see rainfall, river levels, flood history, and safety advice.
          </p>
          <Link
            to="/map"
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-[#347F76] px-6 py-3 text-sm font-semibold text-white transition hover:bg-[#2B6B63]"
          >
            Select Your Location
          </Link>
        </SpatialCard>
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
    <div className="relative h-full w-full overflow-hidden bg-[#F7F7F5]">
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
          className="inline-flex items-center gap-1.5 rounded-xl border border-[#E8E9E6] bg-white/95 px-3 py-2 text-xs font-semibold text-[#202020] shadow-sm backdrop-blur-md hover:border-[#347F76]/40"
        >
          {baseMode === 'satellite' ? <Layers className="h-3.5 w-3.5 text-[#347F76]" /> : <Globe className="h-3.5 w-3.5 text-[#347F76]" />}
          {baseMode === 'satellite' ? 'Terrain View' : 'Satellite View'}
        </button>

        <button
          type="button"
          onClick={() => setShowInundation((v) => !v)}
          className={`rounded-xl border px-3 py-2 text-xs font-semibold shadow-sm backdrop-blur-md ${
            showInundation
              ? 'border-[#347F76]/40 bg-[#DCEFEB]/95 text-[#347F76]'
              : 'border-[#E8E9E6] bg-white/95 text-[#454545]'
          }`}
        >
          Flood History (1998–2022)
        </button>

        <button
          type="button"
          onClick={() => setShowStations((v) => !v)}
          className={`hidden rounded-xl border px-3 py-2 text-xs font-semibold shadow-sm backdrop-blur-md sm:inline-flex ${
            showStations
              ? 'border-[#347F76]/40 bg-[#DCEFEB]/95 text-[#347F76]'
              : 'border-[#E8E9E6] bg-white/95 text-[#454545]'
          }`}
        >
          Stations
        </button>
      </div>

      {/* Right / Bottom Minimal White Glass Details Drawer */}
      <aside className="glass-panel absolute bottom-3 left-3 right-3 z-20 max-h-[58vh] space-y-4 overflow-y-auto rounded-2xl p-5 text-[#202020] shadow-lg sm:bottom-5 sm:left-auto sm:right-5 sm:top-5 sm:max-h-[calc(100%-2.5rem)] sm:w-[440px]">
        {/* Location Header */}
        <div className="border-b border-[#E8E9E6] pb-3.5">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h1 className="font-serif text-xl font-bold leading-[1.1] tracking-[-0.025em] text-[#202020] sm:text-2xl">
                {info.location.place_name || info.location.district || 'Selected Location'}
              </h1>
              <p className="mt-0.5 text-xs font-semibold text-[#347F76]">
                {info.location.district ? `${info.location.district} District` : 'Outside Telangana'} ·{' '}
                <span className="tabular-nums text-[#555555]">
                  {info.location.latitude.toFixed(4)}, {info.location.longitude.toFixed(4)}
                </span>
              </p>
            </div>
            <Link
              to="/map"
              className="shrink-0 rounded-lg border border-[#E8E9E6] bg-[#F7F7F5] px-2.5 py-1 text-xs font-semibold text-[#202020] hover:bg-[#DCEFEB]/50"
            >
              Change
            </Link>
          </div>
          {info.location.nearest_river_context && (
            <p className="mt-1.5 text-xs font-semibold text-[#277FA8]">
              Nearby River Station: {info.location.nearest_river_context}
            </p>
          )}
        </div>

        {/* Official Warnings & Flood Risk */}
        <SpatialCard
          revealMode="mount"
          floatSeed={1}
          floatAmplitude={2.5}
          tiltDegrees={0.6}
          className="rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] p-3.5 transition-colors hover:border-[#347F76]/35"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-sm font-semibold text-[#202020]">
              <AlertTriangle className="h-4 w-4 text-[#277FA8]" />
              Official Warnings
            </span>
            <DataStatusBadge label="Unavailable" />
          </div>
          <p className="mt-1.5 text-sm font-semibold text-[#202020]">{info.floodRiskStatus.message}</p>
          <p className="mt-1 text-xs font-medium leading-relaxed text-[#454545]">{info.officialWarnings.summary}</p>
        </SpatialCard>

        {/* Nearby Rainfall */}
        <SpatialCard
          revealMode="mount"
          floatSeed={2}
          floatAmplitude={2.5}
          tiltDegrees={0.6}
          className="rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] p-3.5 transition-colors hover:border-[#347F76]/35"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-sm font-semibold text-[#202020]">
              <CloudRain className="h-4 w-4 text-[#347F76]" />
              Nearby Rainfall
            </span>
            <DataStatusBadge label="Archived observation" />
          </div>
          <p className="mt-1.5 text-sm font-medium leading-relaxed text-[#202020]">{info.rainfall.plainSummary}</p>
          <p className="mt-1.5 text-xs font-medium text-[#454545]">
            <strong className="font-semibold text-[#202020]">Forecast:</strong> {info.rainfall.forecastSummary}
          </p>
          <p className="mt-1 text-[11px] font-medium text-[#555555]">{info.rainfall.caveatNote}</p>
        </SpatialCard>

        {/* Nearby River Water Level */}
        <SpatialCard
          revealMode="mount"
          floatSeed={3}
          floatAmplitude={2.5}
          tiltDegrees={0.6}
          className="rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] p-3.5 transition-colors hover:border-[#277FA8]/35"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-sm font-semibold text-[#202020]">
              <Waves className="h-4 w-4 text-[#277FA8]" />
              River Water Level
            </span>
            <DataStatusBadge label="Archived observation" />
          </div>
          <p className="mt-1.5 text-sm font-medium leading-relaxed text-[#202020]">{info.waterLevel.plainSummary}</p>
          <p className="mt-1 text-[11px] font-medium text-[#555555]">{info.historicalDischargeNote.plainSummary}</p>
        </SpatialCard>

        {/* Historical Flood Areas */}
        <SpatialCard
          revealMode="mount"
          floatSeed={4}
          floatAmplitude={2.5}
          tiltDegrees={0.6}
          className="rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] p-3.5 transition-colors hover:border-[#347F76]/35"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-sm font-semibold text-[#202020]">
              <History className="h-4 w-4 text-[#347F76]" />
              Historical Flood Areas
            </span>
            <DataStatusBadge label="Historical record" />
          </div>
          <p className="mt-1.5 text-sm font-medium leading-relaxed text-[#202020]">{info.historicalFlood.plainSummary}</p>
          <p className="mt-1 text-[11px] font-medium text-[#555555]">{info.historicalFlood.limitationNote}</p>
        </SpatialCard>

        {/* Safety Advice */}
        <SpatialCard
          revealMode="mount"
          floatSeed={5}
          floatAmplitude={2.5}
          tiltDegrees={0.6}
          className="rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] p-3.5 transition-colors hover:border-[#347F76]/35"
        >
          <div className="flex items-center gap-1.5 text-sm font-semibold text-[#202020]">
            <ShieldAlert className="h-4 w-4 text-[#347F76]" />
            Safety Guidance
          </div>
          <ul className="mt-2 space-y-1.5 text-xs font-medium text-[#454545]">
            {info.safetyGuidance.map((item) => (
              <li key={item.title}>
                • <strong className="font-semibold text-[#202020]">{item.title}:</strong> {item.detail}
              </li>
            ))}
          </ul>
        </SpatialCard>

        {/* Actions */}
        <div className="flex gap-2 pt-1">
          <Link
            to="/dashboard"
            className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#347F76] px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-[#2B6B63]"
          >
            <LayoutDashboard className="h-4 w-4" />
            View Trends
          </Link>
          <Link
            to="/assistant"
            className="flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-[#E8E9E6] bg-white px-4 py-2.5 text-xs font-semibold text-[#202020] transition hover:bg-[#DCEFEB]/45"
          >
            <Bot className="h-4 w-4 text-[#347F76]" />
            Ask AI
          </Link>
        </div>
      </aside>
    </div>
  );
};
