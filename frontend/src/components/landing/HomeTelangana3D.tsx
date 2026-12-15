import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Billboard, Text } from '@react-three/drei';
import * as THREE from 'three';
import type { GeoJSONFeatureCollection, NDEMDistrictSummary, StationsCatalog } from '../../types/api';
import { computeFeatureCentroid } from '../../utils/geo';

// Verified bounding center of Telangana across all 33 districts (77.237..81.321E, 15.836..19.917N)
const CENTER_LON = 79.279;
const CENTER_LAT = 17.877;
const SCENE_SCALE = 1.68;

// Distinct luminous cyan/teal/azure shades so all 33 districts read cleanly as one solid glowing surface
const DISTRICT_GLOW_PALETTE = ['#0891b2', '#0284c7', '#0e7490', '#0369a1'];

function toSceneXY(lon: number, lat: number): [number, number] {
  return [(lon - CENTER_LON) * SCENE_SCALE, (lat - CENTER_LAT) * SCENE_SCALE];
}

function hasWebGLSupport(): boolean {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(window.WebGLRenderingContext && (canvas.getContext('webgl2') || canvas.getContext('webgl')));
  } catch {
    return false;
  }
}

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/**
 * Douglas-Peucker ring simplification preserving shared district boundary topology cleanly.
 */
function simplifyRingDP(pts: number[][], eps = 0.002): number[][] {
  if (pts.length <= 3) return pts;

  const dp = (slice: number[][]): number[][] => {
    if (slice.length <= 2) return slice;
    const [ax, ay] = slice[0];
    const [bx, by] = slice[slice.length - 1];
    const dx = bx - ax;
    const dy = by - ay;
    const len2 = dx * dx + dy * dy;

    let maxD = 0;
    let maxIdx = 0;
    for (let i = 1; i < slice.length - 1; i++) {
      const [px, py] = slice[i];
      let d: number;
      if (len2 === 0) {
        d = Math.hypot(px - ax, py - ay);
      } else {
        const t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len2));
        d = Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
      }
      if (d > maxD) {
        maxD = d;
        maxIdx = i;
      }
    }

    if (maxD > eps) {
      const left = dp(slice.slice(0, maxIdx + 1));
      const right = dp(slice.slice(maxIdx));
      return [...left.slice(0, -1), ...right];
    }
    return [slice[0], slice[slice.length - 1]];
  };

  const mid = Math.floor(pts.length / 2);
  const firstHalf = dp(pts.slice(0, mid + 1));
  const secondHalf = dp(pts.slice(mid));
  return [...firstHalf.slice(0, -1), ...secondHalf];
}

/**
 * Normalizes GeoJSON rings to counter-clockwise (CCW) winding so THREE.ExtrudeGeometry
 * always produces outward-facing solid top caps instead of inside-out/culled faces.
 */
function ensureCCW(ring: [number, number][]): [number, number][] {
  let signedArea = 0;
  for (let i = 0; i < ring.length; i++) {
    const [x1, y1] = ring[i];
    const [x2, y2] = ring[(i + 1) % ring.length];
    signedArea += x1 * y2 - x2 * y1;
  }
  return signedArea < 0 ? [...ring].reverse() : ring;
}

function buildRingShape(ring: number[][]): { shape: THREE.Shape; pts: [number, number][] } | null {
  if (!ring || ring.length < 3) return null;
  const simplified = simplifyRingDP(ring, 0.002);
  if (simplified.length < 3) return null;

  const scenePts = ensureCCW(simplified.map(([lon, lat]) => toSceneXY(lon, lat)));
  const shape = new THREE.Shape();
  shape.moveTo(scenePts[0][0], scenePts[0][1]);
  for (let i = 1; i < scenePts.length; i++) {
    shape.lineTo(scenePts[i][0], scenePts[i][1]);
  }
  shape.closePath();
  return { shape, pts: scenePts };
}

/**
 * Creates a bright, glowing holographic cyan-electric-blue surface texture synchronously
 * so frame 0 renders a solid, vividly illuminated Telangana surface with fine grid relief.
 */
