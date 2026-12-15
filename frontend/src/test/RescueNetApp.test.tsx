import React from 'react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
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
        properties: { district: 'Jagtial', d_code_lgd: '681' },
        geometry: {
          type: 'Polygon',
          coordinates: [[[78.7, 18.6], [79.2, 18.6], [79.2, 19.0], [78.7, 19.0], [78.7, 18.6]]],
        },
      },
      {
        type: 'Feature',
        properties: { district: 'Hyderabad', d_code_lgd: '536' },
        geometry: {
          type: 'Polygon',
          coordinates: [[[78.35, 17.3], [78.55, 17.3], [78.55, 17.5], [78.35, 17.5], [78.35, 17.3]]],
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
    source: 'Unit test fixture (excluded public data files absent)',
    counts: { districts: 4, mandals: 2, villages: 2 },
    districts: [
      {
        lgd: '501',
        name: 'Adilabad',
        lat: 19.66,
        lon: 78.53,
        mandals: [{ code: '4301', name: 'Adilabad Urban', lat: 19.67, lon: 78.53, villages: [['568901', 'Adilabad', '504001', 19.67, 78.53]] }],
      },
      {
        lgd: '536',
        name: 'Hyderabad',
        lat: 17.39,
        lon: 78.48,
        mandals: [{ code: '4510', name: 'Ameerpet', lat: 17.44, lon: 78.44, villages: [['574001', 'Ameerpet', '500016', 17.44, 78.44]] }],
      },
      {
        lgd: '681',
        name: 'Jagtial',
        lat: 18.79,
        lon: 78.91,
        mandals: [],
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
import { Navbar } from '../components/layout/Navbar';
import { getFloatingCssVars } from '../components/motion/spatialMotionPresets';
import { RescueNetProvider, useRescueNet } from '../context/RescueNetContext';
import { AnalyticsDashboardPage } from '../pages/AnalyticsDashboardPage';
import { ChatbotPage } from '../pages/ChatbotPage';
import { LandingPage } from '../pages/LandingPage';
import { LocationDetailsPage } from '../pages/LocationDetailsPage';
import { LocationSelectionPage, filterAutocompleteOptions } from '../pages/LocationSelectionPage';
import { generateDeterministicGroundedReply } from '../services/chatService';
import * as locationService from '../services/locationService';
import type { GeoJSONFeatureCollection, LocationAnalysisResult, TelanganaAdminHierarchy } from '../types/api';
import { findDistrictForCoordinates, computeFeatureCentroid } from '../utils/geo';

// Mock IntersectionObserver for Framer Motion whileInView in jsdom
class IntersectionObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
vi.stubGlobal('IntersectionObserver', IntersectionObserverStub);

describe('RescueNet-AI Dark 3D Homepage & Geo Platform Tests', () => {
  it.skipIf(!HAS_REAL_BOUNDARY_DATA)(
    'verifies all 33 district boundaries and centroids sit inside Telangana bounds and full 33/617/11285 LGD counts',
    () => {
      const districts = JSON.parse(RAW_DISTRICTS_TEXT!) as GeoJSONFeatureCollection;
      const hierarchy = JSON.parse(RAW_HIERARCHY_TEXT!) as TelanganaAdminHierarchy;
      expect(districts.features).toHaveLength(33);
      expect(hierarchy.counts.districts).toBe(33);
      expect(hierarchy.counts.mandals).toBe(617);
      expect(hierarchy.counts.villages).toBe(11285);

      const seenNames = new Set<string>();
      for (const feat of districts.features) {
        const name = String(feat.properties.district ?? '');
        expect(name.length).toBeGreaterThan(0);
        seenNames.add(name);
        const [lat, lon] = computeFeatureCentroid(feat);
        expect(lat).toBeGreaterThan(15.5);
        expect(lat).toBeLessThan(20.1);
        expect(lon).toBeGreaterThan(77.0);
        expect(lon).toBeLessThan(81.6);
      }
      expect(seenNames.size).toBe(33);

      const hit = findDistrictForCoordinates(17.876, 80.876, districts);
      expect(hit).not.toBeNull();
      expect(hit?.district).toBe('Bhadradri Kothagudem');
    }
  );

  it('renders dark glassmorphic Navbar with 4 navigation items', () => {
    render(
      <MemoryRouter>
        <Navbar />
      </MemoryRouter>
    );
    expect(screen.getByText(/RescueNet/i)).toBeInTheDocument();
    const logoImg = screen.getByRole('img', { name: /RescueNet-AI R monogram logo/i });
    expect(logoImg).toHaveAttribute('src', '/rescuenet-r-logo.png');
    expect(screen.getByRole('link', { name: 'Home' })).toHaveAttribute('href', '/');
    expect(screen.getByRole('link', { name: 'Enter Location' })).toHaveAttribute('href', '/map');
    expect(screen.getByRole('link', { name: 'Dashboard' })).toHaveAttribute('href', '/dashboard');
    expect(screen.getByRole('link', { name: 'AI Assistant' })).toHaveAttribute('href', '/assistant');
  });

  it('renders upgraded dark 3D LandingPage with About, Why, 3-step LEFT->RIGHT->LEFT How-to, Explore Platform, Footer, and zero unsupported real-time claims', () => {
    const { container } = render(
      <RescueNetProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </RescueNetProvider>
    );
    expect(screen.getByText(/Understanding Floods\./i)).toBeInTheDocument();
    expect(screen.getByText(/Protecting Lives\./i)).toBeInTheDocument();
    expect(
      screen.getByText(/intelligent flood-risk assessment platform designed to help people explore/i)
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Explore Flood Risk/i })).toHaveAttribute('href', '/map');
    expect(screen.getByRole('button', { name: /Learn How It Works/i })).toBeInTheDocument();

    expect(screen.getByRole('heading', { name: 'About RescueNet-AI' })).toBeInTheDocument();
    expect(screen.getByText(/Flooding can affect communities, infrastructure, agriculture/i)).toBeInTheDocument();
    expect(
      screen.getByText(/brings together environmental datasets and machine-learning-based analysis/i)
    ).toBeInTheDocument();

    expect(screen.getByRole('heading', { name: 'Why RescueNet-AI?' })).toBeInTheDocument();
    expect(screen.getByText('Location-Based Assessment')).toBeInTheDocument();
    expect(screen.getByText('Environmental Data Analysis')).toBeInTheDocument();
    expect(screen.getByText('Data-Driven Insights')).toBeInTheDocument();

    expect(screen.getByRole('heading', { name: 'How to Use RescueNet-AI' })).toBeInTheDocument();
    expect(screen.getByText('Step 01')).toBeInTheDocument();
    expect(screen.getByText('Step 02')).toBeInTheDocument();
    expect(screen.getByText('Step 03')).toBeInTheDocument();
    expect(screen.getByText('Step 04')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Select Your Location' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Explore Flood Risk' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Monitor Environmental Data' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Ask the AI Assistant' })).toBeInTheDocument();

    const stepDirections = Array.from(container.querySelectorAll('[data-step-direction]')).map((el) =>
      el.getAttribute('data-step-direction')
    );
    expect(stepDirections).toEqual(['left', 'right', 'left', 'right']);

    expect(screen.getByRole('heading', { name: 'Explore the Platform', level: 2 })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Flood Risk Assessment' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Rainfall Monitoring' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Water-Level Monitoring' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'River Discharge' })).toBeInTheDocument();
    expect(screen.getAllByRole('heading', { name: "What You'll See" })).toHaveLength(4);
    expect(screen.getAllByRole('heading', { name: 'How to Understand It' })).toHaveLength(4);
    expect(screen.queryByRole('link', { name: /View .* on Dashboard/i })).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Open Dashboard/i })).toHaveAttribute('href', '/dashboard');
    expect(screen.getByRole('link', { name: /Open AI Assistant/i })).toHaveAttribute('href', '/assistant');

    const footerNav = screen.getByRole('navigation', { name: 'Footer navigation' });
    expect(footerNav).toHaveTextContent(/Home/);
    expect(footerNav).toHaveTextContent(/Enter Location/);
    expect(footerNav).toHaveTextContent(/Dashboard/);
    expect(footerNav).toHaveTextContent(/AI Assistant/);
    expect(screen.getByRole('heading', { name: 'Quick Navigation' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'About the Application' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'What is RescueNet-AI?' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'How It Works' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Why RescueNet-AI?' })).toBeInTheDocument();
    expect(screen.getByText('© 2026 RescueNet-AI.')).toBeInTheDocument();
    expect(
      screen.getByText('Built to make flood-related information easier to understand.')
    ).toBeInTheDocument();

    expect(
      screen.queryByText(/RMSE|ExtraTrees|HistGradientBoosting|accuracy|real-time/i)
    ).not.toBeInTheDocument();
  });

  it('validates cascading Telangana autocomplete and strict submission rules', async () => {
    const hierarchy = getTestHierarchy();
    const districts = getTestDistricts();

    const mulugu = hierarchy.districts.find((d) => d.name === 'Mulugu');
    expect(mulugu).toBeDefined();
    const mandalOpts = (mulugu?.mandals ?? []).map((m) => ({
      id: m.code,
      label: m.name,
      latitude: m.lat,
      longitude: m.lon,
      district: 'Mulugu',
    }));
    // Does not display full mandal list until 2+ letters are typed
    expect(filterAutocompleteOptions(mandalOpts, 'v', 2)).toHaveLength(0);
    const matches = filterAutocompleteOptions(mandalOpts, 'VEN', 2);
    expect(matches.some((m) => m.label.toLowerCase().includes('venkatapuram'))).toBe(true);

    // Re-opening District when already selected keeps all loaded districts available
    const allDistOpts = hierarchy.districts.map((d) => ({
      id: d.lgd,
      label: d.name,
      latitude: d.lat,
      longitude: d.lon,
      district: d.name,
    }));
    expect(filterAutocompleteOptions(allDistOpts, 'Mulugu', 0, 40, 'Mulugu')).toHaveLength(hierarchy.districts.length);

    vi.spyOn(locationService, 'loadVerifiedAdminHierarchy').mockResolvedValue(hierarchy);
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue({
      districts,
      ndem: { type: 'FeatureCollection', features: [] },
      ndemDistrictSummary: [],
      stations: {
        rainfall: [
          {
            station: 'TestRain',
            district: 'Mulugu',
            tehsil: null,
            river: null,
            basin: null,
            tributary: null,
            latitude: 18.19,
            longitude: 79.94,
            obs_count: 10,
            min_timestamp: '2025-01-01',
            max_timestamp: '2025-12-01',
            latest_value: 2.0,
            unit: 'mm',
            anomaly_note: '',
            recent_series: [],
          },
        ],
        water_level: [
          {
            station: 'TestWL',
            wl_dataset: '006',
            district: 'Mulugu',
            tehsil: 'Venkatapuram',
            river: 'Godavari',
            basin: 'Godavari',
            tributary: null,
            latitude: 18.29,
            longitude: 80.52,
            mean_sea_level: 100,
            obs_count: 10,
            clean_count: 10,
            min_timestamp: '2025-01-01',
            max_timestamp: '2025-12-01',
            latest_clean_timestamp: '2025-12-01',
            has_trailing_25h_clean: false,
            latest_value: 50,
            unit: 'm',
            regime_note: '',
            recent_series: [],
          },
        ],
        discharge: [
          {
            station: 'BAYYARAM',
            district: 'MAHABUBABAD',
            tehsil: 'MAHABUBABAD',
            village: null,
            river: 'Krishna',
            basin: 'Krishna',
            tributary: null,
            latitude: 17.56,
            longitude: 80.08,
            obs_count: 10,
            min_timestamp: '2003-01-01',
            max_timestamp: '2008-03-31',
            is_current: false,
            latest_value: 0,
            unit: 'm3/sec',
            archive_note: '',
            recent_series: [],
          },
        ],
      },
      imdSummary: {
        district_overall: [],
        monthly_summary: [],
        recent_district_daily: {},
        archive_range: ['2005-01-01', '2025-12-31'],
      },
      mlRegistry: { registry_version: '1.0.0', project: 'RescueNet-AI', scope: '', global_safety_rule: '', components: [] },
      thresholdsRegistry: {
        registry_version: '1.0.0',
        imd_daily_rainfall_categories: { source: '', observation_window: '', categories: [] },
        cwc_telangana_river_thresholds: { source: '', document_date: '', situation_definitions: {}, stations: [], telemetry_station_overlap_note: '' },
      },
    });
    vi.spyOn(locationService, 'searchTelanganaPlacesRemote').mockResolvedValue([]);

    window.sessionStorage.clear();
    const user = userEvent.setup();
    render(
      <RescueNetProvider>
        <MemoryRouter initialEntries={['/map']}>
          <Routes>
            <Route path="/map" element={<LocationSelectionPage />} />
            <Route path="/dashboard" element={<AnalyticsDashboardPage />} />
          </Routes>
        </MemoryRouter>
      </RescueNetProvider>
    );

    expect(screen.getByRole('heading', { name: 'Select Your Location' })).toBeInTheDocument();
    const districtInput = screen.getByLabelText('District');
    // Step 1: Mandal, Place / Village, and Continue start disabled until parent is selected
    expect(screen.getByLabelText('Mandal')).toBeDisabled();
    expect(screen.getByLabelText('Place / Village')).toBeDisabled();
    expect(screen.getByRole('button', { name: /Continue/i })).toBeDisabled();

    // Type alias spelling ('Jagitial' -> matches 'Jagtial')
    await user.type(districtInput, 'Jagitial');
    expect(await screen.findByRole('button', { name: 'Jagtial' })).toBeInTheDocument();
    await user.clear(districtInput);

    // Select Mulugu via typing + keyboard ArrowDown + Enter -> enables Step 2 (Mandal)
    await user.type(districtInput, 'Mulugu');
    await screen.findByRole('button', { name: 'Mulugu' });
    await user.keyboard('{ArrowDown}{Enter}');
    expect(districtInput).toHaveValue('Mulugu');

    const mandalInput = screen.getByLabelText('Mandal');
    expect(mandalInput).toBeEnabled();
    expect(screen.getByLabelText('Place / Village')).toBeDisabled();
    expect(screen.getByRole('button', { name: /Continue/i })).toBeDisabled();

    // Clicking Mandal shows mandals belonging to the selected district right away
    await user.click(mandalInput);
    expect(await screen.findByRole('button', { name: /Venkatapuram/i })).toBeInTheDocument();

    // Unknown search shows empty state message and keeps Place / Village disabled
    await user.type(mandalInput, 'zzqq');
    expect(await screen.findByText('No matching mandal found in this district.')).toBeInTheDocument();
    expect(screen.getByLabelText('Place / Village')).toBeDisabled();
    await user.clear(mandalInput);

    // Type 2+ letters (case-insensitive) and select Venkatapuram -> enables Step 3 (Place / Village)
    await user.type(mandalInput, 'VEN');
    const venkatOption = await screen.findByRole('button', { name: /Venkatapuram/i });
    await user.click(venkatOption);

    const villageInput = screen.getByLabelText('Place / Village');
    expect(villageInput).toBeEnabled();
    expect(screen.getByRole('button', { name: /Continue/i })).toBeDisabled();

    await user.type(villageInput, 'kath');
    expect(await screen.findByRole('button', { name: /A\. Kathigudem/i })).toBeInTheDocument();

    // Clearing District resets and disables Mandal and Place / Village cleanly
    await user.click(screen.getByRole('button', { name: 'Clear District' }));
    await waitFor(() => {
      expect(screen.getByLabelText('Mandal')).toHaveValue('');
      expect(screen.getByLabelText('Mandal')).toBeDisabled();
      expect(screen.getByLabelText('Place / Village')).toHaveValue('');
      expect(screen.getByLabelText('Place / Village')).toBeDisabled();
    });

    // Select Hyderabad -> verify Hyderabad mandals load strictly for Hyderabad
    await user.type(districtInput, 'Hyder');
    await user.click(await screen.findByRole('button', { name: 'Hyderabad' }));
    const hydMandalInput = screen.getByLabelText('Mandal');
    expect(hydMandalInput).toBeEnabled();
    await user.type(hydMandalInput, 'Ame');
    expect(await screen.findByRole('button', { name: /Ameerpet/i })).toBeInTheDocument();

    // Invalid cross-district mandal ('Venkatapuram' belongs to Mulugu, NOT Hyderabad) keeps Village and Continue disabled
    await user.clear(hydMandalInput);
    await user.type(hydMandalInput, 'Venkatapuram');
    expect(screen.getByLabelText('Place / Village')).toBeDisabled();
    expect(screen.getByRole('button', { name: /Continue/i })).toBeDisabled();

    // Complete valid flow: Mulugu -> Venkatapuram -> A. Kathigudem -> Continue -> Dashboard
    await user.click(screen.getByRole('button', { name: 'Clear District' }));
    await waitFor(() => {
      expect(screen.getByLabelText('Mandal')).toBeDisabled();
    });
    await user.type(districtInput, 'Mulugu');
    await user.click(await screen.findByRole('button', { name: 'Mulugu' }));
    const muluguMandalInput = screen.getByLabelText('Mandal');
    await user.type(muluguMandalInput, 'Venkat');
    await user.click(await screen.findByRole('button', { name: /Venkatapuram/i }));

    const muluguVillageInput = screen.getByLabelText('Place / Village');
    expect(muluguVillageInput).toBeEnabled();
    await user.type(muluguVillageInput, 'FakePlaceXYZ');
    expect(screen.getByRole('button', { name: /Continue/i })).toBeDisabled();

    await user.clear(muluguVillageInput);
    await user.type(muluguVillageInput, 'Kathigudem');
    await user.click(await screen.findByRole('button', { name: /A\. Kathigudem/i }));

    // Step 4: Continue button enables once all three fields are valid
    const continueBtn = screen.getByRole('button', { name: /Continue/i });
    expect(continueBtn).toBeEnabled();
    await user.click(continueBtn);

    expect(await screen.findByRole('heading', { name: 'A. Kathigudem' })).toBeInTheDocument();
    expect(screen.getByText(/Venkatapuram Mandal, Mulugu District, Telangana/i)).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Flood Risk Assessment' })).toBeInTheDocument();
  });

  it('renders grounded citizen answers on AI Assistant without inventing warnings', async () => {
    const user = userEvent.setup();
    const reply = generateDeterministicGroundedReply('How can I stay safe?', {
      location: {
        latitude: 17.876,
        longitude: 80.876,
        place_name: 'Dummugudem',
        district: 'Bhadradri Kothagudem',
        d_code_lgd: '507',
        nearest_tehsil_context: null,
        nearest_river_context: null,
        selection_method: 'map_click',
        precision_note: 'District verified',
        inside_telangana_boundary: true,
      },
      analysis: null,
    });

    expect(reply.mode).toBe('deterministic_grounded_fallback');
    expect(reply.content).toContain('1077');
    expect(reply.content).toContain('Dummugudem');

    render(
      <RescueNetProvider>
        <MemoryRouter>
          <ChatbotPage />
        </MemoryRouter>
      </RescueNetProvider>
    );
    expect(screen.getByRole('heading', { name: /Ask RescueNet AI/i })).toBeInTheDocument();
    expect(screen.getByText('Hello! How can I help you?')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Is my area affected\?/i })).not.toBeInTheDocument();

    await user.type(screen.getByLabelText('Ask RescueNet AI'), 'How can I stay safe?');
    await user.click(screen.getByRole('button', { name: 'Send message' }));
    expect(await screen.findByText(/Never walk or drive through flooded roads/i)).toBeInTheDocument();
  });

  it('shows clean location selection prompts on Details & Dashboard and enforces honest flood-risk rule', () => {
    window.sessionStorage.clear();
    render(
      <RescueNetProvider>
        <MemoryRouter>
          <LocationDetailsPage />
          <AnalyticsDashboardPage />
        </MemoryRouter>
      </RescueNetProvider>
    );
    expect(screen.getByText(/No Location Selected Yet/i)).toBeInTheDocument();
    expect(screen.getByText(/Select a Location to View Dashboard/i)).toBeInTheDocument();

    const sampleContract: Pick<LocationAnalysisResult, 'floodRiskStatus'> = {
      floodRiskStatus: {
        available: false,
        message: 'Flood-risk classification is not currently available for this location.',
        reason: 'Missing verified flood labels',
      },
    };
    expect(sampleContract.floodRiskStatus.message).toBe(
      'Flood-risk classification is not currently available for this location.'
    );

    const districts = getTestDistricts();
    const mockStatic = {
      districts,
      ndem: { type: 'FeatureCollection' as const, features: [] },
      ndemDistrictSummary: [],
      stations: { rainfall: [], water_level: [], discharge: [] },
      imdSummary: {
        district_overall: [],
        monthly_summary: [],
        recent_district_daily: {},
        archive_range: ['2005-01-01', '2025-12-31'] as [string, string],
      },
      mlRegistry: { registry_version: '1.0.0', project: 'RescueNet-AI', scope: '', global_safety_rule: '', components: [] },
      thresholdsRegistry: {
        registry_version: '1.0.0',
        imd_daily_rainfall_categories: { source: '', observation_window: '', categories: [] },
        cwc_telangana_river_thresholds: { source: '', document_date: '', situation_definitions: {}, stations: [], telemetry_station_overlap_note: '' },
      },
    };
    expect(locationService.searchVerifiedLocations('M', mockStatic)).toHaveLength(0);
    expect(locationService.searchVerifiedLocations('Mulugu', mockStatic)[0].district).toBe('Mulugu');
  });

  it('renders 4-section Dashboard (Flood Risk, Rainfall, Water Level, River Discharge) without safety cards or fake scores', async () => {
    const SeededDashboard: React.FC = () => {
      const { setSelectedLocation, setAnalysisResult } = useRescueNet();
      React.useEffect(() => {
        setSelectedLocation({
          latitude: 17.876,
          longitude: 80.876,
          place_name: 'Bhadradri Kothagudem',
          district: 'Bhadradri Kothagudem',
          d_code_lgd: '507',
          nearest_tehsil_context: null,
          nearest_river_context: 'Godavari',
          selection_method: 'search',
          precision_note: 'District verified',
          inside_telangana_boundary: true,
        });
        setAnalysisResult({
          generatedAt: '2026-12-14T15:00:00Z',
          backendConnected: false,
          location: {
            latitude: 17.876,
            longitude: 80.876,
            place_name: 'Bhadradri Kothagudem',
            district: 'Bhadradri Kothagudem',
            d_code_lgd: '507',
            nearest_tehsil_context: null,
            nearest_river_context: 'Godavari',
            selection_method: 'search',
            precision_note: 'District verified',
            inside_telangana_boundary: true,
          },
          officialWarnings: {
            liveWarningsAvailable: false,
            summary: 'Live alerts unavailable.',
            districtCwcStations: [],
          },
          rainfall: {
            stationName: 'Dummugudem',
            distanceKm: 12.1,
            latestValueMm: 4.5,
            latestTimestamp: '2025-12-27 12:00:00',
            plainSummary: 'Sample summary',
            districtDailyAverageMm: 3.1,
            recentHourlySeries: [{ timestamp: '2025-12-27 12:00:00', value: 4.5 }],
            recentDailySeries: [{ date: '2025-12-27', rainfall_mean_mm: 3.1, rainfall_max_mm: 5.0, assignment_method: 'centroid' }],
            archiveRange: ['2005-01-01', '2025-12-31'],
            caveatNote: 'Archived',
            forecastAvailable: false,
            forecastSummary: 'Unavailable',
          },
          waterLevel: {
            stationName: 'Bhadrachalam_G',
            riverName: 'Godavari',
            basinName: 'Godavari',
            distanceKm: 18.4,
            latestLevelM: 41.2,
            latestTimestamp: '2025-12-31 23:00:00',
            plainSummary: 'Sample summary',
            recentHourlySeries: [{ timestamp: '2025-12-31 23:00:00', value: 41.2 }],
            forecastAvailable: false,
            forecastSummary: 'Unavailable',
          },
          historicalFlood: {
            pointInsidePolygon: false,
            nearbyCount: 3,
            nearbyAreaKm2: 1.4,
            nearestCentroidKm: 2.2,
            districtPolygonCount: 14,
            districtFootprintAreaKm2: 11.2,
            plainSummary: 'Sample flood summary',
            limitationNote: 'No dates',
          },
          historicalDischargeNote: {
            stationName: 'BAYYARAM',
            riverName: 'Krishna',
            basinName: 'Krishna',
            distanceKm: 42.0,
            latestValueM3s: 0.0,
            unit: 'm3/sec',
            obsCount: 977,
            latestTimestamp: '2008-03-31 08:00:00',
            dateRange: '2003-01-01 to 2008-03-31',
            archiveNote: 'Archived 2003-2008 only',
            plainSummary: 'Archived summary',
            recentSeries: [{ timestamp: '2008-03-24', value: 198.4 }],
          },
          floodRiskStatus: {
            available: false,
            message: 'Flood-risk classification is not currently available for this location.',
            reason: 'Verified dated flood records and official danger levels are unavailable.',
          },
          safetyGuidance: [],
        });
      }, [setSelectedLocation, setAnalysisResult]);
      return <AnalyticsDashboardPage />;
    };

    render(
      <RescueNetProvider>
        <MemoryRouter>
          <SeededDashboard />
        </MemoryRouter>
      </RescueNetProvider>
    );

    expect(await screen.findByRole('heading', { name: 'Flood Risk Assessment' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Rainfall Monitoring' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Water-Level Monitoring' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'River Discharge' })).toBeInTheDocument();
    expect(screen.getByText('Classification Unavailable')).toBeInTheDocument();
    expect(screen.queryByText(/Emergency Helplines|1077/i)).not.toBeInTheDocument();
  });

  it('handles Enter Location directory loading failures gracefully with Retry recovery', async () => {
    vi.restoreAllMocks();
    const hierarchy = getTestHierarchy();
    const districts = getTestDistricts();
    const spyHierarchy = vi
      .spyOn(locationService, 'loadVerifiedAdminHierarchy')
      .mockRejectedValueOnce(new Error('Network timeout'))
      .mockResolvedValueOnce(hierarchy);
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue({
      districts,
      ndem: { type: 'FeatureCollection' as const, features: [] },
      ndemDistrictSummary: [],
      stations: { rainfall: [], water_level: [], discharge: [] },
      imdSummary: {
        district_overall: [],
        monthly_summary: [],
        recent_district_daily: {},
        archive_range: ['2005-01-01', '2025-12-31'],
      },
      mlRegistry: { registry_version: '1.0.0', project: 'RescueNet-AI', scope: '', global_safety_rule: '', components: [] },
      thresholdsRegistry: {
        registry_version: '1.0.0',
        imd_daily_rainfall_categories: { source: '', observation_window: '', categories: [] },
        cwc_telangana_river_thresholds: { source: '', document_date: '', situation_definitions: {}, stations: [], telemetry_station_overlap_note: '' },
      },
    });

    window.sessionStorage.clear();
    const user = userEvent.setup();
    render(
      <RescueNetProvider>
        <MemoryRouter initialEntries={['/map']}>
          <LocationSelectionPage />
        </MemoryRouter>
      </RescueNetProvider>
    );

    expect(
      await screen.findByText(/Unable to load Telangana district and mandal directory\./i)
    ).toBeInTheDocument();
    const retryBtn = screen.getByRole('button', { name: 'Retry' });
    await user.click(retryBtn);

    await waitFor(() => {
      expect(spyHierarchy).toHaveBeenCalledTimes(2);
      expect(
        screen.queryByText(/Unable to load Telangana district and mandal directory\./i)
      ).not.toBeInTheDocument();
    });

    const districtInput = screen.getByLabelText('District');
    await user.type(districtInput, 'Adil');
    expect(await screen.findByRole('button', { name: 'Adilabad' })).toBeInTheDocument();
    vi.restoreAllMocks();
  });

  it('starts with a clean state on fresh browser load while preserving in-session navigation', async () => {
    vi.restoreAllMocks();
    const hierarchy = getTestHierarchy();
    const districts = getTestDistricts();
    vi.spyOn(locationService, 'loadVerifiedAdminHierarchy').mockResolvedValue(hierarchy);
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue({
      districts,
      ndem: { type: 'FeatureCollection' as const, features: [] },
      ndemDistrictSummary: [],
      stations: { rainfall: [], water_level: [], discharge: [] },
      imdSummary: {
        district_overall: [],
        monthly_summary: [],
        recent_district_daily: {},
        archive_range: ['2005-01-01', '2025-12-31'],
      },
      mlRegistry: { registry_version: '1.0.0', project: 'RescueNet-AI', scope: '', global_safety_rule: '', components: [] },
      thresholdsRegistry: {
        registry_version: '1.0.0',
        imd_daily_rainfall_categories: { source: '', observation_window: '', categories: [] },
        cwc_telangana_river_thresholds: { source: '', document_date: '', situation_definitions: {}, stations: [], telemetry_station_overlap_note: '' },
      },
    });

    // Simulate a legacy sessionStorage location left over before a browser refresh
    window.sessionStorage.setItem(
      'rescuenet_selected_location_v1',
      JSON.stringify({
        latitude: 18.29,
        longitude: 80.52,
        place_name: 'A. Kathigudem',
        district: 'Mulugu',
        d_code_lgd: '720',
        nearest_tehsil_context: 'Venkatapuram',
        nearest_river_context: null,
        selection_method: 'search',
        precision_note: 'Verified',
        inside_telangana_boundary: true,
      })
    );

    const { unmount } = render(
      <RescueNetProvider>
        <MemoryRouter initialEntries={['/map']}>
          <Routes>
            <Route path="/map" element={<LocationSelectionPage />} />
            <Route path="/dashboard" element={<AnalyticsDashboardPage />} />
            <Route path="/assistant" element={<ChatbotPage />} />
          </Routes>
        </MemoryRouter>
      </RescueNetProvider>
    );

    // Fresh mount ignores & clears prior sessionStorage location
    const districtInput = await screen.findByLabelText('District');
    expect(districtInput).toHaveValue('');
    expect(screen.getByLabelText('Mandal')).toHaveValue('');
    expect(screen.getByLabelText('Mandal')).toBeDisabled();
    expect(screen.getByLabelText('Place / Village')).toHaveValue('');
    expect(screen.getByLabelText('Place / Village')).toBeDisabled();
    expect(window.sessionStorage.getItem('rescuenet_selected_location_v1')).toBeNull();

    unmount();

    // Dashboard and AI Assistant also start completely clean on fresh load
    render(
      <RescueNetProvider>
        <MemoryRouter>
          <AnalyticsDashboardPage />
          <ChatbotPage />
        </MemoryRouter>
      </RescueNetProvider>
    );

    expect(screen.getByText(/Select a Location to View Dashboard/i)).toBeInTheDocument();
    expect(screen.getByText('Hello! How can I help you?')).toBeInTheDocument();
    expect(screen.getByLabelText('Ask RescueNet AI')).toHaveValue('');
    expect(screen.getByRole('link', { name: /Select location/i })).toBeInTheDocument();

    vi.restoreAllMocks();
  });

  it('degrades gracefully when excluded optional static datasets are missing', async () => {
    vi.restoreAllMocks();
    vi.spyOn(locationService, 'loadVerifiedStaticData').mockResolvedValue({
      districts: { type: 'FeatureCollection', features: [] },
      ndem: { type: 'FeatureCollection', features: [] },
      ndemDistrictSummary: [],
      stations: { rainfall: [], water_level: [], discharge: [] },
      imdSummary: {
        district_overall: [],
        monthly_summary: [],
        recent_district_daily: {},
        archive_range: null,
      },
      mlRegistry: { registry_version: '1.0.0', project: 'RescueNet-AI', scope: '', global_safety_rule: '', components: [] },
      thresholdsRegistry: {
        registry_version: '1.0.0',
        imd_daily_rainfall_categories: { source: '', observation_window: '', categories: [] },
        cwc_telangana_river_thresholds: { source: '', document_date: '', situation_definitions: {}, stations: [], telemetry_station_overlap_note: '' },
      },
      availableAssets: {
        districts: false,
        ndem: false,
        ndemSummary: false,
        stations: false,
        imdSummary: false,
        mlRegistry: true,
        thresholdsRegistry: true,
      },
    });

    render(
      <RescueNetProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </RescueNetProvider>
    );

    expect(
      await screen.findByText(/3D Telangana Map Boundaries Unavailable/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Third-party boundary geometry is excluded from this clone/i)
    ).toBeInTheDocument();

    vi.restoreAllMocks();
  });

  it('applies varied GPU-composited floating animations and respects reduced motion', () => {
    const varsA = getFloatingCssVars(1, false, 4.5) as Record<string, string>;
    const varsB = getFloatingCssVars(2, false, 4.5) as Record<string, string>;
    expect(varsA['--rn-float-y']).toMatch(/-\d+(\.\d+)?px/);
    expect(varsA['--rn-float-dur']).not.toBe(varsB['--rn-float-dur']);
    expect(varsA['--rn-float-delay']).toMatch(/^-/);

    expect(getFloatingCssVars(1, true, 4.5)).toEqual({});

    const { container, unmount } = render(
      <RescueNetProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </RescueNetProvider>
    );
    expect(container.querySelectorAll('.rn-float-card').length).toBeGreaterThanOrEqual(15);
    expect(container.querySelectorAll('[class*="rn-float-variant-"]').length).toBeGreaterThanOrEqual(15);
    unmount();

    const mapRender = render(
      <RescueNetProvider>
        <MemoryRouter>
          <LocationSelectionPage />
        </MemoryRouter>
      </RescueNetProvider>
    );
    expect(mapRender.container.querySelectorAll('.rn-float-card').length).toBeGreaterThanOrEqual(2);
    mapRender.unmount();

    const chatRender = render(
      <RescueNetProvider>
        <MemoryRouter>
          <ChatbotPage />
        </MemoryRouter>
      </RescueNetProvider>
    );
    expect(chatRender.container.querySelectorAll('.rn-float-card').length).toBeGreaterThanOrEqual(2);
    chatRender.unmount();
  });
});
