import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { WeatherFloodRiskPanel } from '../components/dashboard/WeatherFloodRiskPanel';
import { RescueNetProvider } from '../context/RescueNetContext';
import { AnalyticsDashboardPage } from '../pages/AnalyticsDashboardPage';
import { LocationDetailsPage } from '../pages/LocationDetailsPage';
import * as analysisService from '../services/analysisService';
import * as apiService from '../services/api';
import * as locationService from '../services/locationService';
import * as weatherRiskService from '../services/weatherRiskService';
import type { WeatherFloodRiskResponse } from '../types/api';

const ROUTER_FUTURE = {
  v7_startTransition: true,
  v7_relativeSplatPath: true,
} as const;

function buildRiskResponse(
  overrides: Partial<WeatherFloodRiskResponse> = {}
): WeatherFloodRiskResponse {
  return {
    risk_level: 'HIGH',
    risk_score: 52,
    scoring_method: 'Additive heuristic risk index (0–100, NOT a probability).',
    assessment_timestamp: '2026-12-27T14:00:00+00:00',
    assessment_type: 'rule_based_weather_flood_risk',
    is_official_warning: false,
    location: {
      latitude: 18.19,
      longitude: 79.94,
      district: 'Mulugu',
      mandal: null,
      place_name: null,
      inside_telangana_bounds: true,
    },
    rainfall_observation: {
      available: true,
      observed_24h_mm: 132.4,
      observed_3d_mm: 168.0,
      observed_7d_mm: 210.5,
      imd_24h_category: 'Very Heavy Rainfall',
      valid_hours_24h: 24,
      provenance: 'live_nwp_estimate',
    },
    forecast_rainfall: {
      available: true,
      forecast_24h_mm: 40.2,
      forecast_72h_mm: 95.0,
      forecast_max_hourly_mm: 9.5,
      imd_next_24h_category: 'Moderate Rainfall',
      valid_hours_24h: 24,
      provenance: 'forecast_nwp',
    },
    river_water_level: {
      available: true,
      status: 'ABOVE_NORMAL_WARNING_EXCEEDED',
      station_name: 'Bhadrachalam',
      water_level_m: 46.2,
      observed_at: '2026-12-27T13:30:00+00:00',
      trend_m_per_hr: 0.2,
      age_hours: 0.5,
      is_stale: false,
      threshold_matched: true,
      matched_cwc_station: 'Bhadrachalam',
      river: 'Godavari',
      warning_level: 45.72,
      danger_level: 48.77,
      hfl: 55.66,
      provenance: 'live_gauge_observation',
    },
    historical_context: {
      available: true,
      provenance: 'historical_archive_1998_2022',
      point_inside_ndem_polygon: true,
      nearby_polygon_count: 4,
      nearby_total_area_km2: 2.3,
    },
    official_imd_warnings: {
      available: false,
      source: 'IMD Mausam / API Portal',
      note: 'Automated official IMD warning feeds are not connected.',
    },
    thresholds_used: {
      official_imd_24h_categories: [],
      matched_cwc_station: {
        station_name: 'Bhadrachalam',
        river: 'Godavari',
        warning_level: 45.72,
        danger_level: 48.77,
        hfl: 55.66,
        source: 'CWC SOP',
      },
      heuristic_modifiers_non_official: {},
    },
    contributing_factors: [
      {
        factor: 'observed_24h_rainfall',
        category: 'Very Heavy Rainfall',
        value: '132.4 mm (past 24h NWP estimate)',
        provenance: 'live_nwp_estimate',
        impact: 'high',
        points: 42,
      },
    ],
    data_sources: [
      {
        name: 'Open-Meteo Forecast API',
        type: 'weather_precipitation_past_and_forecast',
        provenance: 'live_nwp_estimate',
        status: 'AVAILABLE',
      },
    ],
    data_freshness: {
      weather_observation_time: '2026-12-27T13:00:00+00:00',
      weather_age_hours: 1.0,
      weather_is_stale: false,
      stale_threshold_hours: 6.0,
      river_observation_time: '2026-12-27T13:30:00+00:00',
      river_age_hours: 0.5,
      river_is_stale: false,
    },
    warnings: ['Official IMD severe-weather warning alerts are not connected.'],
    explanation: 'Weather-based flood risk assessment for Mulugu: HIGH (heuristic score 52/100).',
    ...overrides,
  };
}

