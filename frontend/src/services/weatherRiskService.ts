import type { WeatherFloodRiskRequest, WeatherFloodRiskResponse } from '../types/api';
import { API_BASE_URL } from './api';

export type WeatherRiskErrorKind = 'network' | 'timeout' | 'invalid_location' | 'unavailable' | 'server_error';

export class WeatherRiskApiError extends Error {
  readonly kind: WeatherRiskErrorKind;
  readonly status?: number;

  constructor(kind: WeatherRiskErrorKind, message: string, status?: number) {
    super(message);
    this.name = 'WeatherRiskApiError';
    this.kind = kind;
    this.status = status;
  }
}

export async function fetchWeatherFloodRisk(
  request: WeatherFloodRiskRequest,
  signal?: AbortSignal,
  timeoutMs = 10000
): Promise<WeatherFloodRiskResponse> {
  if (
    !Number.isFinite(request.latitude) ||
    !Number.isFinite(request.longitude) ||
    request.latitude < -90 ||
    request.latitude > 90 ||
    request.longitude < -180 ||
    request.longitude > 180
  ) {
    throw new WeatherRiskApiError(
      'invalid_location',
      'The selected location does not have valid WGS84 coordinates.'
    );
  }

  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  const handleExternalAbort = () => controller.abort();
  signal?.addEventListener('abort', handleExternalAbort);

  try {
    const res = await fetch(`${API_BASE_URL}/api/risk/weather-assessment`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        latitude: request.latitude,
        longitude: request.longitude,
        district: request.district ?? null,
        mandal: request.mandal ?? null,
        place_name: request.place_name ?? null,
        include_historical_context: request.include_historical_context ?? true,
      }),
      signal: controller.signal,
    });

    if (!res.ok) {
      let detail = '';
      try {
        const errBody = (await res.json()) as { detail?: unknown };
        if (typeof errBody.detail === 'string') {
          detail = errBody.detail;
        }
      } catch {
        // Keep generic message when body is non-JSON
      }

      if (res.status === 400 || res.status === 422) {
        throw new WeatherRiskApiError(
          'invalid_location',
          detail || 'Location coordinates were rejected by the weather risk service.',
          res.status
        );
      }
      if (res.status === 503) {
        throw new WeatherRiskApiError(
          'unavailable',
          detail || 'The weather-based risk assessment service is temporarily unavailable.',
          res.status
        );
      }
      throw new WeatherRiskApiError(
        'server_error',
        detail || `Weather risk service returned HTTP ${res.status}.`,
        res.status
      );
    }

    return (await res.json()) as WeatherFloodRiskResponse;
  } catch (err) {
    if (err instanceof WeatherRiskApiError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === 'AbortError') {
      if (signal?.aborted) {
        throw err;
      }
      throw new WeatherRiskApiError(
        'timeout',
        'The weather risk request timed out. Please retry shortly.'
      );
    }
    throw new WeatherRiskApiError(
      'network',
      'Unable to reach the FastAPI weather risk service. Check that the backend server is running.'
    );
  } finally {
    window.clearTimeout(timer);
    signal?.removeEventListener('abort', handleExternalAbort);
  }
}
