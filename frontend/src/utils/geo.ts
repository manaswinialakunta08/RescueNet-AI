import type { GeoJSONFeature, GeoJSONFeatureCollection } from '../types/api';

const EARTH_RADIUS_KM = 6371.0;

export function haversineKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_KM * Math.asin(Math.min(1, Math.sqrt(a)));
}

function pointInRing(lon: number, lat: number, ring: number[][]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const xi = ring[i][0];
    const yi = ring[i][1];
    const xj = ring[j][0];
    const yj = ring[j][1];
    const intersect = yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi + 1e-18) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

function pointInPolygon(lon: number, lat: number, rings: number[][][]): boolean {
  if (!rings.length || !pointInRing(lon, lat, rings[0])) return false;
  for (let i = 1; i < rings.length; i++) {
    if (pointInRing(lon, lat, rings[i])) return false;
  }
  return true;
}

export function pointInFeature(lat: number, lon: number, feature: GeoJSONFeature): boolean {
  const geom = feature.geometry;
  if (geom.type === 'Polygon') {
    return pointInPolygon(lon, lat, geom.coordinates as number[][][]);
  }
  if (geom.type === 'MultiPolygon') {
    return (geom.coordinates as number[][][][]).some((poly) => pointInPolygon(lon, lat, poly));
  }
  return false;
}

export function findDistrictForCoordinates(
  lat: number,
  lon: number,
  districts: GeoJSONFeatureCollection
): { district: string; d_code_lgd: string } | null {
  for (const feat of districts.features) {
    if (pointInFeature(lat, lon, feat)) {
      return {
        district: String(feat.properties.district ?? ''),
        d_code_lgd: String(feat.properties.d_code_lgd ?? ''),
      };
    }
  }
  return null;
}

export function computeFeatureCentroid(feature: GeoJSONFeature): [number, number] {
  const ring =
    feature.geometry.type === 'Polygon'
      ? (feature.geometry.coordinates as number[][][])[0]
      : (feature.geometry.coordinates as number[][][][])[0][0];
  if (!ring || !ring.length) return [17.8, 79.1];
  let sumLon = 0;
  let sumLat = 0;
  for (const pt of ring) {
    sumLon += pt[0];
    sumLat += pt[1];
  }
  return [sumLat / ring.length, sumLon / ring.length];
}
