import type { LocationAnalysisResult, SelectedLocation } from '../types/api';
import { haversineKm } from '../utils/geo';
import { API_BASE_URL, fetchWithTimeout } from './api';
import { findNearestNdemPolygons, loadVerifiedStaticData } from './locationService';

function describeRainfallAmount(mm: number): string {
  if (mm <= 0) return 'no rainfall recorded';
  if (mm < 2.5) return 'very light rainfall';
  if (mm < 15.6) return 'light rainfall';
  if (mm < 64.5) return 'moderate rainfall';
  if (mm < 115.6) return 'heavy rainfall';
  return 'very heavy rainfall';
}

function formatReadableDate(raw: string): string {
  const d = new Date(raw.replace(' ', 'T'));
  if (Number.isNaN(d.getTime())) return raw;
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}

export async function analyzeLocation(location: SelectedLocation): Promise<LocationAnalysisResult> {
  const staticData = await loadVerifiedStaticData();

  let backendConnected = false;
  let backendPayload: Record<string, unknown> | null = null;

  try {
    const res = await fetchWithTimeout(
      `${API_BASE_URL}/api/location/analyze`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          latitude: location.latitude,
          longitude: location.longitude,
          radius_km: 5.0,
          district: location.district ?? null,
          mandal: location.nearest_tehsil_context ?? null,
          place_name: location.place_name ?? null,
        }),
      },
      6000
    );
    if (res.ok) {
      backendConnected = true;
      backendPayload = (await res.json()) as Record<string, unknown>;
    }
  } catch {
    backendConnected = false;
  }

  const backendStations = (backendPayload?.nearest_monitoring_stations ?? {}) as Record<
    string,
    { station?: string; distance_km?: number } | undefined
  >;

  const sortedRain = [...staticData.stations.rainfall]
    .map((s) => ({
      ...s,
      distance_km: Number(haversineKm(location.latitude, location.longitude, s.latitude, s.longitude).toFixed(1)),
    }))
    .sort((a, b) => a.distance_km - b.distance_km);
  const nearestRain =
    (backendConnected &&
      backendStations.rainfall_telemetry?.station &&
      sortedRain.find((s) => s.station === backendStations.rainfall_telemetry?.station)) ||
    sortedRain[0] ||
    null;

  const sortedWl = [...staticData.stations.water_level]
    .map((s) => ({
      ...s,
      distance_km: Number(haversineKm(location.latitude, location.longitude, s.latitude, s.longitude).toFixed(1)),
    }))
    .sort((a, b) => a.distance_km - b.distance_km);
  const nearestWl =
    (backendConnected &&
      backendStations.river_water_level?.station &&
      sortedWl.find((s) => s.station === backendStations.river_water_level?.station)) ||
    sortedWl[0] ||
    null;

  const sortedRd = [...staticData.stations.discharge]
    .map((s) => ({
      ...s,
      distance_km: Number(haversineKm(location.latitude, location.longitude, s.latitude, s.longitude).toFixed(1)),
    }))
    .sort((a, b) => a.distance_km - b.distance_km);
  const nearestRd =
    (backendConnected &&
      backendStations.river_discharge_2003_2008?.station &&
      sortedRd.find((s) => s.station === backendStations.river_discharge_2003_2008?.station)) ||
    sortedRd[0] ||
    null;

  const distName = location.district ?? '';
  const imdDistrictSummary =
    staticData.imdSummary.district_overall.find((d) => d.district.toLowerCase() === distName.toLowerCase()) ?? null;
  const imdRecentDaily = (distName && staticData.imdSummary.recent_district_daily[distName]) || [];

  const ndemDistSummary =
    staticData.ndemDistrictSummary.find((d) => d.district.toLowerCase() === distName.toLowerCase()) ?? null;
  const backendInundation = backendPayload?.historical_flood_inundation as
    | {
        point_inside_ndem_polygon?: boolean;
        nearby_polygon_count?: number;
        nearby_total_area_km2?: number;
        nearest_polygon_centroid_km?: number | null;
      }
    | undefined;
  const ndemDataAvailable = Boolean(
    (backendConnected && backendInundation) || staticData.ndem.features.length > 0
  );
  const ndemHits =
    backendConnected && backendInundation
      ? {
          pointInsidePolygon: Boolean(backendInundation.point_inside_ndem_polygon),
          nearbyCount: Number(backendInundation.nearby_polygon_count ?? 0),
          nearbyAreaKm2: Number(backendInundation.nearby_total_area_km2 ?? 0),
          nearestCentroidKm: backendInundation.nearest_polygon_centroid_km ?? null,
        }
      : findNearestNdemPolygons(location.latitude, location.longitude, 5.0, staticData);

  const backendThresholds = backendPayload?.official_thresholds as
    | { cwc_stations?: LocationAnalysisResult['officialWarnings']['districtCwcStations'] }
    | undefined;
  const districtCwcStations =
    backendConnected && Array.isArray(backendThresholds?.cwc_stations)
      ? backendThresholds.cwc_stations
      : staticData.thresholdsRegistry.cwc_telangana_river_thresholds.stations.filter(
          (s) => distName && s.district.toLowerCase().includes(distName.toLowerCase())
        );

  const backendRainStation = backendStations.rainfall_telemetry;
  const rainPlainSummary = nearestRain
    ? `The nearest rainfall station (${nearestRain.station}, ${nearestRain.distance_km} km away) has a latest archived reading of ${nearestRain.latest_value} mm (${describeRainfallAmount(nearestRain.latest_value)}) recorded on ${formatReadableDate(nearestRain.max_timestamp)}.`
    : backendRainStation?.station
      ? `Nearest rainfall gauge from backend: ${backendRainStation.station} (${backendRainStation.distance_km ?? '?'} km away). Time-series archives are not bundled locally.`
      : 'Local rainfall station observations are unavailable in this clone. Supply external datasets and run the local setup scripts per DATA_SOURCES.md.';

  const backendWlStation = backendStations.river_water_level;
  const wlPlainSummary = nearestWl
    ? `The nearest river station (${nearestWl.station}${nearestWl.river ? ` on the ${nearestWl.river}` : ''}, ${nearestWl.distance_km} km away) recorded a water level of ${nearestWl.latest_value.toFixed(2)} metres on ${formatReadableDate(nearestWl.max_timestamp)}.`
    : backendWlStation?.station
      ? `Nearest river water-level gauge from backend: ${backendWlStation.station} (${backendWlStation.distance_km ?? '?'} km away). Time-series archives are not bundled locally.`
      : 'Local river water-level observations are unavailable in this clone. Supply external datasets per DATA_SOURCES.md.';

  const floodPlainSummary = !ndemDataAvailable
    ? 'Historical flood inundation polygons are excluded from this repository. Supply local NDEM datasets per DATA_SOURCES.md to enable spatial lookup.'
    : ndemHits.pointInsidePolygon
      ? `This location lies inside a historically mapped flood-affected area (1998–2022 satellite archive), with ${ndemHits.nearbyCount} mapped areas within 5 km.`
      : ndemHits.nearbyCount > 0
        ? `This exact point is outside mapped footprints, though ${ndemHits.nearbyCount} historically mapped flood-affected areas exist within 5 km.`
        : 'No historically mapped flood-affected areas (1998–2022 archive) lie within 5 km of this point.';

  const liveForecastAvail = Boolean(backendConnected && backendPayload?.rainfallForecast);

  return {
    generatedAt: new Date().toISOString(),
    backendConnected,
    location,
    officialWarnings: {
      liveWarningsAvailable: false,
      summary:
        'Live government flood alerts are not connected to this platform yet. Please check official updates from IMD Hyderabad, CWC, and Telangana State Disaster Management.',
      districtCwcStations,
    },
    rainfall: {
      stationName: nearestRain?.station ?? backendRainStation?.station ?? 'Unavailable',
      distanceKm: nearestRain?.distance_km ?? backendRainStation?.distance_km ?? null,
      latestValueMm: nearestRain ? nearestRain.latest_value : null,
      latestTimestamp: nearestRain?.max_timestamp ?? 'Unavailable',
      plainSummary: rainPlainSummary,
      districtDailyAverageMm: imdDistrictSummary ? Number(imdDistrictSummary.mean_daily_mm.toFixed(2)) : null,
      recentHourlySeries: nearestRain?.recent_series ?? [],
      recentDailySeries: imdRecentDaily,
      archiveRange: staticData.imdSummary.archive_range,
      caveatNote:
        'Uses archived gauge records up to December 2025 when locally configured, not a live sensor stream. Note that some gauges in this archive missed dry (0 mm) hours or reported unusual spikes.',
      forecastAvailable: liveForecastAvail,
      forecastSummary: liveForecastAvail
        ? 'Live rainfall forecast received from server.'
        : 'Live rainfall predictions are currently unavailable because no live forecasting server is connected.',
    },
    waterLevel: {
      stationName: nearestWl?.station ?? backendWlStation?.station ?? 'Unavailable',
      riverName: nearestWl?.river ?? null,
      basinName: nearestWl?.basin ?? null,
      distanceKm: nearestWl?.distance_km ?? backendWlStation?.distance_km ?? null,
      latestLevelM: nearestWl ? nearestWl.latest_value : null,
      latestTimestamp: nearestWl?.max_timestamp ?? 'Unavailable',
      plainSummary: wlPlainSummary,
      recentHourlySeries: nearestWl?.recent_series ?? [],
      forecastAvailable: false,
      forecastSummary:
        'A current water-level forecast is unavailable because live station sensors are not connected and recent archived records contain missing hours.',
    },
    historicalFlood: {
      dataAvailable: ndemDataAvailable,
      pointInsidePolygon: ndemHits.pointInsidePolygon,
      nearbyCount: ndemHits.nearbyCount,
      nearbyAreaKm2: ndemHits.nearbyAreaKm2,
      nearestCentroidKm: ndemHits.nearestCentroidKm,
      districtPolygonCount: ndemDistSummary?.primary_polygon_count ?? 0,
      districtFootprintAreaKm2: ndemDistSummary ? Number(ndemDistSummary.flood_footprint_area_km2.toFixed(2)) : 0,
      plainSummary: floodPlainSummary,
      limitationNote:
        'These historical maps show places affected during past flood years (1998–2022), but do not record exact flood dates or water depths.',
    },
    historicalDischargeNote: {
      stationName: nearestRd?.station ?? backendStations.river_discharge_2003_2008?.station ?? 'Unavailable',
      riverName: nearestRd?.river ?? null,
      basinName: nearestRd?.basin ?? null,
      distanceKm: nearestRd?.distance_km ?? backendStations.river_discharge_2003_2008?.distance_km ?? null,
      latestValueM3s: nearestRd ? nearestRd.latest_value : null,
      unit: nearestRd?.unit ?? 'm3/sec',
      obsCount: nearestRd?.obs_count ?? 0,
      latestTimestamp: nearestRd?.max_timestamp ?? 'Unavailable',
      dateRange: nearestRd
        ? `${nearestRd.min_timestamp.slice(0, 10)} to ${nearestRd.max_timestamp.slice(0, 10)}`
        : '2003–2008 archive unavailable locally',
      archiveNote: nearestRd?.archive_note ?? 'Historical archive dataset not bundled locally.',
      plainSummary: nearestRd
        ? `The nearest river flow archive (${nearestRd.station}${nearestRd.river ? ` on ${nearestRd.river}` : ''}, ${nearestRd.distance_km} km away) only contains older manual daily records from 2003 to 2008 and does not reflect current conditions.`
        : 'Historical river discharge archives (2003–2008) are not bundled locally. See DATA_SOURCES.md for source instructions.',
      recentSeries: nearestRd?.recent_series ?? [],
    },
    floodRiskStatus: {
      available: false,
      message: 'Flood-risk classification is not currently available for this location.',
      reason:
        (backendConnected &&
          (backendPayload?.genuine_flood_risk as { message?: string } | undefined)?.message) ||
        'Verified dated flood records and official danger levels for nearby local river gauges are not available in this dataset.',
    },
    safetyGuidance: [
      {
        title: 'Never Cross Flooded Roads or Streams',
        detail: 'Standing or moving water can hide deep holes, strong currents, or open drains. Turn around and wait for water to recede.',
      },
      {
        title: 'Follow Official Weather & River Bulletins',
        detail: 'Check daily updates from IMD Hyderabad, CWC, and Telangana emergency services during heavy rain.',
      },
      {
        title: 'Prepare Household Essentials Early',
        detail: 'Keep drinking water, medicines, torchlights, a charged phone/power bank, and key documents in a waterproof bag.',
      },
      {
        title: 'Emergency Contacts',
        detail: 'In an emergency, call Telangana District Control (1077) or National Emergency Helpline (112).',
      },
    ],
  };
}