describe('Phase 5: Weather-Based Flood Risk Frontend Integration', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(apiService, 'checkBackendHealth').mockResolvedValue({
      baseUrl: 'http://localhost:8000',
      backendReachable: true,
      checkedAt: '2026-12-27T14:00:00.000Z',
      availableEndpoints: [],
      missingEndpoints: [],
      note: 'Connected',
    });
  });

  it('renders full weather risk details with heuristic index (never % probability) and source labels', () => {
    render(
      <WeatherFloodRiskPanel
        locationLabel="Mulugu District"
        loading={false}
        error={null}
        assessment={buildRiskResponse()}
        onRetry={vi.fn()}
      />
    );

    expect(screen.getByTestId('weather-risk-badge')).toHaveTextContent('HIGH');
    expect(screen.getByText('52 / 100')).toBeInTheDocument();
    expect(screen.getByText(/Additive index, not a probability/i)).toBeInTheDocument();
    expect(screen.queryByText('52%')).not.toBeInTheDocument();
    expect(screen.getByText('Estimated (NWP)')).toBeInTheDocument();
    expect(screen.getByText('Forecast')).toBeInTheDocument();
    expect(screen.getByText('Current observation')).toBeInTheDocument();
    expect(screen.getByText('Historical record')).toBeInTheDocument();
    expect(screen.getByText('132.4 mm')).toBeInTheDocument();
    expect(screen.getByText('40.2 mm')).toBeInTheDocument();
    expect(screen.getByText('46.20 m')).toBeInTheDocument();
    expect(screen.getByText(/ML Flood Classification: Unavailable/i)).toBeInTheDocument();
    expect(screen.getByText(/Open-Meteo Forecast API/i)).toBeInTheDocument();
    expect(screen.getByText(/Official IMD severe-weather warning alerts are not connected/i)).toBeInTheDocument();
  });

  it('displays INSUFFICIENT DATA and stale badge — never LOW — when data is missing or stale', () => {
    render(
      <WeatherFloodRiskPanel
        locationLabel="Mulugu District"
        loading={false}
        error={null}
        assessment={buildRiskResponse({
          risk_level: 'INSUFFICIENT_DATA',
          risk_score: null,
          explanation: 'Latest weather data is stale (>6 hours old).',
          data_freshness: {
            weather_observation_time: '2026-12-26T00:00:00+00:00',
            weather_age_hours: 38.0,
            weather_is_stale: true,
            stale_threshold_hours: 6.0,
            river_observation_time: null,
            river_age_hours: null,
            river_is_stale: false,
          },
        })}
        onRetry={vi.fn()}
      />
    );

    expect(screen.getByTestId('weather-risk-badge')).toHaveTextContent('INSUFFICIENT DATA');
    expect(screen.getByTestId('weather-risk-badge')).not.toHaveTextContent('LOW');
    expect(screen.getByText('Stale Weather Data')).toBeInTheDocument();
    expect(screen.getByText('—')).toBeInTheDocument();
    expect(screen.getByText(/Not scored \(insufficient data\)/i)).toBeInTheDocument();
  });

  it('displays API error state with Retry button and never assumes LOW risk', async () => {
    const onRetry = vi.fn();
    const user = userEvent.setup();
    render(
      <WeatherFloodRiskPanel
        locationLabel="Mulugu District"
        loading={false}
        error="Unable to reach the FastAPI weather risk service."
        errorKind="network"
        assessment={null}
        onRetry={onRetry}
      />
    );

    expect(screen.getByRole('alert')).toHaveTextContent('Weather Risk Assessment Unavailable');
    expect(screen.queryByTestId('weather-risk-badge')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Retry Assessment/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('refreshes weather risk assessment when changing districts on Dashboard without duplicate calls', async () => {
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue({
      districts: { type: 'FeatureCollection', features: [] },
      ndem: { type: 'FeatureCollection', features: [] },
      ndemDistrictSummary: [],
      stations: { rainfall: [], water_level: [], discharge: [] },
      imdSummary: {
        district_overall: [
          {
            district: 'Adilabad',
            assignment_method: 'grid',
            days: 100,
            mean_daily_mm: 3.2,
            zero_day_pct: 60,
            max_daily_mean_mm: 100,
            max_grid_peak_mm: 120,
            heavy_days: 5,
            very_heavy_days: 1,
            extremely_heavy_days: 0,
          },
          {
            district: 'Mulugu',
            assignment_method: 'grid',
            days: 100,
            mean_daily_mm: 4.5,
            zero_day_pct: 55,
            max_daily_mean_mm: 150,
            max_grid_peak_mm: 180,
            heavy_days: 8,
            very_heavy_days: 2,
            extremely_heavy_days: 0,
          },
        ],
        monthly_summary: [],
        recent_district_daily: {},
        archive_range: ['2005-01-01', '2025-12-31'],
      },
      mlRegistry: {
        registry_version: '1.0.0',
        project: 'RescueNet-AI',
        scope: 'Telangana',
        global_safety_rule: 'Not an alert system.',
        components: [],
      },
      thresholdsRegistry: {
        registry_version: '1.0.0',
        imd_daily_rainfall_categories: { source: 'IMD', observation_window: '24h', categories: [] },
        cwc_telangana_river_thresholds: {
          source: 'CWC',
          document_date: '2025-04',
          situation_definitions: {},
          stations: [],
          telemetry_station_overlap_note: 'Zero overlap.',
        },
      },
    });
    vi.spyOn(locationService, 'loadVerifiedAdminHierarchy').mockResolvedValue({
      source: 'test',
      counts: { districts: 2, mandals: 0, villages: 0 },
      districts: [
        { lgd: '501', name: 'Adilabad', lat: 19.66, lon: 78.53, mandals: [] },
        { lgd: '720', name: 'Mulugu', lat: 18.19, lon: 79.94, mandals: [] },
      ],
    });

    const spyRisk = vi
      .spyOn(weatherRiskService, 'fetchWeatherFloodRisk')
      .mockImplementation(async (req) =>
        buildRiskResponse({
          risk_level: req.district === 'Mulugu' ? 'HIGH' : 'LOW',
          risk_score: req.district === 'Mulugu' ? 52 : 10,
          location: {
            latitude: req.latitude,
            longitude: req.longitude,
            district: req.district ?? null,
            mandal: null,
            place_name: null,
            inside_telangana_bounds: true,
          },
        })
      );

    const user = userEvent.setup();
    render(
      <RescueNetProvider>
        <MemoryRouter future={ROUTER_FUTURE}>
          <AnalyticsDashboardPage />
        </MemoryRouter>
      </RescueNetProvider>
    );

    expect(await screen.findByTestId('weather-risk-badge')).toHaveTextContent('LOW');
    expect(screen.getByText('Weather-Based Risk')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-weather-risk-value')).toHaveTextContent('LOW');
    expect(screen.getByText(/Index: 10\/100 · ML Flood Classification: Unavailable/i)).toBeInTheDocument();
    expect(spyRisk).toHaveBeenCalledTimes(1);

    await user.selectOptions(screen.getByLabelText('Filter dashboard district'), 'Mulugu');
    await waitFor(() => {
      expect(screen.getByTestId('weather-risk-badge')).toHaveTextContent('HIGH');
      expect(screen.getByTestId('kpi-weather-risk-value')).toHaveTextContent('HIGH');
      expect(screen.getByText(/Index: 52\/100 · ML Flood Classification: Unavailable/i)).toBeInTheDocument();
    });
    expect(spyRisk).toHaveBeenCalledTimes(2);
    expect(spyRisk).toHaveBeenLastCalledWith(
      expect.objectContaining({ district: 'Mulugu', latitude: 18.19, longitude: 79.94 }),
      expect.any(AbortSignal)
    );
  });

  it('validates coordinates and handles HTTP 422, 503, and network errors in fetchWeatherFloodRisk', async () => {
    // Invalid coordinates fail locally without calling fetch
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    await expect(
      weatherRiskService.fetchWeatherFloodRisk({ latitude: 999, longitude: 78.4 })
    ).rejects.toMatchObject({ kind: 'invalid_location' });
    expect(fetchSpy).not.toHaveBeenCalled();

    // HTTP 422 -> invalid_location
    fetchSpy.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'Invalid coordinates' }), { status: 422 })
    );
    await expect(
      weatherRiskService.fetchWeatherFloodRisk({ latitude: 17.3, longitude: 78.4 })
    ).rejects.toMatchObject({ kind: 'invalid_location', status: 422 });

    // HTTP 503 -> unavailable
    fetchSpy.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'Service down' }), { status: 503 })
    );
    await expect(
      weatherRiskService.fetchWeatherFloodRisk({ latitude: 17.3, longitude: 78.4 })
    ).rejects.toMatchObject({ kind: 'unavailable', status: 503 });

    // Network failure -> network
    fetchSpy.mockRejectedValueOnce(new TypeError('Failed to fetch'));
    await expect(
      weatherRiskService.fetchWeatherFloodRisk({ latitude: 17.3, longitude: 78.4 })
    ).rejects.toMatchObject({ kind: 'network' });
  });

  it('completes weather risk fetch cleanly under React StrictMode without getting stuck loading', async () => {
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue({
      districts: { type: 'FeatureCollection', features: [] },
      ndem: { type: 'FeatureCollection', features: [] },
      ndemDistrictSummary: [],
      stations: { rainfall: [], water_level: [], discharge: [] },
      imdSummary: {
        district_overall: [
          {
            district: 'Mulugu',
            assignment_method: 'grid',
            days: 100,
            mean_daily_mm: 4.5,
            zero_day_pct: 55,
            max_daily_mean_mm: 150,
            max_grid_peak_mm: 180,
            heavy_days: 8,
            very_heavy_days: 2,
            extremely_heavy_days: 0,
          },
        ],
        monthly_summary: [],
        recent_district_daily: {},
        archive_range: ['2005-01-01', '2025-12-31'],
      },
      mlRegistry: {
        registry_version: '1.0.0',
        project: 'RescueNet-AI',
        scope: 'Telangana',
        global_safety_rule: 'Not an alert system.',
        components: [],
      },
      thresholdsRegistry: {
        registry_version: '1.0.0',
        imd_daily_rainfall_categories: { source: 'IMD', observation_window: '24h', categories: [] },
        cwc_telangana_river_thresholds: {
          source: 'CWC',
          document_date: '2025-04',
          situation_definitions: {},
          stations: [],
          telemetry_station_overlap_note: 'Zero overlap.',
        },
      },
    });
    vi.spyOn(locationService, 'loadVerifiedAdminHierarchy').mockResolvedValue({
      source: 'test',
      counts: { districts: 1, mandals: 0, villages: 0 },
      districts: [{ lgd: '720', name: 'Mulugu', lat: 18.19, lon: 79.94, mandals: [] }],
    });
    vi.spyOn(weatherRiskService, 'fetchWeatherFloodRisk').mockImplementation(
      async (_req, signal) =>
        new Promise((resolve, reject) => {
          const id = window.setTimeout(() => resolve(buildRiskResponse({ risk_level: 'LOW', risk_score: 0 })), 15);
          signal?.addEventListener('abort', () => {
            window.clearTimeout(id);
            reject(new DOMException('Aborted', 'AbortError'));
          });
        })
    );

    render(
      <React.StrictMode>
        <RescueNetProvider>
          <MemoryRouter future={ROUTER_FUTURE}>
            <AnalyticsDashboardPage />
          </MemoryRouter>
        </RescueNetProvider>
      </React.StrictMode>
    );

    expect(await screen.findByTestId('weather-risk-badge')).toHaveTextContent('LOW');
    expect(screen.queryByText(/Assessing…/i)).not.toBeInTheDocument();
  });

  it('integrates WeatherFloodRiskPanel on /assessment and refreshes when location changes', async () => {
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue({
      districts: { type: 'FeatureCollection', features: [] },
      ndem: { type: 'FeatureCollection', features: [] },
      ndemDistrictSummary: [],
      stations: { rainfall: [], water_level: [], discharge: [] },
      imdSummary: {
        district_overall: [],
        monthly_summary: [],
        recent_district_daily: {},
        archive_range: ['2005-01-01', '2025-12-31'],
      },
      mlRegistry: {
        registry_version: '1.0.0',
        project: 'RescueNet-AI',
        scope: 'Telangana',
        global_safety_rule: 'Not an alert system.',
        components: [],
      },
      thresholdsRegistry: {
        registry_version: '1.0.0',
        imd_daily_rainfall_categories: { source: 'IMD', observation_window: '24h', categories: [] },
        cwc_telangana_river_thresholds: {
          source: 'CWC',
          document_date: '2025-04',
          situation_definitions: {},
          stations: [],
          telemetry_station_overlap_note: 'Zero overlap.',
        },
      },
    });
    vi.spyOn(locationService, 'loadVerifiedAdminHierarchy').mockResolvedValue({
      source: 'test',
      counts: { districts: 2, mandals: 2, villages: 2 },
      districts: [
        {
          lgd: '501',
          name: 'Adilabad',
          lat: 19.66,
          lon: 78.53,
          mandals: [
            {
              code: '4301',
              name: 'Adilabad Rural',
              lat: 19.67,
              lon: 78.53,
              villages: [['1', 'Adilabad Village', '504001', 19.68, 78.54]],
            },
          ],
        },
        {
          lgd: '720',
          name: 'Mulugu',
          lat: 18.19,
          lon: 79.94,
          mandals: [
            {
              code: '4820',
              name: 'Venkatapuram',
              lat: 18.29,
              lon: 80.52,
              villages: [['2', 'Mulugu Village', '507136', 18.3, 80.53]],
            },
          ],
        },
      ],
    });
    vi.spyOn(analysisService, 'analyzeLocation').mockImplementation(async (loc) => ({
      generatedAt: '2026-12-27T14:00:00.000Z',
      backendConnected: true,
      location: loc,
      officialWarnings: { liveWarningsAvailable: false, summary: 'Follow CWC/IMD.', districtCwcStations: [] },
      rainfall: {
        stationName: 'AKBR',
        distanceKm: 12,
        latestValueMm: 0.5,
        latestTimestamp: '2025-12-27 12:00:00',
        plainSummary: 'Sample rainfall summary.',
        districtDailyAverageMm: 3.1,
        recentHourlySeries: [],
        recentDailySeries: [],
        archiveRange: ['2005-01-01', '2025-12-31'],
        caveatNote: 'Archived gauge.',
        forecastAvailable: false,
        forecastSummary: 'Not served.',
      },
      waterLevel: {
        stationName: 'Perur',
        riverName: 'Godavari',
        basinName: 'Godavari Basin',
        distanceKm: 15,
        latestLevelM: 11.4,
        latestTimestamp: '2025-12-31 23:00:00',
        plainSummary: 'River gauge record.',
        recentHourlySeries: [],
        forecastAvailable: false,
        forecastSummary: 'Forecast unavailable.',
      },
      historicalFlood: {
        dataAvailable: true,
        pointInsidePolygon: false,
        nearbyCount: 0,
        nearbyAreaKm2: 0,
        nearestCentroidKm: null,
        districtPolygonCount: 0,
        districtFootprintAreaKm2: 0,
        plainSummary: 'No past flood zones nearby.',
        limitationNote: 'Undated 1998-2022 archive.',
      },
      historicalDischargeNote: {
        stationName: 'BAYYARAM',
        riverName: 'Munneru',
        basinName: 'Krishna',
        distanceKm: 40,
        latestValueM3s: 0,
        unit: 'm3/s',
        obsCount: 1916,
        latestTimestamp: '2008-03-31 08:00:00',
        dateRange: '2003–2008',
        archiveNote: 'Ended March 2008.',
        plainSummary: 'Historical discharge.',
        recentSeries: [],
      },
      floodRiskStatus: {
        available: false,
        message: 'Flood-risk classification is not currently available for this location.',
        reason: 'Dated flood labels absent.',
      },
      safetyGuidance: [{ title: 'Safety', detail: 'Avoid flooded roads.' }],
    }));

    const spyRisk = vi
      .spyOn(weatherRiskService, 'fetchWeatherFloodRisk')
      .mockImplementation(async (req) =>
        buildRiskResponse({
          risk_level: req.district === 'Mulugu' ? 'HIGH' : 'LOW',
          risk_score: req.district === 'Mulugu' ? 52 : 0,
          location: {
            latitude: req.latitude,
            longitude: req.longitude,
            district: req.district ?? null,
            mandal: req.mandal ?? null,
            place_name: req.place_name ?? null,
            inside_telangana_bounds: true,
          },
        })
      );

    const user = userEvent.setup();
    render(
      <RescueNetProvider>
        <MemoryRouter future={ROUTER_FUTURE}>
          <LocationDetailsPage />
        </MemoryRouter>
      </RescueNetProvider>
    );

    const districtSelect = await screen.findByLabelText(/District/i);
    await user.selectOptions(districtSelect, 'Adilabad');
    await user.click(screen.getByRole('button', { name: 'View Assessment' }));

    expect(await screen.findByTestId('weather-risk-badge')).toHaveTextContent('LOW');
    expect(screen.getByText('0 / 100')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /ML Flood Classification: Unavailable/i })).toBeInTheDocument();
    expect(spyRisk).toHaveBeenCalledTimes(1);

    await user.selectOptions(screen.getByLabelText(/District/i), 'Mulugu');
    await user.click(screen.getByRole('button', { name: 'View Assessment' }));

    await waitFor(() => {
      expect(screen.getByTestId('weather-risk-badge')).toHaveTextContent('HIGH');
      expect(screen.getByText('52 / 100')).toBeInTheDocument();
    });
    expect(spyRisk).toHaveBeenCalledTimes(2);
    expect(spyRisk).toHaveBeenLastCalledWith(
      expect.objectContaining({ district: 'Mulugu', latitude: 18.19, longitude: 79.94 }),
      expect.any(AbortSignal)
    );
  });
});
