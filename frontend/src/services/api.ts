import type { BackendApiStatus } from '../types/api';

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

export interface BackendContractSpec {
  endpoint: string;
  method: 'GET' | 'POST';
  httpImplemented: boolean;
  pythonService: string;
  reason: string;
}

export const EXPECTED_FASTAPI_CONTRACTS: BackendContractSpec[] = [
  {
    endpoint: '/api/health',
    method: 'GET',
    httpImplemented: true,
    pythonService: 'backend.main.health_check',
    reason: 'Live FastAPI health and artifact readiness check.',
  },
  {
    endpoint: '/api/location/analyze',
    method: 'POST',
    httpImplemented: true,
    pythonService: 'backend.ml_services.location_summary_service.get_telangana_location_ml_summary',
    reason: 'Returns verified district lookup, nearest stations, NDEM polygons, IMD rainfall context, and official thresholds.',
  },
  {
    endpoint: '/api/predict/rainfall',
    method: 'POST',
    httpImplemented: false,
    pythonService: 'backend.ml_services.rainfall_service.predict_next_hour_rainfall',
    reason: 'Python service exists in backend/ml_services/ but is not yet exposed as a FastAPI HTTP route.',
  },
  {
    endpoint: '/api/predict/water-level/006',
    method: 'POST',
    httpImplemented: false,
    pythonService: 'backend.ml_services.water_level_service.predict_next_hour_water_level_006',
    reason: 'Python service exists in backend/ml_services/ but is not yet exposed as a FastAPI HTTP route.',
  },
  {
    endpoint: '/api/predict/water-level/007',
    method: 'POST',
    httpImplemented: false,
    pythonService: 'backend.ml_services.water_level_service.predict_next_hour_water_level_007',
    reason: 'Python service exists in backend/ml_services/ but is not yet exposed as a FastAPI HTTP route.',
  },
  {
    endpoint: '/api/predict/imd',
    method: 'POST',
    httpImplemented: false,
    pythonService: 'backend.ml_services.imd_service.predict_next_day_imd_rainfall',
    reason: 'Python service exists in backend/ml_services/ but is not yet exposed as a FastAPI HTTP route.',
  },
  {
    endpoint: '/api/chat',
    method: 'POST',
    httpImplemented: false,
    pythonService: 'No chatbot endpoint exists in backend/',
    reason: 'Backend LLM chat endpoint is not implemented yet; frontend uses deterministic grounded local reference mode.',
  },
];

const IMPLEMENTED_ENDPOINTS = EXPECTED_FASTAPI_CONTRACTS.filter((c) => c.httpImplemented).map(
  (c) => `${c.method} ${c.endpoint}`
);
const UNIMPLEMENTED_ENDPOINTS = EXPECTED_FASTAPI_CONTRACTS.filter((c) => !c.httpImplemented).map(
  (c) => `${c.method} ${c.endpoint}`
);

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
        note: `FastAPI server returned HTTP ${res.status}. Verified static GIS & archived datasets remain available; live endpoints unavailable.`,
      };
    }
    return {
      baseUrl: API_BASE_URL,
      backendReachable: true,
      checkedAt,
      availableEndpoints: IMPLEMENTED_ENDPOINTS,
      missingEndpoints: UNIMPLEMENTED_ENDPOINTS,
      note: 'Connected to FastAPI backend (/api/health & /api/location/analyze live; /api/predict/* & /api/chat pending HTTP exposure).',
    };
  } catch {
    return {
      baseUrl: API_BASE_URL,
      backendReachable: false,
      checkedAt,
      availableEndpoints: [],
      missingEndpoints: EXPECTED_FASTAPI_CONTRACTS.map((c) => `${c.method} ${c.endpoint}`),
      note: 'FastAPI HTTP server is offline or unreachable. Displaying verified static GIS & archived datasets; live endpoints shown as Unavailable.',
    };
  }
}
