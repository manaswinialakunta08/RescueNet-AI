export type DataProvenanceTag =
  | 'Current observation'
  | 'Archived observation'
  | 'Estimated (NWP)'
  | 'Historical record'
  | 'Official reference'
  | 'Forecast'
  | 'Unavailable';

export interface SelectedLocation {
  latitude: number;
  longitude: number;
  place_name?: string | null;
  address_detail?: string | null;
  district: string | null;
  d_code_lgd: string | null;
  nearest_tehsil_context: string | null;
  nearest_river_context: string | null;
  selection_method: 'map_click' | 'district_click' | 'search' | 'gps';
  precision_note: string;
  inside_telangana_boundary: boolean;
}

export interface GeoJSONFeature {
  type: 'Feature';
  properties: Record<string, unknown>;
  geometry: {
    type: 'Polygon' | 'MultiPolygon';
    coordinates: number[][][] | number[][][][];
  };
}

export interface GeoJSONFeatureCollection {
  type: 'FeatureCollection';
  features: GeoJSONFeature[];
}

// Tuple: [villageCode, villageName, pincode, optionalLat, optionalLon]
export type AdminVillageTuple = [string, string, string] | [string, string, string, number, number];

export interface AdminMandalEntry {
  code: string;
  name: string;
  lat: number;
  lon: number;
  villages: AdminVillageTuple[];
}

export interface AdminDistrictEntry {
  lgd: string;
  name: string;
  lat: number;
  lon: number;
  mandals: AdminMandalEntry[];
}

export interface TelanganaAdminHierarchy {
  source: string;
  counts: {
    districts: number;
    mandals: number;
    villages: number;
  };
  districts: AdminDistrictEntry[];
}

export interface TimeSeriesPoint {
  timestamp: string;
  value: number;
  flag_gt_50mm?: boolean;
  is_clean?: boolean;
}

export interface RainfallStation {
  station: string;
  district: string;
  latitude: number;
  longitude: number;
  tehsil: null;
  river: null;
  basin: null;
  tributary: null;
  obs_count: number;
  min_timestamp: string;
  max_timestamp: string;
  latest_value: number;
  unit: string;
  anomaly_note: string;
  distance_km?: number;
  recent_series: TimeSeriesPoint[];
}

export interface WaterLevelStation {
  station: string;
  wl_dataset: '006' | '007';
  district: string;
  tehsil: string | null;
  river: string | null;
  basin: string | null;
  tributary: string | null;
  latitude: number;
  longitude: number;
  mean_sea_level: number | null;
  obs_count: number;
  clean_count: number;
  min_timestamp: string;
  max_timestamp: string;
  latest_clean_timestamp: string | null;
  has_trailing_25h_clean: boolean;
  latest_value: number;
  unit: string;
  regime_note: string;
  distance_km?: number;
  recent_series: TimeSeriesPoint[];
}

export interface DischargeStation {
  station: string;
  district: string;
  tehsil: string | null;
  village: string | null;
  river: string | null;
  basin: string | null;
  tributary: string | null;
  latitude: number;
  longitude: number;
  obs_count: number;
  min_timestamp: string;
  max_timestamp: string;
  is_current: false;
  latest_value: number;
  unit: string;
  archive_note: string;
  distance_km?: number;
  recent_series: TimeSeriesPoint[];
}

export interface StationsCatalog {
  rainfall: RainfallStation[];
  water_level: WaterLevelStation[];
  discharge: DischargeStation[];
}

export interface IMDDistrictOverall {
  district: string;
  assignment_method: string;
  days: number;
  mean_daily_mm: number;
  zero_day_pct: number;
  max_daily_mean_mm: number;
  max_grid_peak_mm: number;
  heavy_days: number;
  very_heavy_days: number;
  extremely_heavy_days: number;
}

export interface IMDMonthlySummary {
  month: number;
  obs: number;
  mean_mm: number;
  max_mm: number;
  rainy_day_pct: number;
}

export interface IMDDistrictDailyPoint {
  date: string;
  rainfall_mean_mm: number;
  rainfall_max_mm: number;
  assignment_method: string;
}

export interface IMDSummaryData {
  district_overall: IMDDistrictOverall[];
  monthly_summary: IMDMonthlySummary[];
  recent_district_daily: Record<string, IMDDistrictDailyPoint[]>;
  archive_range: [string, string] | null;
}

