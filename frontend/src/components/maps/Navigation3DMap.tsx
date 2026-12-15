import React, { memo, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Billboard } from '@react-three/drei';
import { useReducedMotion } from 'framer-motion';
import { LocateFixed, Minus, Plus } from 'lucide-react';
import * as THREE from 'three';
import type { GeoJSONFeatureCollection, StationsCatalog } from '../../types/api';
import {
  createHorizonGlowTexture,
  createMistCloudTexture,
  createWatershedTextures,
  evaluateWatershedHeight,
  geoToTerrainUV,
} from './watershedTerrain';

export interface NavigationFocusTarget {
  lat: number;
  lon: number;
  zoom: number;
  pitch?: number;
  bearing?: number;
}

interface Navigation3DMapProps {
  districts?: GeoJSONFeatureCollection | null;
  stations?: StationsCatalog | null;
  focusTarget?: NavigationFocusTarget | null;
  selectedCoords?: { lat: number; lon: number } | null;
  onCurrentLocation?: (lat: number, lon: number) => void;
  contained?: boolean;
}

const TERRAIN_WIDTH = 28;
const TERRAIN_HEIGHT = 24;
const TERRAIN_SEGS = 110;

function hasWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(
      window.WebGLRenderingContext && (canvas.getContext('webgl2') || canvas.getContext('webgl'))
    );
  } catch {
    return false;
  }
}

function selectDistributedVerifiedPins(
  stations: StationsCatalog | null | undefined,
  maxPins = 8
): Array<{ key: string; u: number; v: number }> {
  if (!stations) return [];
  const all = [
    ...stations.water_level.map((w) => ({
      lat: w.latitude,
      lon: w.longitude,
      key: `wl-${w.station}`,
    })),
    ...stations.rainfall.map((r) => ({
      lat: r.latitude,
      lon: r.longitude,
      key: `rf-${r.station}`,
    })),
  ];

  const chosen: Array<{ key: string; u: number; v: number }> = [];
  for (const item of all) {
    if (chosen.length >= maxPins) break;
    const [u, v] = geoToTerrainUV(item.lat, item.lon);
    if (Math.hypot(u, v) < 0.16) continue;
    const tooClose = chosen.some((c) => Math.hypot(c.u - u, c.v - v) < 0.36);
    if (!tooClose) chosen.push({ key: item.key, u, v });
  }
  return chosen;
}

function uvToSceneXYZ(u: number, v: number): [number, number, number] {
  const x = u * (TERRAIN_WIDTH * 0.5);
  const y = v * (TERRAIN_HEIGHT * 0.5);
  const z = evaluateWatershedHeight(u, v);
  return [x, y, z];
}

interface GlowingPinProps {
  x: number;
  y: number;
  z: number;
  phase: number;
  reducedMotion: boolean;
}