function createLuminousSurfaceTexture(): THREE.CanvasTexture | null {
  if (typeof document === 'undefined') return null;
  const size = 512;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;

  const grad = ctx.createRadialGradient(size * 0.5, size * 0.48, 30, size * 0.5, size * 0.5, size * 0.72);
  grad.addColorStop(0, '#67e8f9');
  grad.addColorStop(0.38, '#22d3ee');
  grad.addColorStop(0.75, '#0ea5e9');
  grad.addColorStop(1, '#0284c7');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);

  // Subtle illuminated cartographic grid lines inside the filled Telangana surface
  ctx.strokeStyle = 'rgba(240, 249, 255, 0.28)';
  ctx.lineWidth = 1;
  for (let g = 0; g <= size; g += 32) {
    ctx.beginPath();
    ctx.moveTo(g, 0);
    ctx.lineTo(g, size);
    ctx.stroke();

    ctx.beginPath();
    ctx.moveTo(0, g);
    ctx.lineTo(size, g);
    ctx.stroke();
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.needsUpdate = true;
  return tex;
}

interface DistrictMetadata {
  district: string;
  lgdCode: string;
  areaKm2: number | null;
  centroidLat: number;
  centroidLon: number;
  baseX: number;
  baseY: number;
  labelX: number;
  labelY: number;
  labelZ: number;
  surfaceZ: number;
  orderIndex: number;
  glowHex: string;
}

interface DistrictMeshEntry {
  meta: DistrictMetadata;
  key: string;
  geometry: THREE.ExtrudeGeometry;
  borderGeometry: THREE.BufferGeometry;
}

interface EmergingLabelProps {
  meta: DistrictMetadata;
  isActive: boolean;
  reducedMotion: boolean;
  startTimeRef: React.MutableRefObject<number | null>;
  onHover: (d: string | null) => void;
  onSelect: (d: string, lat: number, lon: number) => void;
}

