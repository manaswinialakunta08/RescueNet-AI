import type {
  GeoJSONFeatureCollection,
  IMDSummaryData,
  MLRegistry,
  NDEMDistrictSummary,
  SelectedLocation,
  StationsCatalog,
  TelanganaAdminHierarchy,
  ThresholdsRegistry,
} from '../types/api';
import { computeFeatureCentroid, findDistrictForCoordinates, haversineKm, pointInFeature } from '../utils/geo';

export interface CachedStaticData {
  districts: GeoJSONFeatureCollection;
  ndem: GeoJSONFeatureCollection;
  ndemDistrictSummary: NDEMDistrictSummary[];
  stations: StationsCatalog;
  imdSummary: IMDSummaryData;
  mlRegistry: MLRegistry;
  thresholdsRegistry: ThresholdsRegistry;
  availableAssets?: {
    districts: boolean;
    ndem: boolean;
    ndemSummary: boolean;
    stations: boolean;
    imdSummary: boolean;
    mlRegistry: boolean;
    thresholdsRegistry: boolean;
  };
}

let cachedPromise: Promise<CachedStaticData> | null = null;
let cachedHierarchyPromise: Promise<TelanganaAdminHierarchy> | null = null;

const EMPTY_GEOJSON: GeoJSONFeatureCollection = { type: 'FeatureCollection', features: [] };
const EMPTY_STATIONS: StationsCatalog = { rainfall: [], water_level: [], discharge: [] };
const EMPTY_IMD: IMDSummaryData = {
  district_overall: [],
  monthly_summary: [],
  recent_district_daily: {},
  archive_range: null,
};
const EMPTY_ML_REGISTRY: MLRegistry = {
  registry_version: '1.0.0',
  project: 'RescueNet-AI',
  scope: 'Telangana Hydrological & Historical Flood Reference ML Services',
  global_safety_rule:
    'None of the components issue verified flood alerts or predict flood occurrence without dated labels.',
  components: [],
};
const EMPTY_THRESHOLDS_REGISTRY: ThresholdsRegistry = {
  registry_version: '1.0.0',
  imd_daily_rainfall_categories: {
    source: 'IMD Forecasting SOP',
    observation_window: '24-hour accumulated rainfall',
    categories: [],
  },
  cwc_telangana_river_thresholds: {
    source: 'CWC Flood Forecasting SOP',
    document_date: '2025-04',
    situation_definitions: {},
    stations: [],
    telemetry_station_overlap_note: 'No CWC gauge thresholds are mapped to telemetry stations.',
  },
};

async function fetchJson<T>(path: string, timeoutMs = 8000): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(path, { signal: controller.signal });
    if (!res.ok) {
      throw new Error(`Failed to load verified asset ${path} (HTTP ${res.status})`);
    }
    return (await res.json()) as T;
  } finally {
    window.clearTimeout(timer);
  }
}

async function fetchJsonOptional<T>(path: string, timeoutMs = 8000): Promise<T | null> {
  try {
    return await fetchJson<T>(path, timeoutMs);
  } catch {
    return null;
  }
}

export async function loadVerifiedAdminHierarchy(): Promise<TelanganaAdminHierarchy> {
  if (!cachedHierarchyPromise) {
    cachedHierarchyPromise = fetchJson<TelanganaAdminHierarchy>(
      '/data/telangana_admin_hierarchy.json',
      8000
    ).catch((err) => {
      cachedHierarchyPromise = null;
      throw err;
    });
  }
  return cachedHierarchyPromise;
}

export async function loadVerifiedStaticData(): Promise<CachedStaticData> {
  if (!cachedPromise) {
    cachedPromise = Promise.all([
      fetchJsonOptional<GeoJSONFeatureCollection>('/data/telangana_districts.geojson', 12000),
      fetchJsonOptional<GeoJSONFeatureCollection>('/data/ndem_telangana_verified_districts.geojson', 12000),
      fetchJsonOptional<NDEMDistrictSummary[]>('/data/ndem_district_summary.json', 8000),
      fetchJsonOptional<StationsCatalog>('/data/stations_catalog.json', 8000),
      fetchJsonOptional<IMDSummaryData>('/data/imd_summary.json', 8000),
      fetchJsonOptional<MLRegistry>('/data/ml_registry.json', 8000),
      fetchJsonOptional<ThresholdsRegistry>('/data/thresholds_registry.json', 8000),
    ])
      .then(([districts, ndem, ndemDistrictSummary, stations, imdSummary, mlRegistry, thresholdsRegistry]) => ({
        districts: districts ?? EMPTY_GEOJSON,
        ndem: ndem ?? EMPTY_GEOJSON,
        ndemDistrictSummary: ndemDistrictSummary ?? [],
        stations: stations ?? EMPTY_STATIONS,
        imdSummary: imdSummary ?? EMPTY_IMD,
        mlRegistry: mlRegistry ?? EMPTY_ML_REGISTRY,
        thresholdsRegistry: thresholdsRegistry ?? EMPTY_THRESHOLDS_REGISTRY,
        availableAssets: {
          districts: Boolean(districts && districts.features.length > 0),
          ndem: Boolean(ndem && ndem.features.length > 0),
          ndemSummary: Boolean(ndemDistrictSummary && ndemDistrictSummary.length > 0),
          stations: Boolean(
            stations &&
              (stations.rainfall.length > 0 ||
                stations.water_level.length > 0 ||
                stations.discharge.length > 0)
          ),
          imdSummary: Boolean(imdSummary && imdSummary.district_overall.length > 0),
          mlRegistry: Boolean(mlRegistry),
          thresholdsRegistry: Boolean(thresholdsRegistry),
        },
      }))
      .catch((err) => {
        cachedPromise = null;
        throw err;
      });
  }
  return cachedPromise;
}