export interface NDEMDistrictSummary {
  district: string;
  d_code_lgd: number | string;
  district_area_km2?: number;
  area_km2_approx?: number;
  primary_polygon_count: number;
  inclusive_touch_polygon_count?: number;
  touched_polygon_count?: number;
  flood_footprint_area_km2: number;
  max_single_polygon_km2?: number;
  cross_district_straddle_count?: number;
  inundation_pct_of_district_area?: number;
}

export interface CWCGaugeThreshold {
  station_name: string;
  river: string;
  district: string;
  cwc_network_role: string;
  warning_level: number | null;
  danger_level: number;
  hfl: number;
  hfl_date: string;
  unit: string;
  cwc_division: string;
  official_source: string;
  document_date: string;
  verification_status: string;
}

export interface ThresholdsRegistry {
  registry_version: string;
  imd_daily_rainfall_categories: {
    source: string;
    observation_window: string;
    categories: Array<{
      category: string;
      min_mm_24h: number;
      max_mm_24h: number | null;
      percentile_band: string;
      official_source: string;
    }>;
  };
  cwc_telangana_river_thresholds: {
    source: string;
    document_date: string;
    situation_definitions: Record<string, string>;
    stations: CWCGaugeThreshold[];
    telemetry_station_overlap_note: string;
  };
}

export interface MLRegistryComponent {
  component_name: string;
  dataset_used: string;
  prediction_target: string;
  prediction_horizon: string;
  model_name: string;
  required_input_fields: string[];
  output_fields: string[];
  model_artifact_location: string | null;
  metadata_location: string | null;
  evaluation_results: Record<string, number>;
  status: string;
  approved_for_application: boolean;
  approval_conditions?: string;
  known_limitations: string[];
}

export interface MLRegistry {
  registry_version: string;
  project: string;
  scope: string;
  global_safety_rule: string;
  components: MLRegistryComponent[];
}

export interface CrossDatasetAssessment {
  temporal_spans: Record<string, string | [string, string]>;
  shared_hourly_timestamps: Record<string, number>;
  newly_verified_overlaps: {
    imd_vs_raw_telemetry_rainfall: {
      aligned_district_days: number;
      pearson_corr_imd_vs_raw_telemetry_sum: number;
      imd_mean_mm: number;
      raw_telemetry_daily_sum_mean_mm: number;
      explanation: string;
    };
    imd_2005_2006_vs_bayyaram_discharge: {
      verified_district: string;
      matched_days: number;
      pearson_r_same_day: number;
      pearson_r_rain_lag1d: number;
    };
    imd_2021_2025_vs_wl006_daily: {
      matched_district_days: number;
      pearson_r_rain_vs_daily_wl_max_change: number;
    };
    cwc_threshold_stations_count: number;
    cwc_overlap_with_wl006_007_stations: string[];
    cwc_overlap_with_river_discharge_stations: string[];
    ndem_verified_telangana_polygons: number;
    ndem_districts_with_polygons: number;
  };
  spatial_alignment_wl_to_rainfall: {
    wl_stations_total: number;
    wl_stations_within_5km_of_rain_station: number;
    wl_stations_within_10km_of_rain_station: number;
    min_distance_km: number;
    median_distance_km: number;
    max_distance_km: number;
  };
  gaps_resolved_vs_remaining_blockers: {
    resolved_gaps: string[];
    remaining_blockers_preventing_genuine_flood_classifier: string[];
  };
  can_combine_all_five_datasets: boolean;
  can_build_genuine_flood_classifier: boolean;
  recommended_architecture: string;
}

export interface BackendApiStatus {
  baseUrl: string;
  backendReachable: boolean;
  checkedAt: string;
  availableEndpoints: string[];
  missingEndpoints: string[];
  note: string;
}