const EmergingDistrictLabel: React.FC<EmergingLabelProps> = ({
  meta,
  isActive,
  reducedMotion,
  startTimeRef,
  onHover,
  onSelect,
}) => {
  const stemRef = useRef<THREE.Mesh>(null);
  const labelGroupRef = useRef<THREE.Group>(null);
  const [visibleOpacity, setVisibleOpacity] = useState(reducedMotion ? 1 : 0);
  const emergedRef = useRef(reducedMotion);

  const dx = meta.labelX - meta.baseX;
  const dy = meta.labelY - meta.baseY;
  const fullHeight = meta.labelZ - meta.surfaceZ;
  const stemLength = Math.sqrt(dx * dx + dy * dy + fullHeight * fullHeight);
  const stemDir = useMemo(() => new THREE.Vector3(dx, dy, fullHeight).normalize(), [dx, dy, fullHeight]);
  const stemQuat = useMemo(
    () => new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), stemDir),
    [stemDir]
  );

  useFrame(({ clock }) => {
    if (reducedMotion) {
      if (stemRef.current) {
        stemRef.current.scale.set(1, 1, 1);
        stemRef.current.position.set(
          meta.baseX + dx * 0.5,
          meta.baseY + dy * 0.5,
          meta.surfaceZ + fullHeight * 0.5
        );
      }
      if (labelGroupRef.current) {
        labelGroupRef.current.position.set(meta.labelX, meta.labelY, meta.labelZ + 0.08);
      }
      return;
    }

    if (startTimeRef.current === null) {
      startTimeRef.current = clock.getElapsedTime();
    }
    const elapsed = clock.getElapsedTime() - startTimeRef.current;
    const delay = meta.orderIndex * 0.036;
    const raw = Math.min(1, Math.max(0, (elapsed - delay) / 0.55));
    const eased = 1 - (1 - raw) ** 3;

    if (raw > 0.08 && !emergedRef.current && eased > 0.99) {
      emergedRef.current = true;
      setVisibleOpacity(1);
    } else if (!emergedRef.current && Math.abs(eased - visibleOpacity) > 0.08) {
      setVisibleOpacity(eased);
    }

    const floatOffset =
      raw >= 1 ? Math.sin(clock.getElapsedTime() * 1.45 + meta.orderIndex * 0.65) * 0.035 : 0;
    const activeLift = isActive ? 0.16 : 0;
    const curHeight = Math.max(0.02, fullHeight * eased + floatOffset + activeLift);
    const curDx = dx * eased;
    const curDy = dy * eased;

    if (stemRef.current) {
      stemRef.current.position.set(
        meta.baseX + curDx * 0.5,
        meta.baseY + curDy * 0.5,
        meta.surfaceZ + curHeight * 0.5
      );
      stemRef.current.scale.set(isActive ? 1.8 : 1, Math.max(0.02, eased), isActive ? 1.8 : 1);
    }

    if (labelGroupRef.current) {
      labelGroupRef.current.position.set(
        meta.baseX + curDx,
        meta.baseY + curDy,
        meta.surfaceZ + curHeight + 0.08
      );
      const targetScale = isActive ? 1.22 : 1;
      labelGroupRef.current.scale.lerp(new THREE.Vector3(targetScale, targetScale, targetScale), 0.14);
    }
  });

  const baseScale = isActive ? 1.22 : 1;
  const textOpacity = Math.max(0.01, visibleOpacity);

  return (
    <group>
      {/* Glowing anchor dot on the solid filled district surface */}
      <mesh position={[meta.baseX, meta.baseY, meta.surfaceZ + 0.016]}>
        <sphereGeometry args={[isActive ? 0.048 : 0.03, 12, 12]} />
        <meshBasicMaterial color={isActive ? '#ffffff' : '#e0f2fe'} transparent opacity={textOpacity} />
      </mesh>

      {/* Vertical glowing cyan connector rising from the terrain */}
      <mesh
        ref={stemRef}
        quaternion={stemQuat}
        position={[meta.baseX + dx * 0.5, meta.baseY + dy * 0.5, meta.surfaceZ + fullHeight * 0.5]}
      >
        <cylinderGeometry args={[0.007, 0.011, stemLength, 6]} />
        <meshBasicMaterial
          color={isActive ? '#ffffff' : '#a5f3fc'}
          transparent
          opacity={isActive ? 0.96 : 0.72 * textOpacity}
        />
      </mesh>

      {/* Emerging 3D spatial text with extrusion depth & cyan edge glow */}
      <group
        ref={labelGroupRef}
        position={[meta.labelX, meta.labelY, meta.labelZ + 0.08]}
        scale={[baseScale, baseScale, baseScale]}
      >
        <Billboard follow>
          <Text
            position={[0.012, -0.012, -0.028]}
            fontSize={0.142}
            fontWeight={700}
            anchorX="center"
            anchorY="middle"
            color="#075985"
            fillOpacity={0.9 * textOpacity}
          >
            {meta.district}
          </Text>
          <Text
            position={[0.006, -0.006, -0.014]}
            fontSize={0.142}
            fontWeight={700}
            anchorX="center"
            anchorY="middle"
            color="#06b6d4"
            fillOpacity={0.92 * textOpacity}
          >
            {meta.district}
          </Text>
          <Text
            position={[0, 0, 0]}
            fontSize={0.142}
            fontWeight={700}
            anchorX="center"
            anchorY="middle"
            color={isActive ? '#ffffff' : '#f8fafc'}
            fillOpacity={textOpacity}
            outlineWidth={0.02}
            outlineColor={isActive ? '#22d3ee' : '#0c4a6e'}
            outlineOpacity={textOpacity}
            onPointerOver={(e) => {
              e.stopPropagation();
              onHover(meta.district);
            }}
            onPointerOut={() => onHover(null)}
            onClick={(e) => {
              e.stopPropagation();
              onSelect(meta.district, meta.centroidLat, meta.centroidLon);
            }}
          >
            {meta.district}
          </Text>
        </Billboard>
      </group>
    </group>
  );
};