export interface LocationSearchHit {
  kind: 'district' | 'station' | 'geocoder';
  label: string;
  subtitle: string;
  latitude: number;
  longitude: number;
  district: string | null;
  addressDetail?: string | null;
}

export function searchVerifiedLocations(query: string, data: CachedStaticData): LocationSearchHit[] {
  const q = query.trim().toLowerCase();
  if (q.length < 2) return [];

  const hits: LocationSearchHit[] = [];

  for (const feat of data.districts.features) {
    const district = String(feat.properties.district ?? '');
    if (district.toLowerCase().includes(q)) {
      const [lat, lon] = computeFeatureCentroid(feat);
      hits.push({
        kind: 'district',
        label: district,
        subtitle: 'Telangana District',
        latitude: Number(lat.toFixed(5)),
        longitude: Number(lon.toFixed(5)),
        district,
        addressDetail: `${district} District, Telangana`,
      });
    }
  }

  for (const wl of data.stations.water_level) {
    const text = `${wl.station} ${wl.district} ${wl.tehsil ?? ''} ${wl.river ?? ''}`.toLowerCase();
    if (text.includes(q)) {
      hits.push({
        kind: 'station',
        label: wl.station,
        subtitle: `River Station${wl.river ? ` • ${wl.river}` : ''} • ${wl.district}`,
        latitude: wl.latitude,
        longitude: wl.longitude,
        district: findDistrictForCoordinates(wl.latitude, wl.longitude, data.districts)?.district ?? null,
        addressDetail: `${wl.station}${wl.tehsil ? `, ${wl.tehsil}` : ''}, ${wl.district}`,
      });
    }
  }

  for (const r of data.stations.rainfall) {
    const text = `${r.station} ${r.district}`.toLowerCase();
    if (text.includes(q)) {
      hits.push({
        kind: 'station',
        label: r.station,
        subtitle: `Rainfall Station • ${r.district}`,
        latitude: r.latitude,
        longitude: r.longitude,
        district: findDistrictForCoordinates(r.latitude, r.longitude, data.districts)?.district ?? null,
        addressDetail: `${r.station}, ${r.district}`,
      });
    }
  }

  return hits.slice(0, 8);
}

interface PhotonFeature {
  geometry: { coordinates: [number, number] };
  properties: {
    name?: string;
    city?: string;
    town?: string;
    village?: string;
    county?: string;
    state?: string;
    postcode?: string;
    osm_value?: string;
    district?: string;
    locality?: string;
  };
}

/**
 * Policy-compliant search-as-you-type autocomplete via OpenStreetMap Photon API (Komoot),
 * bounded strictly to Telangana and validated against the verified 33-district GeoJSON.
 */
export async function searchTelanganaPlacesRemote(
  query: string,
  data: CachedStaticData,
  signal?: AbortSignal
): Promise<LocationSearchHit[]> {
  const q = query.trim();
  if (q.length < 3) return [];

  const timeoutController = new AbortController();
  const timeoutTimer = window.setTimeout(() => timeoutController.abort(), 3500);
  const onParentAbort = () => timeoutController.abort();
  signal?.addEventListener('abort', onParentAbort, { once: true });

  try {
    const url =
      `https://photon.komoot.io/api/?q=${encodeURIComponent(q)}` +
      `&lat=17.85&lon=79.1&bbox=77.15,15.75,81.9,20.0&limit=8&lang=en`;

    const res = await fetch(url, {
      signal: timeoutController.signal,
      headers: { Accept: 'application/json' },
    });
    if (!res.ok) return [];

    const payload = (await res.json()) as { features?: PhotonFeature[] };
    const results: LocationSearchHit[] = [];
    for (const feat of payload.features ?? []) {
      const [lon, lat] = feat.geometry?.coordinates ?? [];
      if (!Number.isFinite(lat) || !Number.isFinite(lon)) continue;

      const distMatch = findDistrictForCoordinates(lat, lon, data.districts);
      if (!distMatch) continue;

      const p = feat.properties ?? {};
      const label = p.name || p.town || p.village || p.city || p.locality || distMatch.district;
      const placeKind = p.osm_value ? p.osm_value.replace(/_/g, ' ') : 'Place';
      const detailParts = [label, p.county, p.postcode ? `PIN ${p.postcode}` : null, distMatch.district, 'Telangana'].filter(
        Boolean
      );

      results.push({
        kind: 'geocoder',
        label,
        subtitle: [placeKind, p.postcode ? `PIN ${p.postcode}` : null, distMatch.district].filter(Boolean).join(' • '),
        latitude: Number(lat.toFixed(5)),
        longitude: Number(lon.toFixed(5)),
        district: distMatch.district,
        addressDetail: detailParts.join(', '),
      });
    }
    return results;
  } catch {
    return [];
  } finally {
    window.clearTimeout(timeoutTimer);
    signal?.removeEventListener('abort', onParentAbort);
  }
}

