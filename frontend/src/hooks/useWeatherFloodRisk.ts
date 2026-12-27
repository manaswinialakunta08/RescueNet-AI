import { useCallback, useEffect, useRef, useState } from 'react';
import {
  WeatherRiskApiError,
  fetchWeatherFloodRisk,
} from '../services/weatherRiskService';
import type { WeatherFloodRiskResponse } from '../types/api';

export interface WeatherRiskTarget {
  latitude: number;
  longitude: number;
  district?: string | null;
  mandal?: string | null;
  place_name?: string | null;
}

export interface UseWeatherFloodRiskResult {
  assessment: WeatherFloodRiskResponse | null;
  loading: boolean;
  error: string | null;
  errorKind: string | null;
  retry: () => void;
}

/**
 * Shared React hook calling POST /api/risk/weather-assessment cleanly under StrictMode.
 * Deduplicates completed requests per location, cancels stale in-flight fetches, and
 * clears error/loading state across every success, abort, and failure path.
 */
export function useWeatherFloodRisk(
  target: WeatherRiskTarget | null
): UseWeatherFloodRiskResult {
  const [assessment, setAssessment] = useState<WeatherFloodRiskResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errorKind, setErrorKind] = useState<string | null>(null);

  const lastCompletedKeyRef = useRef<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const latitude = target?.latitude ?? null;
  const longitude = target?.longitude ?? null;
  const district = target?.district ?? null;
  const mandal = target?.mandal ?? null;
  const placeName = target?.place_name ?? null;

  const executeFetch = useCallback(
    async (force = false) => {
      if (latitude === null || longitude === null) {
        abortRef.current?.abort();
        abortRef.current = null;
        lastCompletedKeyRef.current = null;
        setAssessment(null);
        setLoading(false);
        setError(null);
        setErrorKind(null);
        return;
      }

      const reqKey = [
        latitude.toFixed(4),
        longitude.toFixed(4),
        district ?? '',
        mandal ?? '',
        placeName ?? '',
      ].join('|');

      if (!force && lastCompletedKeyRef.current === reqKey) {
        return;
      }

      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setLoading(true);
      setError(null);
      setErrorKind(null);

      try {
        const res = await fetchWeatherFloodRisk(
          {
            latitude,
            longitude,
            district,
            mandal,
            place_name: placeName,
          },
          controller.signal
        );
        if (!controller.signal.aborted && abortRef.current === controller) {
          lastCompletedKeyRef.current = reqKey;
          setAssessment(res);
        }
      } catch (err) {
        if (err instanceof Error && err.name === 'AbortError' && controller.signal.aborted) {
          return;
        }
        if (abortRef.current !== controller) {
          return;
        }
        lastCompletedKeyRef.current = null;
        setAssessment(null);
        if (err instanceof WeatherRiskApiError) {
          setErrorKind(err.kind);
          setError(err.message);
        } else {
          setErrorKind('network');
          setError('Unable to load weather-based flood risk assessment.');
        }
      } finally {
        if (abortRef.current === controller) {
          setLoading(false);
        }
      }
    },
    [latitude, longitude, district, mandal, placeName]
  );

  useEffect(() => {
    void executeFetch(false);
    return () => {
      abortRef.current?.abort();
    };
  }, [executeFetch]);

  const retry = useCallback(() => {
    void executeFetch(true);
  }, [executeFetch]);

  return { assessment, loading, error, errorKind, retry };
}