export interface LocationAnalysisResult {
  generatedAt: string;
  backendConnected: boolean;
  location: SelectedLocation;
  officialWarnings: {
    liveWarningsAvailable: false;
    summary: string;
    districtCwcStations: CWCGaugeThreshold[];
  };
  rainfall: {
    stationName: string;
    distanceKm: number | null;
    latestValueMm: number | null;
    latestTimestamp: string;
    plainSummary: string;
    districtDailyAverageMm: number | null;
    recentHourlySeries: TimeSeriesPoint[];
    recentDailySeries: IMDDistrictDailyPoint[];
    archiveRange: [string, string] | null;
    caveatNote: string;
    forecastAvailable: boolean;
    forecastSummary: string;
  };
  waterLevel: {
    stationName: string;
    riverName: string | null;
    basinName: string | null;
    distanceKm: number | null;
    latestLevelM: number | null;
    latestTimestamp: string;
    plainSummary: string;
    recentHourlySeries: TimeSeriesPoint[];
    forecastAvailable: boolean;
    forecastSummary: string;
  };
  historicalFlood: {
    dataAvailable?: boolean;
    pointInsidePolygon: boolean;
    nearbyCount: number;
    nearbyAreaKm2: number;
    nearestCentroidKm: number | null;
    districtPolygonCount: number;
    districtFootprintAreaKm2: number;
    plainSummary: string;
    limitationNote: string;
  };
  historicalDischargeNote: {
    stationName: string;
    riverName: string | null;
    basinName: string | null;
    distanceKm: number | null;
    latestValueM3s: number | null;
    unit: string;
    obsCount: number;
    latestTimestamp: string;
    dateRange: string;
    archiveNote: string;
    plainSummary: string;
    recentSeries: TimeSeriesPoint[];
  };
  floodRiskStatus: {
    available: false;
    message: 'Flood-risk classification is not currently available for this location.';
    reason: string;
  };
  safetyGuidance: Array<{ title: string; detail: string }>;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  mode?: 'backend_llm' | 'deterministic_grounded_fallback';
  citations?: string[];
}

export type WeatherFloodRiskLevel =
  | 'LOW'
  | 'MODERATE'
  | 'HIGH'
  | 'CRITICAL'
  | 'INSUFFICIENT_DATA';

export interface WeatherFloodRiskRequest {
  latitude: number;
  longitude: number;
  district?: string | null;
  mandal?: string | null;
  place_name?: string | null;
  include_historical_context?: boolean;
}

export interface WeatherRiskFactor {
  factor: string;
  category: string;
  value: string;
  provenance: string;
  impact: string;
  points: number;
}

export interface WeatherRiskDataSource {
  name: string;
  type: string;
  provenance: string;
  status: string;
}

export interface WeatherFloodRiskResponse {
  risk_level: WeatherFloodRiskLevel;
  risk_score: number | null;
  scoring_method: string;
  assessment_timestamp: string;
  assessment_type: string;
  is_official_warning: boolean;
  location: {
    latitude: number;
    longitude: number;
    district: string | null;
    mandal: string | null;
    place_name: string | null;
    inside_telangana_bounds: boolean;
  };
  rainfall_observation: {
    available: boolean;
    observed_24h_mm: number | null;
    observed_3d_mm: number | null;
    observed_7d_mm: number | null;
    imd_24h_category: string | null;
    valid_hours_24h: number;
    provenance: string;
  };
  forecast_rainfall: {
    available: boolean;
    forecast_24h_mm: number | null;
    forecast_72h_mm: number | null;
    forecast_max_hourly_mm: number | null;
    imd_next_24h_category: string | null;
    valid_hours_24h: number;
    provenance: string;
  };
  river_water_level: {
    available: boolean;
    status: string;
    station_name?: string;
    water_level_m?: number;
    observed_at?: string;
    trend_m_per_hr?: number | null;
    age_hours?: number | null;
    is_stale?: boolean;
    threshold_matched?: boolean;
    matched_cwc_station?: string | null;
    river?: string | null;
    warning_level?: number | null;
    danger_level?: number | null;
    hfl?: number | null;
    threshold_source?: string | null;
    provenance: string;
    note?: string;
  };
  historical_context: {
    available: boolean;
    provenance: string;
    point_inside_ndem_polygon?: boolean;
    nearby_polygon_count?: number;
    nearby_total_area_km2?: number;
    limitation?: string;
    note?: string;
  };
  official_imd_warnings: {
    available: boolean;
    source: string;
    note: string;
  };
  thresholds_used: {
    official_imd_24h_categories: Array<{
      category: string;
      min_mm_24h: number;
      max_mm_24h: number | null;
      percentile_band?: string;
      official_source?: string;
    }>;
    matched_cwc_station: {
      station_name: string | null;
      river: string | null;
      warning_level: number | null;
      danger_level: number | null;
      hfl: number | null;
      source: string | null;
    } | null;
    heuristic_modifiers_non_official: Record<string, number>;
  };
  contributing_factors: WeatherRiskFactor[];
  data_sources: WeatherRiskDataSource[];
  data_freshness: {
    weather_observation_time: string | null;
    weather_age_hours: number | null;
    weather_is_stale: boolean | null;
    stale_threshold_hours: number;
    river_observation_time: string | null;
    river_age_hours: number | null;
    river_is_stale: boolean | null;
  };
  warnings: string[];
  explanation: string;
}