const GlowingLocationPin: React.FC<GlowingPinProps> = memo(({ x, y, z, phase, reducedMotion }) => {
  const pulseRingRef = useRef<THREE.Mesh>(null);
  const pinRef = useRef<THREE.Group>(null);

  useFrame(({ clock }) => {
    if (reducedMotion) return;
    const t = clock.getElapsedTime() + phase;
    if (pulseRingRef.current) {
      const cycle = (t * 0.42) % 1;
      const scale = 0.75 + cycle * 0.9;
      pulseRingRef.current.scale.set(scale, scale, 1);
      const mat = pulseRingRef.current.material as THREE.MeshBasicMaterial;
      mat.opacity = (1 - cycle) * 0.6;
    }
    if (pinRef.current) {
      pinRef.current.position.z = 0.36 + Math.sin(t * 1.3) * 0.035;
    }
  });

  return (
    <group position={[x, y, z + 0.03]}>
      <mesh>
        <ringGeometry args={[0.14, 0.18, 24]} />
        <meshBasicMaterial color="#00D9FF" transparent opacity={0.78} side={THREE.DoubleSide} />
      </mesh>
      <mesh>
        <ringGeometry args={[0.25, 0.28, 24]} />
        <meshBasicMaterial color="#38bdf8" transparent opacity={0.38} side={THREE.DoubleSide} />
      </mesh>
      <mesh ref={pulseRingRef}>
        <ringGeometry args={[0.18, 0.24, 24]} />
        <meshBasicMaterial color="#00D9FF" transparent opacity={0.55} side={THREE.DoubleSide} />
      </mesh>

      <group ref={pinRef} position={[0, 0, 0.36]}>
        <Billboard follow>
          <mesh position={[0, -0.02, 0]} rotation={[0, 0, Math.PI]}>
            <coneGeometry args={[0.12, 0.24, 12]} />
            <meshBasicMaterial color="#00D9FF" />
          </mesh>
          <mesh position={[0, 0.09, 0]}>
            <sphereGeometry args={[0.12, 12, 12]} />
            <meshBasicMaterial color="#38bdf8" />
          </mesh>
          <mesh position={[0, 0.09, 0.08]}>
            <circleGeometry args={[0.045, 12]} />
            <meshBasicMaterial color="#F4FAFF" />
          </mesh>
        </Billboard>
      </group>
    </group>
  );
});

GlowingLocationPin.displayName = 'GlowingLocationPin';

interface CentralArrowheadProps {
  targetU: number;
  targetV: number;
  reducedMotion: boolean;
}

const CentralNavigationBeacon: React.FC<CentralArrowheadProps> = memo(
  ({ targetU, targetV, reducedMotion }) => {
    const groupRef = useRef<THREE.Group>(null);
    const pulseRef = useRef<THREE.Mesh>(null);
    const curUV = useRef({ u: targetU, v: targetV });

    const chevronGeo = useMemo(() => {
      const shape = new THREE.Shape();
      shape.moveTo(0, 0.56);
      shape.lineTo(0.36, -0.26);
      shape.lineTo(0, -0.08);
      shape.lineTo(-0.36, -0.26);
      shape.closePath();

      const geo = new THREE.ExtrudeGeometry(shape, {
        depth: 0.14,
        bevelEnabled: true,
        bevelThickness: 0.04,
        bevelSize: 0.03,
        bevelSegments: 2,
      });
      geo.center();
      return geo;
    }, []);

    useEffect(() => () => chevronGeo.dispose(), [chevronGeo]);

    useFrame(({ clock }) => {
      curUV.current.u = THREE.MathUtils.lerp(curUV.current.u, targetU, 0.08);
      curUV.current.v = THREE.MathUtils.lerp(curUV.current.v, targetV, 0.08);
      const [x, y, z] = uvToSceneXYZ(curUV.current.u, curUV.current.v);
      const t = clock.getElapsedTime();

      if (groupRef.current) {
        const hoverOffset = reducedMotion ? 0 : Math.sin(t * 1.5) * 0.045;
        groupRef.current.position.set(x, y, z + 0.08 + hoverOffset);
      }
      if (pulseRef.current && !reducedMotion) {
        const cycle = (t * 0.5) % 1;
        const s = 0.7 + cycle * 1.15;
        pulseRef.current.scale.set(s, s, 1);
        const mat = pulseRef.current.material as THREE.MeshBasicMaterial;
        mat.opacity = (1 - cycle) * 0.65;
      }
    });

    return (
      <group ref={groupRef} position={[0, 0, 0.2]}>
        <mesh>
          <ringGeometry args={[0.24, 0.29, 36]} />
          <meshBasicMaterial color="#00D9FF" transparent opacity={0.92} side={THREE.DoubleSide} />
        </mesh>
        <mesh>
          <ringGeometry args={[0.42, 0.46, 36]} />
          <meshBasicMaterial color="#38bdf8" transparent opacity={0.58} side={THREE.DoubleSide} />
        </mesh>
        <mesh>
          <ringGeometry args={[0.62, 0.65, 36]} />
          <meshBasicMaterial color="#0ea5e9" transparent opacity={0.3} side={THREE.DoubleSide} />
        </mesh>
        <mesh ref={pulseRef}>
          <ringGeometry args={[0.3, 0.4, 36]} />
          <meshBasicMaterial color="#00D9FF" transparent opacity={0.5} side={THREE.DoubleSide} />
        </mesh>

        <Billboard follow>
          <mesh geometry={chevronGeo} position={[0, 0.52, 0]} scale={[1.05, 1.05, 1.05]}>
            <meshStandardMaterial
              color="#00D9FF"
              emissive="#00D9FF"
              emissiveIntensity={1.6}
              roughness={0.2}
              metalness={0.3}
            />
          </mesh>
        </Billboard>
      </group>
    );
  }
);

