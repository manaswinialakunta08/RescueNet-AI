import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { Navbar } from '../components/layout/Navbar';
import { SiteFooter } from '../components/layout/Footer';
import { RescueNetProvider } from '../context/RescueNetContext';
import { AnalyticsDashboardPage } from '../pages/AnalyticsDashboardPage';
import { ChatbotPage } from '../pages/ChatbotPage';
import { LandingPage } from '../pages/LandingPage';
import { LocationDetailsPage } from '../pages/LocationDetailsPage';
import * as analysisService from '../services/analysisService';
import * as apiService from '../services/api';
import { generateDeterministicGroundedReply } from '../services/chatService';
import * as locationService from '../services/locationService';

const ROUTER_FUTURE = {
  v7_startTransition: true,
  v7_relativeSplatPath: true,
} as const;
import type {
  GeoJSONFeatureCollection,
  LocationAnalysisResult,
  TelanganaAdminHierarchy,
} from '../types/api';
import { computeFeatureCentroid, findDistrictForCoordinates } from '../utils/geo';

const optionalPublicData = import.meta.glob(
  '../../public/data/{telangana_districts.geojson,telangana_admin_hierarchy.json}',
  { query: '?raw', import: 'default', eager: true }
) as Record<string, string>;

const RAW_DISTRICTS_TEXT =
  optionalPublicData['../../public/data/telangana_districts.geojson'] ?? null;
const RAW_HIERARCHY_TEXT =
  optionalPublicData['../../public/data/telangana_admin_hierarchy.json'] ?? null;
const HAS_REAL_BOUNDARY_DATA = Boolean(RAW_DISTRICTS_TEXT && RAW_HIERARCHY_TEXT);

function getTestDistricts(): GeoJSONFeatureCollection {
  if (RAW_DISTRICTS_TEXT) {
    return JSON.parse(RAW_DISTRICTS_TEXT) as GeoJSONFeatureCollection;
  }
  return {
    type: 'FeatureCollection',
    features: [
      {
        type: 'Feature',
        properties: { district: 'Mulugu', d_code_lgd: '720' },
        geometry: {
          type: 'Polygon',
          coordinates: [[[79.7, 18.0], [80.7, 18.0], [80.7, 18.6], [79.7, 18.6], [79.7, 18.0]]],
        },
      },
      {
        type: 'Feature',
        properties: { district: 'Adilabad', d_code_lgd: '501' },
        geometry: {
          type: 'Polygon',
          coordinates: [[[78.2, 19.3], [79.0, 19.3], [79.0, 19.9], [78.2, 19.9], [78.2, 19.3]]],
        },
      },
      {
        type: 'Feature',
        properties: { district: 'Bhadradri Kothagudem', d_code_lgd: '683' },
        geometry: {
          type: 'Polygon',
          coordinates: [[[80.3, 17.4], [81.1, 17.4], [81.1, 18.0], [80.3, 18.0], [80.3, 17.4]]],
        },
      },
    ],
  };
}

function getTestHierarchy(): TelanganaAdminHierarchy {
  if (RAW_HIERARCHY_TEXT) {
    return JSON.parse(RAW_HIERARCHY_TEXT) as TelanganaAdminHierarchy;
  }
  return {
    source: 'Unit test fixture',
    counts: { districts: 2, mandals: 2, villages: 41 },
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
            villages: Array.from({ length: 40 }, (_, i) => [
              `5689${String(i).padStart(2, '0')}`,
              `Village_${i + 1}`,
              '504001',
            ]),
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
            villages: [['579101', 'A. Kathigudem', '507136', 18.29, 80.52]],
          },
        ],
      },
    ],
  };
}