interface NominatimReverseResult {
  display_name?: string;
  name?: string;
  address?: Record<string, string | undefined>;
}

/**
 * Discrete single-click / GPS reverse geocoding via Nominatim (never called per keystroke).
 */
export async function reverseGeocodePlace(
  latitude: number,
  longitude: number,
  signal?: AbortSignal
): Promise<{ placeName: string | null; addressDetail: string | null }> {
  try {
    const url = `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${latitude}&lon=${longitude}&zoom=14&addressdetails=1`;
    const res = await fetch(url, {
      signal,
      headers: { Accept: 'application/json' },
    });
    if (!res.ok) return { placeName: null, addressDetail: null };
    const row = (await res.json()) as NominatimReverseResult;
    const addr = row.address ?? {};
    const primary =
      row.name ||
      addr.village ||
      addr.town ||
      addr.city ||
      addr.suburb ||
      addr.county ||
      (row.display_name ? row.display_name.split(',')[0] : null);
    return {
      placeName: primary ?? null,
      addressDetail: row.display_name ?? null,
    };
  } catch {
    return { placeName: null, addressDetail: null };
  }
}

export function resolveSelectedLocation(
  latitude: number,
  longitude: number,
  selectionMethod: SelectedLocation['selection_method'],
  data: CachedStaticData,
  placeName: string | null = null,
  addressDetail: string | null = null
): SelectedLocation {
  const distHit = findDistrictForCoordinates(latitude, longitude, data.districts);

  let nearestWlDist = Infinity;
  let nearestTehsil: string | null = null;
  let nearestRiver: string | null = null;
  for (const wl of data.stations.water_level) {
    const d = haversineKm(latitude, longitude, wl.latitude, wl.longitude);
    if (d < nearestWlDist) {
      nearestWlDist = d;
      nearestTehsil = wl.tehsil;
      nearestRiver = wl.river ? `${wl.river}${wl.basin ? ` (${wl.basin} basin)` : ''}` : null;
    }
  }

  return {
    latitude: Number(latitude.toFixed(5)),
    longitude: Number(longitude.toFixed(5)),
    place_name: placeName,
    address_detail: addressDetail,
    district: distHit?.district ?? null,
    d_code_lgd: distHit?.d_code_lgd ?? null,
    nearest_tehsil_context: nearestTehsil ? `${nearestTehsil} (~${nearestWlDist.toFixed(1)} km to nearest gauge)` : null,
    nearest_river_context: nearestRiver,
    selection_method: selectionMethod,
    inside_telangana_boundary: distHit !== null,
    precision_note: distHit
      ? 'District resolved via verified 33-district GeoJSON; official mandal/village polygons are not stored locally.'
      : 'Selected coordinates fall outside Telangana.',
  };
}

export function findNearestNdemPolygons(
  latitude: number,
  longitude: number,
  radiusKm: number,
  data: CachedStaticData
) {
  const containingIds: number[] = [];
  let nearbyCount = 0;
  let nearbyAreaKm2 = 0;
  let nearestCentroidKm: number | null = null;

  for (const feat of data.ndem.features) {
    const pid = Number(feat.properties.id ?? 0);
    const cLat = Number(feat.properties.centroid_lat ?? 0);
    const cLon = Number(feat.properties.centroid_lon ?? 0);
    const area = Number(feat.properties.polygon_area_km2 ?? 0);

    if (pointInFeature(latitude, longitude, feat)) {
      containingIds.push(pid);
    }
    const dist = haversineKm(latitude, longitude, cLat, cLon);
    if (nearestCentroidKm === null || dist < nearestCentroidKm) {
      nearestCentroidKm = dist;
    }
    if (dist <= radiusKm) {
      nearbyCount += 1;
      nearbyAreaKm2 += area;
    }
  }

  return {
    pointInsidePolygon: containingIds.length > 0,
    containingIds,
    nearbyCount,
    nearbyAreaKm2: Number(nearbyAreaKm2.toFixed(4)),
    nearestCentroidKm: nearestCentroidKm !== null ? Number(nearestCentroidKm.toFixed(3)) : null,
  };
}