CentralNavigationBeacon.displayName = 'CentralNavigationBeacon';

interface SceneContentProps {
  pins: Array<{ key: string; u: number; v: number }>;
  targetU: number;
  targetV: number;
  zoomFactor: number;
  yawOffsetRef: React.MutableRefObject<number>;
  compassSvgRef: React.RefObject<SVGSVGElement | null>;
  reducedMotion: boolean;
}

const WatershedSceneContent: React.FC<SceneContentProps> = memo(
  ({ pins, targetU, targetV, zoomFactor, yawOffsetRef, compassSvgRef, reducedMotion }) => {
    const { camera } = useThree();
    const terrainMatRef = useRef<THREE.MeshStandardMaterial>(null);
    const cloudsGroupRef = useRef<THREE.Group>(null);
    const currentTarget = useRef(new THREE.Vector3(0, 0.4, 0));
    const desiredCamPos = useRef(new THREE.Vector3());
    const lastBearingDeg = useRef(999);

    const terrainGeo = useMemo(() => {
      const geo = new THREE.PlaneGeometry(TERRAIN_WIDTH, TERRAIN_HEIGHT, TERRAIN_SEGS, TERRAIN_SEGS);
      const pos = geo.attributes.position as THREE.BufferAttribute;
      for (let i = 0; i < pos.count; i++) {
        const px = pos.getX(i);
        const py = pos.getY(i);
        const u = px / (TERRAIN_WIDTH * 0.5);
        const v = py / (TERRAIN_HEIGHT * 0.5);
        pos.setZ(i, evaluateWatershedHeight(u, v));
      }
      geo.computeVertexNormals();
      return geo;
    }, []);

    const textures = useMemo(() => createWatershedTextures(768), []);
    const cloudTexture = useMemo(() => createMistCloudTexture(), []);
    const horizonTexture = useMemo(() => createHorizonGlowTexture(), []);

    useEffect(() => {
      camera.up.set(0, 0, 1);
    }, [camera]);

    useEffect(() => {
      return () => {
        terrainGeo.dispose();
        textures.colorMap.dispose();
        textures.emissiveMap.dispose();
        cloudTexture.dispose();
        horizonTexture.dispose();
      };
    }, [terrainGeo, textures, cloudTexture, horizonTexture]);

    useFrame(({ clock }) => {
      const t = clock.getElapsedTime();

      if (terrainMatRef.current && !reducedMotion) {
        terrainMatRef.current.emissiveIntensity = 1.45 + Math.sin(t * 1.0) * 0.22;
      }

      if (cloudsGroupRef.current && !reducedMotion) {
        cloudsGroupRef.current.children.forEach((child, idx) => {
          child.position.x += Math.sin(t * 0.14 + idx * 1.7) * 0.0014;
        });
      }

      const [tx, ty] = uvToSceneXYZ(targetU, targetV);
      currentTarget.current.x = THREE.MathUtils.lerp(currentTarget.current.x, tx, 0.05);
      currentTarget.current.y = THREE.MathUtils.lerp(currentTarget.current.y, ty + 0.5, 0.05);

      const idleYaw = reducedMotion ? 0 : Math.sin(t * 0.15) * 0.12;
      const azimuth = yawOffsetRef.current + idleYaw;
      const dist = 11.4 / zoomFactor;
      const camX = currentTarget.current.x + Math.sin(azimuth) * dist * 0.72;
      const camY = currentTarget.current.y - Math.cos(azimuth) * dist * 0.92;
      const camZ = 4.9 / Math.pow(zoomFactor, 0.75) + (reducedMotion ? 0 : Math.sin(t * 0.2) * 0.1);

      desiredCamPos.current.set(camX, camY, camZ);
      camera.position.lerp(desiredCamPos.current, 0.06);
      camera.lookAt(currentTarget.current.x, currentTarget.current.y + 1.4, 0.25);

      // Update compass needle directly via DOM ref (zero React re-renders per frame)
      const deg = THREE.MathUtils.radToDeg(azimuth);
      if (compassSvgRef.current && Math.abs(deg - lastBearingDeg.current) > 0.25) {
        lastBearingDeg.current = deg;
        compassSvgRef.current.style.transform = `rotate(${-deg.toFixed(1)}deg)`;
      }
    });

    const pinPositions = useMemo(
      () =>
        pins.map((p) => {
          const [x, y, z] = uvToSceneXYZ(p.u, p.v);
          return { ...p, x, y, z };
        }),
      [pins]
    );

    return (
      <>
        <color attach="background" args={['#020308']} />
        <fog attach="fog" args={['#030a18', 11.5, 24.5]} />

        <ambientLight intensity={0.45} color="#0c4a6e" />
        <directionalLight position={[-6, 8, 7]} intensity={1.1} color="#38bdf8" />
        <directionalLight position={[7, -4, 4]} intensity={0.55} color="#6366f1" />

        <mesh position={[0, 13.5, 1.5]} rotation={[Math.PI / 2, 0, 0]}>
          <planeGeometry args={[38, 9]} />
          <meshBasicMaterial
            map={horizonTexture}
            transparent
            opacity={0.9}
            depthWrite={false}
            side={THREE.DoubleSide}
          />
        </mesh>

        <mesh geometry={terrainGeo} receiveShadow>
          <meshStandardMaterial
            ref={terrainMatRef}
            map={textures.colorMap}
            emissiveMap={textures.emissiveMap}
            emissive="#00D9FF"
            emissiveIntensity={1.45}
            roughness={0.86}
            metalness={0.14}
          />
        </mesh>

        {pinPositions.map((p, idx) => (
          <GlowingLocationPin
            key={p.key}
            x={p.x}
            y={p.y}
            z={p.z}
            phase={idx * 0.7}
            reducedMotion={reducedMotion}
          />
        ))}

        <CentralNavigationBeacon
          targetU={targetU}
          targetV={targetV}
          reducedMotion={reducedMotion}
        />

        <group ref={cloudsGroupRef}>
          <mesh position={[-7.2, -1.2, 0.95]} rotation={[Math.PI / 3.2, 0, 0]}>
            <planeGeometry args={[6.8, 3.4]} />
            <meshBasicMaterial map={cloudTexture} transparent opacity={0.56} depthWrite={false} />
          </mesh>
          <mesh position={[6.8, 3.8, 1.25]} rotation={[Math.PI / 3.2, 0, 0]}>
            <planeGeometry args={[7.4, 3.8]} />
            <meshBasicMaterial map={cloudTexture} transparent opacity={0.52} depthWrite={false} />
          </mesh>
          <mesh position={[-5.4, -6.4, 1.05]} rotation={[Math.PI / 3.2, 0, 0]}>
            <planeGeometry args={[7.0, 3.3]} />
            <meshBasicMaterial map={cloudTexture} transparent opacity={0.48} depthWrite={false} />
          </mesh>
        </group>
      </>
    );
  }
);