interface CameraRigProps {
  scrollProgress: number;
  pointerRef: React.MutableRefObject<{ x: number; y: number }>;
  isCompactViewport: boolean;
  reducedMotion: boolean;
}

/**
 * Smooth spherical 3D camera choreography driven by scroll progress + pointer movement.
 * Keeps all 33 districts framed inside the viewport while sweeping across varied 3D angles.
 */
const SphericalCameraRig: React.FC<CameraRigProps> = ({
  scrollProgress,
  pointerRef,
  isCompactViewport,
  reducedMotion,
}) => {
  const { camera } = useThree();
  const targetVec = useRef(new THREE.Vector3(0, 0.35, 0));

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    const baseRadius = isCompactViewport ? 11.4 : 8.55;

    if (reducedMotion) {
      camera.position.set(0, baseRadius * 0.72, baseRadius * 0.74);
      camera.lookAt(0, 0.35, 0);
      return;
    }

    // Smooth camera orbit trajectory across scroll (0 -> 1) + subtle ambient breath + pointer parallax
    const scrollAzimuth = -0.32 + Math.sin(scrollProgress * Math.PI * 1.35) * 0.56;
    const idleAzimuth = Math.sin(t * 0.16) * 0.08;
    const pointerAzimuth = pointerRef.current.x * 0.22;
    const azimuth = scrollAzimuth + idleAzimuth + pointerAzimuth;

    // Polar angle from +Y axis (0.68 = higher aerial view, 0.98 = lower heroic perspective)
    const scrollPolar = 0.88 - Math.sin(scrollProgress * Math.PI) * 0.22;
    const pointerPolar = -pointerRef.current.y * 0.1;
    const polar = THREE.MathUtils.clamp(scrollPolar + pointerPolar, 0.58, 1.08);

    const radius = baseRadius - Math.sin(scrollProgress * Math.PI) * 0.55;

    const desiredX = radius * Math.sin(polar) * Math.sin(azimuth);
    const desiredY = radius * Math.cos(polar) + 0.3;
    const desiredZ = radius * Math.sin(polar) * Math.cos(azimuth);

    camera.position.x = THREE.MathUtils.lerp(camera.position.x, desiredX, 0.05);
    camera.position.y = THREE.MathUtils.lerp(camera.position.y, desiredY, 0.05);
    camera.position.z = THREE.MathUtils.lerp(camera.position.z, desiredZ, 0.05);

    // Shift focus gently left during Hero on desktop so Telangana sits prominently beside left copy
    const heroOffsetX = isCompactViewport ? 0 : (1 - Math.min(1, scrollProgress * 3.2)) * -0.85;
    targetVec.current.x = THREE.MathUtils.lerp(targetVec.current.x, heroOffsetX, 0.05);
    targetVec.current.y = 0.35;
    targetVec.current.z = 0;

    camera.lookAt(targetVec.current);
  });

  return null;
};

interface SceneContentProps {
  districts: GeoJSONFeatureCollection;
  stations?: StationsCatalog | null;
  hoveredDistrict: string | null;
  selectedDistrict: string | null;
  scrollProgress: number;
  pointerRef: React.MutableRefObject<{ x: number; y: number }>;
  isCompactViewport: boolean;
  reducedMotion: boolean;
  onHoverDistrict: (d: string | null) => void;
  onSelectDistrict: (d: string, lat: number, lon: number) => void;
  onMetadataReady: (metas: DistrictMetadata[]) => void;
}

