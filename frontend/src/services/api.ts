import type { BackendApiStatus } from '../types/api';

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

export interface MissingEndpointContract {
  endpoint: string;
  method: 'GET' | 'POST';
  pythonService: string;
  reason: string;
}

export const EXPECTED_FASTAPI_CONTRACTS: MissingEndpointContract[] = [
  {
    endpoint: '/api/health',
    method: 'GET',
    pythonService: 'No FastAPI HTTP app exists yet in backend/ (only importable backend/ml_services/).',
    reason: 'Live backend health check endpoint is not implemented yet.',
  },
  {
    endpoint: '/api/location/analyze',
    method: 'POST',
    pythonService: 'backend.ml_services.location_summary_service.get_telangana_location_ml_summary (HTTP wrapper missing)',
    reason: 'Orchestrated REST endpoint combining location summary, historical CSV context, and predictions is not exposed over HTTP yet.',
  },
  {
    endpoint: '/api/predict/rainfall',
    method: 'POST',
    pythonService: 'backend.ml_services.rainfall_service.predict_next_hour_rainfall',
    reason: 'FastAPI POST wrapper for RainfallPredictRequest is not exposed over HTTP yet.',
  },
  {
    endpoint: '/api/predict/water-level/006',
    method: 'POST',
    pythonService: 'backend.ml_services.water_level_service.predict_next_hour_water_level_006',
    reason: 'FastAPI POST wrapper for WaterLevel006PredictRequest is not exposed over HTTP yet.',
  },
  {
    endpoint: '/api/predict/water-level/007',
    method: 'POST',
    pythonService: 'backend.ml_services.water_level_service.predict_next_hour_water_level_007',
    reason: 'FastAPI POST wrapper for WaterLevel007PredictRequest is not exposed over HTTP yet.',
  },
  {
    endpoint: '/api/predict/imd',
    method: 'POST',
    pythonService: 'backend.ml_services.imd_service.predict_next_day_imd_rainfall',
    reason: 'FastAPI POST wrapper for IMDNextDayPredictRequest is not exposed over HTTP yet.',
  },
  {
    endpoint: '/api/chat',
    method: 'POST',
    pythonService: 'No chatbot endpoint exists in backend/',
    reason: 'Backend LLM/chat endpoint is not implemented yet; frontend uses deterministic grounded fallback.',
  },
];

export async function fetchWithTimeout(
  url: string,
  options: RequestInit = {},
  timeoutMs = 2200
): Promise<Response> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    window.clearTimeout(timer);
  }
}

export async function checkBackendHealth(): Promise<BackendApiStatus> {
  const checkedAt = new Date().toISOString();
  try {
    const res = await fetchWithTimeout(`${API_BASE_URL}/api/health`, { method: 'GET' }, 3500);
    if (!res.ok) {
      return {
        baseUrl: API_BASE_URL,
        backendReachable: false,
        checkedAt,
        availableEndpoints: [],
        missingEndpoints: EXPECTED_FASTAPI_CONTRACTS.map((c) => `${c.method} ${c.endpoint}`),
        note: `FastAPI server returned HTTP ${res.status}. Verified GIS/archived datasets remain available; live prediction endpoints unavailable.`,
      };
    }
    return {
      baseUrl: API_BASE_URL,
      backendReachable: true,
      checkedAt,
      availableEndpoints: ['/api/health'],
      missingEndpoints: [],
      note: 'Connected to FastAPI backend.',
    };
  } catch {
    return {
      baseUrl: API_BASE_URL,
      backendReachable: false,
      checkedAt,
      availableEndpoints: [],
      missingEndpoints: EXPECTED_FASTAPI_CONTRACTS.map((c) => `${c.method} ${c.endpoint}`),
      note:
        'FastAPI HTTP server is not running/implemented yet (`backend/ml_services/` exposes Python modules only). Using verified static GIS & archived datasets; live ML endpoints shown as Unavailable.',
    };
  }
}