WatershedSceneContent.displayName = 'WatershedSceneContent';

export const Navigation3DMap: React.FC<Navigation3DMapProps> = memo(
  ({
    stations = null,
    focusTarget = null,
    selectedCoords = null,
    onCurrentLocation,
    contained = false,
  }) => {
    const shouldReduceMotion = Boolean(useReducedMotion());
    const [webglOk] = useState(() => hasWebGL());
    const [zoomFactor, setZoomFactor] = useState(1.0);
    const [locating, setLocating] = useState(false);

    const yawOffsetRef = useRef(-0.14);
    const compassSvgRef = useRef<SVGSVGElement | null>(null);
    const dragRef = useRef<{ active: boolean; lastX: number }>({ active: false, lastX: 0 });

    const verifiedPins = useMemo(() => selectDistributedVerifiedPins(stations, 8), [stations]);

    const coordsSource = selectedCoords ?? focusTarget;
    const coordsLat = coordsSource?.lat;
    const coordsLon = coordsSource?.lon;

    const [targetU, targetV] = useMemo<[number, number]>(() => {
      if (coordsLat === undefined || coordsLon === undefined) return [0, 0];
      return geoToTerrainUV(coordsLat, coordsLon);
    }, [coordsLat, coordsLon]);

    const targetZoomProp = focusTarget?.zoom;
    useEffect(() => {
      if (targetZoomProp === undefined) {
        setZoomFactor(1.0);
        return;
      }
      const mappedZoom = THREE.MathUtils.clamp((targetZoomProp - 9.2) * 0.22 + 0.96, 1.0, 1.55);
      setZoomFactor(mappedZoom);
    }, [targetZoomProp]);

    const handleResetCompass = () => {
      yawOffsetRef.current = -0.14;
      setZoomFactor(1.0);
    };

    const handleZoom = (delta: number) => {
      setZoomFactor((prev) => THREE.MathUtils.clamp(prev + delta, 0.78, 1.75));
    };

    const handleLocateCurrentPosition = () => {
      if (typeof navigator === 'undefined' || !navigator.geolocation || locating) return;
      setLocating(true);
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          setLocating(false);
          onCurrentLocation?.(pos.coords.latitude, pos.coords.longitude);
          setZoomFactor(1.28);
        },
        () => {
          setLocating(false);
        },
        { enableHighAccuracy: true, timeout: 8000 }
      );
    };

    return (
      <div
        className={
          contained
            ? 'relative h-full w-full overflow-hidden bg-[#061121]'
            : 'fixed inset-0 z-0 overflow-hidden bg-[#020308]'
        }
        onPointerDown={(e) => {
          dragRef.current = { active: true, lastX: e.clientX };
        }}
        onPointerMove={(e) => {
          if (!dragRef.current.active) return;
          const dx = e.clientX - dragRef.current.lastX;
          dragRef.current.lastX = e.clientX;
          yawOffsetRef.current = THREE.MathUtils.clamp(yawOffsetRef.current - dx * 0.004, -0.95, 0.95);
        }}
        onPointerUp={() => {
          dragRef.current.active = false;
        }}
        onPointerCancel={() => {
          dragRef.current.active = false;
        }}
      >
        {webglOk && (
          <Canvas
            camera={{ position: [-1.4, -10.5, 4.9], up: [0, 0, 1], fov: 44, near: 0.2, far: 60 }}
            dpr={[1, 1.5]}
            gl={{ antialias: true, powerPreference: 'high-performance' }}
            style={{ width: '100%', height: '100%' }}
          >
            <WatershedSceneContent
              pins={verifiedPins}
              targetU={targetU}
              targetV={targetV}
              zoomFactor={zoomFactor}
              yawOffsetRef={yawOffsetRef}
              compassSvgRef={compassSvgRef}
              reducedMotion={shouldReduceMotion}
            />
          </Canvas>
        )}

        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0"
          style={{
            background: contained
              ? 'radial-gradient(ellipse at 50% 35%, rgba(20,184,166,0.06) 0%, rgba(7,20,38,0.18) 65%, rgba(6,17,33,0.72) 100%)'
              : 'radial-gradient(ellipse at 54% 4%, rgba(59,130,246,0.22) 0%, rgba(124,58,237,0.14) 28%, rgba(2,3,8,0.18) 58%, rgba(2,3,8,0.78) 100%)',
          }}
        />

        <button
          type="button"
          onClick={handleResetCompass}
          aria-label="Reset map orientation"
          title="Reset orientation"
          className={
            contained
              ? 'pointer-events-auto absolute left-3 top-3 z-20 flex h-10 w-10 items-center justify-center rounded-xl border border-[#24466E] bg-[#071426]/85 text-[#00D9FF] shadow-md backdrop-blur-md transition hover:border-teal-400/60 hover:bg-[#0B1B32]'
              : 'pointer-events-auto fixed left-5 top-[82px] z-20 flex h-11 w-11 items-center justify-center rounded-full border border-white/25 bg-black/65 text-[#00D9FF] shadow-[0_0_24px_rgba(59,130,246,0.25)] backdrop-blur-md transition hover:border-white/60 hover:bg-black/90 sm:left-7 sm:h-12 sm:w-12'
          }
        >
          <svg
            ref={compassSvgRef}
            width="40"
            height="40"
            viewBox="0 0 44 44"
            fill="none"
            aria-hidden="true"
            style={{ transform: 'rotate(8deg)' }}
          >
            <circle cx="22" cy="22" r="18.5" stroke="rgba(0,217,255,0.38)" strokeWidth="1" />
            <line x1="22" y1="2" x2="22" y2="5.5" stroke="#00D9FF" strokeWidth="1.2" />
            <line x1="22" y1="38.5" x2="22" y2="42" stroke="rgba(0,217,255,0.45)" strokeWidth="1" />
            <line x1="2" y1="22" x2="5.5" y2="22" stroke="rgba(0,217,255,0.45)" strokeWidth="1" />
            <line x1="38.5" y1="22" x2="42" y2="22" stroke="rgba(0,217,255,0.45)" strokeWidth="1" />
            <text x="22" y="12" textAnchor="middle" fill="#F4FAFF" fontSize="7" fontWeight="700">
              N
            </text>
            <path d="M22 14.5L27.5 30L22 26.8L16.5 30L22 14.5Z" fill="#00D9FF" />
          </svg>
        </button>

        <div
          className={
            contained
              ? 'pointer-events-auto absolute right-3 top-3 z-20 flex flex-col overflow-hidden rounded-xl border border-[#24466E] bg-[#071426]/85 shadow-md backdrop-blur-md'
              : 'pointer-events-auto fixed right-5 top-[82px] z-20 flex flex-col overflow-hidden rounded-2xl border border-white/25 bg-black/65 shadow-[0_0_24px_rgba(59,130,246,0.2)] backdrop-blur-md sm:right-7'
          }
        >
          <button
            type="button"
            onClick={() => handleZoom(0.16)}
            aria-label="Zoom in map"
            title="Zoom in"
            className="flex h-10 w-10 items-center justify-center border-b border-white/15 text-white transition hover:bg-white/10 hover:text-[#00D9FF] sm:h-11 sm:w-11"
          >
            <Plus className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => handleZoom(-0.16)}
            aria-label="Zoom out map"
            title="Zoom out"
            className="flex h-10 w-10 items-center justify-center border-b border-white/15 text-white transition hover:bg-white/10 hover:text-[#00D9FF] sm:h-11 sm:w-11"
          >
            <Minus className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={handleLocateCurrentPosition}
            aria-label="Center map on current location"
            title="Current location"
            disabled={locating}
            className="flex h-10 w-10 items-center justify-center text-[#00D9FF] transition hover:bg-white/10 disabled:opacity-50 sm:h-11 sm:w-11"
          >
            <LocateFixed className={`h-4 w-4 ${locating ? 'animate-pulse' : ''}`} />
          </button>
        </div>
      </div>
    );
  }
);

Navigation3DMap.displayName = 'Navigation3DMap';