const TelanganaTwinScene: React.FC<SceneContentProps> = ({
  districts,
  stations,
  hoveredDistrict,
  selectedDistrict,
  scrollProgress,
  pointerRef,
  isCompactViewport,
  reducedMotion,
  onHoverDistrict,
  onSelectDistrict,
  onMetadataReady,
}) => {
  const startTimeRef = useRef<number | null>(null);
  const surfaceTex = useMemo(() => createLuminousSurfaceTexture(), []);

  useEffect(() => {
    return () => {
      surfaceTex?.dispose();
    };
  }, [surfaceTex]);

  const { meshEntries, districtMetas } = useMemo(() => {
    const rawList = districts.features.map((feat) => {
      const name = String(feat.properties.district ?? '');
      const lgdCode = String(feat.properties.d_code_lgd ?? '');
      const areaRaw = feat.properties.area_km2_approx;
      const areaKm2 = typeof areaRaw === 'number' ? areaRaw : null;
      const [lat, lon] = computeFeatureCentroid(feat);
      const [baseX, baseY] = toSceneXY(lon, lat);
      return { feat, name, lgdCode, areaKm2, lat, lon, baseX, baseY };
    });

    rawList.sort((a, b) => b.lat - a.lat || a.lon - b.lon);

    const placed: Array<{ x: number; y: number; z: number }> = [];
    const metas: DistrictMetadata[] = [];
    const metaByName = new Map<string, DistrictMetadata>();

    rawList.forEach((item, idx) => {
      const surfaceZ = 0.44;
      let tier = 0;
      let lx = item.baseX;
      let ly = item.baseY;
      let lz = 0.76;

      for (let attempt = 0; attempt < 6; attempt++) {
        const candidateZ = 0.76 + tier * 0.28;
        const collides = placed.some(
          (p) => Math.hypot(p.x - lx, p.y - ly) < 0.84 && Math.abs(p.z - candidateZ) < 0.3
        );
        if (!collides) {
          lz = candidateZ;
          break;
        }
        tier += 1;
        const angle = idx * 1.15;
        lx = item.baseX + Math.cos(angle) * 0.13 * Math.min(tier, 2);
        ly = item.baseY + Math.sin(angle) * 0.11 * Math.min(tier, 2);
        lz = 0.76 + tier * 0.28;
      }

      placed.push({ x: lx, y: ly, z: lz });
      const meta: DistrictMetadata = {
        district: item.name,
        lgdCode: item.lgdCode,
        areaKm2: item.areaKm2,
        centroidLat: item.lat,
        centroidLon: item.lon,
        baseX: item.baseX,
        baseY: item.baseY,
        labelX: lx,
        labelY: ly,
        labelZ: lz,
        surfaceZ,
        orderIndex: idx,
        glowHex: DISTRICT_GLOW_PALETTE[idx % DISTRICT_GLOW_PALETTE.length],
      };
      metas.push(meta);
      metaByName.set(item.name, meta);
    });

    const entries: DistrictMeshEntry[] = [];
    rawList.forEach(({ feat, name }) => {
      const meta = metaByName.get(name)!;
      const polys =
        feat.geometry.type === 'Polygon'
          ? [feat.geometry.coordinates as number[][][]]
          : (feat.geometry.coordinates as number[][][][]);

      polys.forEach((poly, pIdx) => {
        const built = buildRingShape(poly[0]);
        if (!built) return;
        const { shape, pts } = built;

        // Extrude CCW-normalized polygon cleanly with slight bevel so neighboring districts form a solid fill
        const geometry = new THREE.ExtrudeGeometry(shape, {
          depth: 0.4,
          bevelEnabled: true,
          bevelThickness: 0.03,
          bevelSize: 0.012,
          bevelSegments: 2,
          curveSegments: 6,
        });

        // Map UV cleanly across Telangana's scene bounding box (-3.5..+3.5) for crisp glowing surface shading
        const pos = geometry.attributes.position;
        const uv = geometry.attributes.uv;
        for (let i = 0; i < pos.count; i++) {
          const x = pos.getX(i);
          const y = pos.getY(i);
          const z = pos.getZ(i);
          const u = THREE.MathUtils.clamp((x + 3.6) / 7.2, 0, 1);
          const v = THREE.MathUtils.clamp((y + 3.6) / 7.2, 0, 1);
          uv.setXY(i, u, v);
          if (z > 0.34) {
            const relief = Math.sin(x * 1.45) * Math.cos(y * 1.5) * 0.045 + Math.sin((x + y) * 2.6) * 0.02;
            pos.setZ(i, z + Math.max(-0.01, relief));
          }
        }
        pos.needsUpdate = true;
        uv.needsUpdate = true;
        geometry.computeVertexNormals();

        const borderPoints: THREE.Vector3[] = pts.map(([bx, by]) => new THREE.Vector3(bx, by, 0.448));
        borderPoints.push(new THREE.Vector3(pts[0][0], pts[0][1], 0.448));

        entries.push({
          meta,
          key: `${name}-${pIdx}`,
          geometry,
          borderGeometry: new THREE.BufferGeometry().setFromPoints(borderPoints),
        });
      });
    });

    return { meshEntries: entries, districtMetas: metas };
  }, [districts]);

  useEffect(() => {
    onMetadataReady(districtMetas);
  }, [districtMetas, onMetadataReady]);

  const waterStations = useMemo(() => {
    if (!stations) return [];
    const pts: Array<{ key: string; x: number; y: number; color: string }> = [];
    for (const s of stations.water_level) {
      const [x, y] = toSceneXY(s.longitude, s.latitude);
      pts.push({ key: `wl-${s.station}`, x, y, color: '#ffffff' });
    }
    for (const d of stations.discharge) {
      const [x, y] = toSceneXY(d.longitude, d.latitude);
      pts.push({ key: `rd-${d.station}`, x, y, color: '#7dd3fc' });
    }
    return pts;
  }, [stations]);

  return (
    <>
      <color attach="background" args={['#020612']} />
      <fog attach="fog" args={['#020612', 14, 30]} />

      <ambientLight intensity={1.15} color="#bae6fd" />
      <hemisphereLight args={['#7dd3fc', '#041224', 0.95]} />
      <directionalLight position={[6, 11, 7]} intensity={1.85} color="#ffffff" />
      <directionalLight position={[-6, 7, -6]} intensity={1.15} color="#22d3ee" />

      {/* Horizontal coordinate grid flush on the XZ plane right beneath Telangana */}
      <gridHelper args={[28, 42, '#0ea5e9', '#091930']} position={[0, -0.02, 0]} />

      <SphericalCameraRig
        scrollProgress={scrollProgress}
        pointerRef={pointerRef}
        isCompactViewport={isCompactViewport}
        reducedMotion={reducedMotion}
      />

      {/* Rotated -90deg around X so Telangana sits flush on XZ plane and extrudes upward along +Y */}
      <group rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
        {meshEntries.map((item) => {
          const active =
            hoveredDistrict?.toLowerCase() === item.meta.district.toLowerCase() ||
            selectedDistrict?.toLowerCase() === item.meta.district.toLowerCase();
          return (
            <group key={item.key}>
              <mesh
                geometry={item.geometry}
                position={[0, 0, active ? 0.08 : 0]}
                onPointerOver={(e) => {
                  e.stopPropagation();
                  onHoverDistrict(item.meta.district);
                }}
                onPointerOut={() => onHoverDistrict(null)}
                onClick={(e) => {
                  e.stopPropagation();
                  onSelectDistrict(item.meta.district, item.meta.centroidLat, item.meta.centroidLon);
                }}
              >
                {/* Solid luminous filled top cap across the full geographical area */}
                <meshStandardMaterial
                  attach="material-0"
                  side={THREE.DoubleSide}
                  map={surfaceTex ?? undefined}
                  emissiveMap={surfaceTex ?? undefined}
                  color={active ? '#e0f2fe' : '#bae6fd'}
                  emissive={active ? '#38bdf8' : item.meta.glowHex}
                  emissiveIntensity={active ? 1.15 : 0.72}
                  roughness={0.38}
                  metalness={0.18}
                />
                {/* Luminous 3D extruded district side cliffs */}
                <meshStandardMaterial
                  attach="material-1"
                  side={THREE.DoubleSide}
                  color={active ? '#67e8f9' : '#0284c7'}
                  emissive={active ? '#22d3ee' : '#0369a1'}
                  emissiveIntensity={active ? 1.0 : 0.65}
                  roughness={0.35}
                  metalness={0.28}
                />
              </mesh>

              {/* Visible bright internal district boundaries across the filled map */}
              <lineLoop geometry={item.borderGeometry} position={[0, 0, active ? 0.086 : 0]}>
                <lineBasicMaterial
                  color={active ? '#ffffff' : '#bae6fd'}
                  transparent
                  opacity={active ? 1 : 0.9}
                />
              </lineLoop>
            </group>
          );
        })}

        {/* Illuminated verified river-monitoring station coordinates */}
        {waterStations.map((ws) => (
          <mesh key={ws.key} position={[ws.x, ws.y, 0.458]}>
            <cylinderGeometry args={[0.024, 0.024, 0.032, 10]} />
            <meshBasicMaterial color={ws.color} transparent opacity={0.95} />
          </mesh>
        ))}

        {/* All 33 Telangana District Names rising vertically from their geographic centroids */}
        {districtMetas.map((meta) => {
          const isActive =
            hoveredDistrict?.toLowerCase() === meta.district.toLowerCase() ||
            selectedDistrict?.toLowerCase() === meta.district.toLowerCase();
          return (
            <EmergingDistrictLabel
              key={meta.district}
              meta={meta}
              isActive={isActive}
              reducedMotion={reducedMotion}
              startTimeRef={startTimeRef}
              onHover={onHoverDistrict}
              onSelect={onSelectDistrict}
            />
          );
        })}
      </group>
    </>
  );
};