function buildMockStaticData(districts: GeoJSONFeatureCollection): locationService.CachedStaticData {
  return {
    districts,
    ndem: { type: 'FeatureCollection', features: [] },
    ndemDistrictSummary: [
      {
        district: 'Mulugu',
        d_code_lgd: 720,
        district_area_km2: 4169.98,
        primary_polygon_count: 220,
        touched_polygon_count: 223,
        flood_footprint_area_km2: 155.062,
      },
    ],
    stations: {
      rainfall: [
        {
          station: 'AKBR',
          district: 'NALGONDA',
          latitude: 16.697,
          longitude: 79.089,
          tehsil: null,
          river: null,
          basin: null,
          tributary: null,
          obs_count: 945,
          min_timestamp: '2023-11-06 15:00:00',
          max_timestamp: '2025-12-27 12:00:00',
          latest_value: 0.5,
          unit: 'mm',
          anomaly_note: 'Raw telemetry note',
          recent_series: [{ timestamp: '2025-10-26 04:50:00', value: 0.5 }],
        },
      ],
      water_level: [
        {
          station: 'Perur',
          wl_dataset: '006',
          district: 'Mulugu',
          tehsil: 'Wazeed',
          river: 'Godavari',
          basin: 'Godavari Basin',
          tributary: null,
          latitude: 18.2,
          longitude: 80.5,
          mean_sea_level: 95,
          obs_count: 500,
          clean_count: 500,
          min_timestamp: '2021-01-05 07:00:00',
          max_timestamp: '2025-12-31 23:00:00',
          latest_clean_timestamp: '2025-12-31 22:00:00',
          has_trailing_25h_clean: true,
          latest_value: 11.4,
          unit: 'm',
          regime_note: 'Standard _006 telemetry',
          recent_series: [{ timestamp: '2025-12-31 22:00:00', value: 11.4 }],
        },
      ],
      discharge: [
        {
          station: 'BAYYARAM',
          district: 'Mahabubabad',
          tehsil: null,
          village: null,
          river: 'Munneru',
          basin: 'Krishna Basin',
          tributary: null,
          latitude: 17.57,
          longitude: 80.1,
          obs_count: 1916,
          min_timestamp: '2003-01-01 08:30:00',
          max_timestamp: '2008-03-31 08:00:00',
          is_current: false,
          latest_value: 0,
          unit: 'm3/s',
          archive_note: 'Historical benchmark 2003-2008',
          recent_series: [{ timestamp: '2008-03-30 08:00:00', value: 0 }],
        },
      ],
    },
    imdSummary: {
      district_overall: [
        {
          district: 'Mulugu',
          assignment_method: 'grid_centroid_inside_district',
          days: 3652,
          mean_daily_mm: 4.6,
          zero_day_pct: 58.3,
          max_daily_mean_mm: 244.8,
          max_grid_peak_mm: 325.6,
          heavy_days: 101,
          very_heavy_days: 33,
          extremely_heavy_days: 8,
        },
      ],
      monthly_summary: [{ month: 7, obs: 310, mean_mm: 11.4, max_mm: 185.0, rainy_day_pct: 61.5 }],
      recent_district_daily: {
        Mulugu: [
          {
            date: '2025-12-30',
            rainfall_mean_mm: 0.2,
            rainfall_max_mm: 1.0,
            assignment_method: 'grid',
          },
        ],
      },
      archive_range: ['2005-01-01', '2025-12-31'],
    },
    mlRegistry: {
      registry_version: '1.0.0',
      project: 'RescueNet-AI',
      scope: 'Telangana',
      global_safety_rule: 'Do not display hydrological predictions as verified flood alerts.',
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
  };
}

describe('RescueNet-AI 4-Section SaaS Website Tests', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(apiService, 'checkBackendHealth').mockResolvedValue({
      baseUrl: 'http://localhost:8000',
      backendReachable: false,
      checkedAt: '2026-12-23T00:00:00.000Z',
      availableEndpoints: [],
      missingEndpoints: [],
      note: 'Offline in unit tests',
    });
  });

  it.skipIf(!HAS_REAL_BOUNDARY_DATA)(
    'verifies all 33 Telangana district boundaries and full 33/617/11285 LGD counts',
    () => {
      const districts = JSON.parse(RAW_DISTRICTS_TEXT!) as GeoJSONFeatureCollection;
      const hierarchy = JSON.parse(RAW_HIERARCHY_TEXT!) as TelanganaAdminHierarchy;
      expect(districts.features).toHaveLength(33);
      expect(hierarchy.counts.districts).toBe(33);
      expect(hierarchy.counts.mandals).toBe(617);
      expect(hierarchy.counts.villages).toBe(11285);

      for (const feat of districts.features) {
        const [lat, lon] = computeFeatureCentroid(feat);
        expect(lat).toBeGreaterThan(15.5);
        expect(lat).toBeLessThan(20.1);
        expect(lon).toBeGreaterThan(77.0);
        expect(lon).toBeLessThan(81.6);
      }

      const hit = findDistrictForCoordinates(17.876, 80.876, districts);
      expect(hit?.district).toBe('Bhadradri Kothagudem');
    }
  );

  it('renders clean Navbar with strictly 4 navigation links in exact order (Home → Assessment → Dashboard → AI Assistant)', () => {
    render(
      <MemoryRouter future={ROUTER_FUTURE}>
        <Navbar />
        <SiteFooter />
      </MemoryRouter>
    );

    const logoImg = screen.getByRole('img', { name: /RescueNet-AI R monogram logo/i });
    expect(logoImg).toHaveAttribute('src', '/rescuenet-r-logo.png');

    const nav = screen.getByRole('navigation', { name: 'Primary navigation' });
    const navLinks = Array.from(nav.querySelectorAll('a'));
    expect(navLinks).toHaveLength(4);
    expect(navLinks.map((a) => a.textContent?.trim())).toEqual([
      'Home',
      'Assessment',
      'Dashboard',
      'AI Assistant',
    ]);
    expect(navLinks.map((a) => a.getAttribute('href'))).toEqual([
      '/',
      '/assessment',
      '/dashboard',
      '/assistant',
    ]);

    const footerNav = screen.getByRole('navigation', { name: 'Footer navigation' });
    const footerLinks = Array.from(footerNav.querySelectorAll('a'));
    expect(footerLinks.map((a) => a.textContent?.trim())).toEqual([
      'Home',
      'Assessment',
      'Dashboard',
      'AI Assistant',
    ]);
    expect(screen.queryByRole('link', { name: /^Map$/i })).not.toBeInTheDocument();
  });

  it('renders Home Page with intro, CTA buttons, verified metrics, and zero map preview', async () => {
    const districts = getTestDistricts();
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue(buildMockStaticData(districts));

    render(
      <RescueNetProvider>
        <MemoryRouter future={ROUTER_FUTURE}>
          <LandingPage />
        </MemoryRouter>
      </RescueNetProvider>
    );

    expect(screen.getByRole('heading', { level: 1, name: 'RescueNet-AI' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Start Flood Assessment/i })).toHaveAttribute(
      'href',
      '/assessment'
    );
    expect(screen.getByRole('link', { name: /View Dashboard/i })).toHaveAttribute('href', '/dashboard');
    expect(screen.getAllByText('33').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('617').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('71').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('1,949').length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByLabelText(/GIS boundary vector map/i)).not.toBeInTheDocument();
    await act(async () => {
      await Promise.resolve();
    });
  });

  it('renders Dashboard with rainfall, water level, discharge, insights, and Unavailable status', async () => {
    const districts = getTestDistricts();
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue(buildMockStaticData(districts));

    render(
      <RescueNetProvider>
        <MemoryRouter future={ROUTER_FUTURE}>
          <AnalyticsDashboardPage />
        </MemoryRouter>
      </RescueNetProvider>
    );

    expect(await screen.findByRole('heading', { level: 1, name: /Monitoring Dashboard/i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /Rainfall Trends/i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /Water-Level Monitoring/i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /River Discharge Archive/i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /Environmental Insights/i })).toBeInTheDocument();
    expect(screen.getAllByText('Unavailable').length).toBeGreaterThan(0);
    await act(async () => {
      await Promise.resolve();
    });
  });

  it('supports District -> Mandal -> Village selection and Flood Assessment rendering', async () => {
    const hierarchy = getTestHierarchy();
    const districts = getTestDistricts();
    vi.spyOn(locationService, 'loadVerifiedAdminHierarchy').mockResolvedValue(hierarchy);
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue(buildMockStaticData(districts));

    const mockResult: LocationAnalysisResult = {
      generatedAt: new Date().toISOString(),
      backendConnected: false,
      location: {
        latitude: 19.67,
        longitude: 78.53,
        place_name: 'Village_40',
        address_detail: 'Adilabad Rural Mandal, Adilabad District',
        district: 'Adilabad',
        d_code_lgd: '501',
        nearest_tehsil_context: 'Adilabad Rural',
        nearest_river_context: null,
        selection_method: 'search',
        precision_note: 'Estimated coordinates based on Adilabad Rural mandal center.',
        inside_telangana_boundary: true,
      },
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
      safetyGuidance: [{ title: 'Safety', detail: 'Avoid flooded underpasses.' }],
    };
    vi.spyOn(analysisService, 'analyzeLocation').mockResolvedValue(mockResult);

    const user = userEvent.setup();
    render(
      <RescueNetProvider>
        <MemoryRouter future={ROUTER_FUTURE}>
          <LocationDetailsPage />
        </MemoryRouter>
      </RescueNetProvider>
    );

    const districtSelect = await screen.findByLabelText(/District/i);
    if (HAS_REAL_BOUNDARY_DATA) {
      await user.selectOptions(districtSelect, 'Bhadradri Kothagudem');
      const mandalSelect = screen.getByLabelText(/Mandal/i);
      await user.selectOptions(mandalSelect, 'Dummugudem');
      const villageSelect = screen.getByLabelText(/Village \/ Place/i);
      expect(villageSelect.querySelectorAll('option').length).toBeGreaterThanOrEqual(85);
    } else {
      await user.selectOptions(districtSelect, 'Adilabad');
      const mandalSelect = screen.getByLabelText(/Mandal/i);
      await user.selectOptions(mandalSelect, 'Adilabad Rural');
      const villageSelect = screen.getByLabelText(/Village \/ Place/i);
      expect(villageSelect.querySelectorAll('option').length).toBeGreaterThanOrEqual(41);
    }

    await user.click(screen.getByRole('button', { name: 'View Assessment' }));

    expect(
      await screen.findByText(/Flood Risk Classification: Flood-risk classification is not currently available/i)
    ).toBeInTheDocument();
  });

  it('renders AI Assistant with exact greeting "Hello! How can I help you?" and grounded replies', async () => {
    const reply = generateDeterministicGroundedReply('Is it safe in heavy rain?', {
      location: null,
      analysis: null,
    });
    expect(reply.mode).toBe('deterministic_grounded_fallback');
    expect(reply.content).toMatch(/1077|112/i);

    render(
      <RescueNetProvider>
        <MemoryRouter future={ROUTER_FUTURE}>
          <ChatbotPage />
        </MemoryRouter>
      </RescueNetProvider>
    );

    expect(screen.getByRole('heading', { level: 1, name: 'AI Assistant' })).toBeInTheDocument();
    expect(screen.getByText('Hello! How can I help you?')).toBeInTheDocument();
    await act(async () => {
      await Promise.resolve();
    });
  });

  it('handles Flood Assessment directory load failure with Retry recovery', async () => {
    const hierarchy = getTestHierarchy();
    const districts = getTestDistricts();
    const spyHierarchy = vi
      .spyOn(locationService, 'loadVerifiedAdminHierarchy')
      .mockRejectedValueOnce(new Error('Network timeout'))
      .mockResolvedValueOnce(hierarchy);
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue(buildMockStaticData(districts));

    window.sessionStorage.setItem(
      'rescuenet_selected_location_v1',
      JSON.stringify({ latitude: 18.29, longitude: 80.52, district: 'Mulugu' })
    );

    const user = userEvent.setup();
    render(
      <RescueNetProvider>
        <MemoryRouter future={ROUTER_FUTURE} initialEntries={['/assessment']}>
          <Routes>
            <Route path="/assessment" element={<LocationDetailsPage />} />
          </Routes>
        </MemoryRouter>
      </RescueNetProvider>
    );

    expect(await screen.findByText(/Unable to Load Administrative Directory/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Retry' }));

    await waitFor(() => {
      expect(spyHierarchy).toHaveBeenCalledTimes(2);
    });
    expect(window.sessionStorage.getItem('rescuenet_selected_location_v1')).toBeNull();
  });

  it('transitions smoothly across all 4 routes and updates aria-current active highlight', async () => {
    const districts = getTestDistricts();
    const hierarchy = getTestHierarchy();
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue(buildMockStaticData(districts));
    vi.spyOn(locationService, 'loadVerifiedAdminHierarchy').mockResolvedValue(hierarchy);

    const user = userEvent.setup();
    render(
      <RescueNetProvider>
        <MemoryRouter future={ROUTER_FUTURE} initialEntries={['/']}>
          <Navbar />
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/assessment" element={<LocationDetailsPage />} />
            <Route path="/dashboard" element={<AnalyticsDashboardPage />} />
            <Route path="/assistant" element={<ChatbotPage />} />
          </Routes>
        </MemoryRouter>
      </RescueNetProvider>
    );

    const nav = screen.getByRole('navigation', { name: 'Primary navigation' });
    const homeLink = nav.querySelector('a[href="/"]') as HTMLAnchorElement;
    const assessmentLink = nav.querySelector('a[href="/assessment"]') as HTMLAnchorElement;
    const dashboardLink = nav.querySelector('a[href="/dashboard"]') as HTMLAnchorElement;
    const assistantLink = nav.querySelector('a[href="/assistant"]') as HTMLAnchorElement;

    expect(homeLink).toHaveAttribute('aria-current', 'page');

    await user.click(assessmentLink);
    expect(await screen.findByRole('heading', { level: 1, name: 'Flood Assessment' })).toBeInTheDocument();
    expect(assessmentLink).toHaveAttribute('aria-current', 'page');
    expect(homeLink).not.toHaveAttribute('aria-current');

    await user.click(dashboardLink);
    expect(await screen.findByRole('heading', { level: 1, name: /Monitoring Dashboard/i })).toBeInTheDocument();
    expect(dashboardLink).toHaveAttribute('aria-current', 'page');

    await user.click(assistantLink);
    expect(await screen.findByRole('heading', { level: 1, name: 'AI Assistant' })).toBeInTheDocument();
    expect(assistantLink).toHaveAttribute('aria-current', 'page');

    await user.click(homeLink);
    expect(await screen.findByRole('heading', { level: 1, name: 'RescueNet-AI' })).toBeInTheDocument();
    expect(homeLink).toHaveAttribute('aria-current', 'page');
    await act(async () => {
      await Promise.resolve();
    });
  });
});