interface HomeTelangana3DProps {
  districts: GeoJSONFeatureCollection;
  stations?: StationsCatalog | null;
  ndemSummary?: NDEMDistrictSummary[] | null;
  selectedDistrict?: string | null;
  scrollProgress?: number;
  onSelectDistrict: (district: string, lat: number, lon: number) => void;
}

export const HomeTelangana3D: React.FC<HomeTelangana3DProps> = ({
  districts,
  stations = null,
  ndemSummary = null,
  selectedDistrict = null,
  scrollProgress = 0,
  onSelectDistrict,
}) => {
  const [webglOk] = useState(() => hasWebGLSupport());
  const [reducedMotion] = useState(() => prefersReducedMotion());
  const [hoveredDistrict, setHoveredDistrict] = useState<string | null>(null);
  const [districtMetas, setDistrictMetas] = useState<DistrictMetadata[]>([]);
  const pointerRef = useRef({ x: 0, y: 0 });
  const [isCompactViewport, setIsCompactViewport] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth < 768 : false
  );

  useEffect(() => {
    const onResize = () => setIsCompactViewport(window.innerWidth < 768);
    const onPointerMove = (e: PointerEvent) => {
      pointerRef.current.x = (e.clientX / Math.max(1, window.innerWidth)) * 2 - 1;
      pointerRef.current.y = -((e.clientY / Math.max(1, window.innerHeight)) * 2 - 1);
    };
    window.addEventListener('resize', onResize);
    window.addEventListener('pointermove', onPointerMove, { passive: true });
    return () => {
      window.removeEventListener('resize', onResize);
      window.removeEventListener('pointermove', onPointerMove);
    };
  }, []);

  const hoveredInfo = useMemo(() => {
    const target = hoveredDistrict || selectedDistrict;
    if (!target) return null;
    const meta = districtMetas.find((m) => m.district.toLowerCase() === target.toLowerCase());
    if (!meta) return null;

    const upperTarget = target.toUpperCase();
    const wlCount = stations
      ? stations.water_level.filter((s) => s.district.toUpperCase() === upperTarget).length
      : 0;
    const rfCount = stations
      ? stations.rainfall.filter((s) => s.district.toUpperCase() === upperTarget).length
      : 0;
    const ndemRow = ndemSummary?.find((n) => n.district.toUpperCase() === upperTarget);

    return {
      ...meta,
      wlCount,
      rfCount,
      ndemPolygons: ndemRow?.primary_polygon_count ?? 0,
    };
  }, [hoveredDistrict, selectedDistrict, districtMetas, stations, ndemSummary]);

  if (!webglOk) {
    return (
      <div className="relative flex h-full w-full items-center justify-center bg-[#020612] p-6">
        <svg viewBox="77 15.5 5 5" className="h-[88%] w-full max-w-5xl">
          <defs>
            <linearGradient id="tgGlowFill" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#22d3ee" stopOpacity="0.88" />
              <stop offset="100%" stopColor="#0284c7" stopOpacity="0.94" />
            </linearGradient>
          </defs>
          {districts.features.map((f, i) => {
            const poly =
              f.geometry.type === 'Polygon'
                ? (f.geometry.coordinates as number[][][])[0]
                : (f.geometry.coordinates as number[][][][])[0][0];
            const pts = poly.map(([lon, lat]) => `${lon},${20.5 - lat}`).join(' ');
            const name = String(f.properties.district ?? '');
            const [lat, lon] = computeFeatureCentroid(f);
            return (
              <polygon
                key={i}
                points={pts}
                fill="url(#tgGlowFill)"
                stroke="#bae6fd"
                strokeWidth="0.018"
                className="cursor-pointer transition hover:opacity-80"
                onClick={() => onSelectDistrict(name, lat, lon)}
              />
            );
          })}
        </svg>
      </div>
    );
  }

  return (
    <div className="relative h-full w-full overflow-hidden bg-[#020612]">
      <Canvas
        camera={{
          position: [0, isCompactViewport ? 7.2 : 5.4, isCompactViewport ? 8.6 : 6.6],
          fov: isCompactViewport ? 44 : 40,
        }}
        dpr={[1, 1.5]}
      >
        <TelanganaTwinScene
          districts={districts}
          stations={stations}
          hoveredDistrict={hoveredDistrict}
          selectedDistrict={selectedDistrict}
          scrollProgress={scrollProgress}
          pointerRef={pointerRef}
          isCompactViewport={isCompactViewport}
          reducedMotion={reducedMotion}
          onHoverDistrict={setHoveredDistrict}
          onSelectDistrict={onSelectDistrict}
          onMetadataReady={setDistrictMetas}
        />
      </Canvas>

      {/* Subtle verified GIS telemetry status pill */}
      <div className="pointer-events-none absolute bottom-4 left-4 hidden items-center gap-2.5 rounded-full border border-cyan-400/25 bg-[#030a18]/80 px-3.5 py-1.5 text-[11px] font-medium text-cyan-200/95 backdrop-blur-md sm:flex">
        <span className="h-2 w-2 rounded-full bg-cyan-400 shadow-[0_0_8px_#22d3ee]" />
        <span>
          Telangana Digital Twin · {districts.features.length} Verified Districts
          {stations ? ` · ${stations.water_level.length} River Stations` : ''}
        </span>
      </div>

      {/* Subtle verified tooltip on district hover/focus */}
      {hoveredInfo && (
        <div
          role="status"
          className="pointer-events-none absolute bottom-4 right-4 z-20 max-w-xs rounded-2xl border border-cyan-400/40 bg-[#040c1f]/90 px-4 py-3 text-xs text-slate-100 shadow-[0_0_30px_rgba(34,211,238,0.22)] backdrop-blur-xl"
        >
          <div className="flex items-center justify-between gap-4">
            <span className="text-sm font-bold text-white">{hoveredInfo.district}</span>
            <span className="rounded bg-cyan-500/20 px-1.5 py-0.5 tabular-nums text-[10px] text-cyan-300">
              LGD {hoveredInfo.lgdCode}
            </span>
          </div>
          <div className="mt-1.5 space-y-0.5 text-[11px] text-slate-300">
            <div>
              Coords: {hoveredInfo.centroidLat.toFixed(3)}°N, {hoveredInfo.centroidLon.toFixed(3)}°E
              {hoveredInfo.areaKm2 ? ` · ${hoveredInfo.areaKm2.toFixed(0)} km²` : ''}
            </div>
            <div>
              Stations: {hoveredInfo.wlCount} river · {hoveredInfo.rfCount} rainfall
            </div>
            <div>NDEM Historical Polygons: {hoveredInfo.ndemPolygons}</div>
          </div>
        </div>
      )}
    </div>
  );
};
