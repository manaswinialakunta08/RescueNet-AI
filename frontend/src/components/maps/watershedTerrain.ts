import * as THREE from 'three';

export interface RiverPoint {
  u: number;
  v: number;
}

export interface RiverBranch {
  points: RiverPoint[];
  baseWidth: number;
  endWidth: number;
}

// Verified Telangana geographic bounds used to project real station/selected coordinates onto the 3D landscape
export const TELANGANA_GEO_BOUNDS = {
  minLon: 77.237,
  maxLon: 81.321,
  minLat: 15.836,
  maxLat: 19.917,
};

export function geoToTerrainUV(lat: number, lon: number): [number, number] {
  const normX =
    (lon - TELANGANA_GEO_BOUNDS.minLon) /
    (TELANGANA_GEO_BOUNDS.maxLon - TELANGANA_GEO_BOUNDS.minLon);
  const normY =
    (lat - TELANGANA_GEO_BOUNDS.minLat) /
    (TELANGANA_GEO_BOUNDS.maxLat - TELANGANA_GEO_BOUNDS.minLat);

  const u = THREE.MathUtils.clamp(normX * 1.56 - 0.78, -0.78, 0.78);
  const v = THREE.MathUtils.clamp(normY * 1.56 - 0.78, -0.78, 0.78);
  return [u, v];
}

function hash2(x: number, y: number): number {
  const h = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
  return h - Math.floor(h);
}

function valueNoise(x: number, y: number): number {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  const xf = x - xi;
  const yf = y - yi;
  const u = xf * xf * (3 - 2 * xf);
  const v = yf * yf * (3 - 2 * yf);

  const a = hash2(xi, yi);
  const b = hash2(xi + 1, yi);
  const c = hash2(xi, yi + 1);
  const d = hash2(xi + 1, yi + 1);

  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}

function fbmRidge(x: number, y: number): number {
  let sum = 0;
  let amp = 0.55;
  let freq = 1;
  for (let i = 0; i < 4; i++) {
    const n = valueNoise(x * freq + i * 17.3, y * freq + i * 9.7);
    const ridge = 1 - Math.abs(n * 2 - 1);
    sum += ridge * ridge * amp;
    freq *= 2.15;
    amp *= 0.5;
  }
  return sum;
}

const MAIN_RIVER: RiverBranch = {
  baseWidth: 0.011,
  endWidth: 0.056,
  points: [
    { u: -0.68, v: 0.96 },
    { u: -0.56, v: 0.74 },
    { u: -0.45, v: 0.54 },
    { u: -0.32, v: 0.34 },
    { u: -0.14, v: 0.16 },
    { u: 0.06, v: 0.02 },
    { u: 0.25, v: -0.16 },
    { u: 0.44, v: -0.35 },
    { u: 0.57, v: -0.55 },
    { u: 0.51, v: -0.74 },
    { u: 0.63, v: -0.96 },
  ],
};

const TRIBUTARY_BRANCHES: RiverBranch[] = [
  {
    baseWidth: 0.005,
    endWidth: 0.015,
    points: [
      { u: -0.94, v: -0.52 },
      { u: -0.74, v: -0.36 },
      { u: -0.56, v: -0.18 },
      { u: -0.36, v: -0.02 },
      { u: -0.16, v: 0.07 },
      { u: 0.04, v: 0.02 },
    ],
  },
  {
    baseWidth: 0.004,
    endWidth: 0.011,
    points: [
      { u: -0.84, v: -0.88 },
      { u: -0.66, v: -0.64 },
      { u: -0.55, v: -0.41 },
      { u: -0.46, v: -0.16 },
      { u: -0.36, v: -0.02 },
    ],
  },
  {
    baseWidth: 0.0035,
    endWidth: 0.009,
    points: [
      { u: -0.92, v: 0.28 },
      { u: -0.7, v: 0.22 },
      { u: -0.52, v: 0.29 },
      { u: -0.34, v: 0.34 },
    ],
  },
  {
    baseWidth: 0.0035,
    endWidth: 0.0085,
    points: [
      { u: -0.32, v: -0.94 },
      { u: -0.22, v: -0.66 },
      { u: -0.08, v: -0.44 },
      { u: 0.14, v: -0.26 },
      { u: 0.25, v: -0.16 },
    ],
  },
  {
    baseWidth: 0.003,
    endWidth: 0.0075,
    points: [
      { u: 0.02, v: -0.92 },
      { u: 0.16, v: -0.68 },
      { u: 0.28, v: -0.48 },
      { u: 0.42, v: -0.35 },
    ],
  },
  {
    baseWidth: 0.004,
    endWidth: 0.012,
    points: [
      { u: -0.16, v: 0.94 },
      { u: -0.12, v: 0.66 },
      { u: -0.05, v: 0.42 },
      { u: -0.02, v: 0.22 },
      { u: 0.06, v: 0.02 },
    ],
  },
  {
    baseWidth: 0.004,
    endWidth: 0.011,
    points: [
      { u: 0.48, v: 0.88 },
      { u: 0.38, v: 0.58 },
      { u: 0.26, v: 0.34 },
      { u: 0.14, v: 0.14 },
      { u: 0.06, v: 0.02 },
    ],
  },
  {
    baseWidth: 0.0045,
    endWidth: 0.014,
    points: [
      { u: 0.94, v: 0.36 },
      { u: 0.7, v: 0.22 },
      { u: 0.52, v: 0.08 },
      { u: 0.36, v: -0.06 },
      { u: 0.25, v: -0.16 },
    ],
  },
  {
    baseWidth: 0.0035,
    endWidth: 0.009,
    points: [
      { u: 0.92, v: -0.18 },
      { u: 0.74, v: -0.26 },
      { u: 0.58, v: -0.32 },
      { u: 0.44, v: -0.35 },
    ],
  },
  {
    baseWidth: 0.003,
    endWidth: 0.008,
    points: [
      { u: 0.92, v: -0.64 },
      { u: 0.76, v: -0.62 },
      { u: 0.58, v: -0.56 },
    ],
  },
  {
    baseWidth: 0.0025,
    endWidth: 0.0055,
    points: [
      { u: -0.82, v: 0.64 },
      { u: -0.64, v: 0.58 },
      { u: -0.46, v: 0.54 },
    ],
  },
  {
    baseWidth: 0.0025,
    endWidth: 0.0055,
    points: [
      { u: 0.74, v: 0.66 },
      { u: 0.54, v: 0.46 },
      { u: 0.32, v: 0.34 },
    ],
  },
];

const SUBTLE_NAV_PATHS: RiverPoint[][] = [
  [
    { u: -0.92, v: -0.22 },
    { u: -0.58, v: -0.08 },
    { u: -0.24, v: 0.08 },
    { u: 0.14, v: 0.16 },
    { u: 0.56, v: 0.12 },
    { u: 0.92, v: 0.02 },
  ],
  [
    { u: -0.68, v: -0.92 },
    { u: -0.38, v: -0.54 },
    { u: -0.06, v: -0.24 },
    { u: 0.28, v: -0.08 },
    { u: 0.68, v: 0.22 },
    { u: 0.94, v: 0.54 },
  ],
  [
    { u: -0.38, v: 0.92 },
    { u: -0.24, v: 0.52 },
    { u: -0.08, v: 0.14 },
    { u: 0.18, v: -0.34 },
    { u: 0.34, v: -0.88 },
  ],
  [
    { u: -0.92, v: 0.48 },
    { u: -0.48, v: 0.42 },
    { u: 0.08, v: 0.44 },
    { u: 0.58, v: 0.52 },
  ],
];

function sampleSmoothSpline(points: RiverPoint[], samplesPerSeg = 14): RiverPoint[] {
  const vecs = points.map((p) => new THREE.Vector2(p.u, p.v));
  const out: RiverPoint[] = [];
  const totalSegs = vecs.length - 1;
  for (let i = 0; i < totalSegs; i++) {
    const p0 = vecs[Math.max(0, i - 1)];
    const p1 = vecs[i];
    const p2 = vecs[i + 1];
    const p3 = vecs[Math.min(vecs.length - 1, i + 2)];
    for (let s = 0; s < (i === totalSegs - 1 ? samplesPerSeg + 1 : samplesPerSeg); s++) {
      const t = s / samplesPerSeg;
      const t2 = t * t;
      const t3 = t2 * t;
      const u =
        0.5 *
        (2 * p1.x +
          (-p0.x + p2.x) * t +
          (2 * p0.x - 5 * p1.x + 4 * p2.x - p3.x) * t2 +
          (-p0.x + 3 * p1.x - 3 * p2.x + p3.x) * t3);
      const v =
        0.5 *
        (2 * p1.y +
          (-p0.y + p2.y) * t +
          (2 * p0.y - 5 * p1.y + 4 * p2.y - p3.y) * t2 +
          (-p0.y + 3 * p1.y - 3 * p2.y + p3.y) * t3);

      const jitter = Math.sin(u * 26 + v * 21) * 0.01;
      out.push({ u: u + jitter, v: v - jitter * 0.7 });
    }
  }
  return out;
}

const SAMPLED_MAIN = sampleSmoothSpline(MAIN_RIVER.points, 18);
const SAMPLED_TRIBS = TRIBUTARY_BRANCHES.map((b) => ({
  branch: b,
  pts: sampleSmoothSpline(b.points, 12),
}));

const GRID_RES = 192;
let cachedHeightGrid: Float32Array | null = null;

function smoothstep(edge0: number, edge1: number, x: number): number {
  const t = Math.max(0, Math.min(1, (x - edge0) / (edge1 - edge0)));
  return t * t * (3 - 2 * t);
}

/**
 * Builds and caches a 192x192 height grid in ~12ms using a Canvas2D blurred valley mask
 * (O(1) per pixel instead of O(segments) per pixel).
 */
function ensureHeightGrid(): Float32Array {
  if (cachedHeightGrid) return cachedHeightGrid;

  const maskCanvas = document.createElement('canvas');
  maskCanvas.width = GRID_RES;
  maskCanvas.height = GRID_RES;
  const mCtx = maskCanvas.getContext('2d')!;

  mCtx.fillStyle = '#ffffff';
  mCtx.fillRect(0, 0, GRID_RES, GRID_RES);

  const toGridPx = (pt: RiverPoint): [number, number] => [
    ((pt.u + 1) * 0.5) * (GRID_RES - 1),
    ((1 - pt.v) * 0.5) * (GRID_RES - 1),
  ];

  // Carve valley depression via soft shadow-blurred river strokes
  mCtx.save();
  mCtx.lineCap = 'round';
  mCtx.lineJoin = 'round';
  mCtx.strokeStyle = '#000000';
  mCtx.shadowColor = '#000000';

  mCtx.shadowBlur = 10;
  for (let i = 0; i < SAMPLED_MAIN.length - 1; i++) {
    const t = i / Math.max(1, SAMPLED_MAIN.length - 2);
    const [x1, y1] = toGridPx(SAMPLED_MAIN[i]);
    const [x2, y2] = toGridPx(SAMPLED_MAIN[i + 1]);
    mCtx.lineWidth = (0.045 + t * 0.085) * GRID_RES;
    mCtx.beginPath();
    mCtx.moveTo(x1, y1);
    mCtx.lineTo(x2, y2);
    mCtx.stroke();
  }

  mCtx.shadowBlur = 6;
  for (const { pts } of SAMPLED_TRIBS) {
    mCtx.lineWidth = 0.032 * GRID_RES;
    mCtx.beginPath();
    pts.forEach((p, idx) => {
      const [x, y] = toGridPx(p);
      if (idx === 0) mCtx.moveTo(x, y);
      else mCtx.lineTo(x, y);
    });
    mCtx.stroke();
  }

  const [lx, ly] = toGridPx({ u: -0.78, v: -0.04 });
  mCtx.fillStyle = '#000000';
  mCtx.beginPath();
  mCtx.ellipse(lx, ly, GRID_RES * 0.055, GRID_RES * 0.03, -0.25, 0, Math.PI * 2);
  mCtx.fill();
  mCtx.restore();

  const maskData = mCtx.getImageData(0, 0, GRID_RES, GRID_RES).data;
  const grid = new Float32Array(GRID_RES * GRID_RES);

  for (let py = 0; py < GRID_RES; py++) {
    const v = 1 - (py / (GRID_RES - 1)) * 2;
    for (let px = 0; px < GRID_RES; px++) {
      const u = (px / (GRID_RES - 1)) * 2 - 1;
      const baseNoise = fbmRidge((u + 1.4) * 3.1, (v + 1.1) * 3.1);
      const detailNoise = fbmRidge((u + 5.2) * 7.2, (v + 3.8) * 7.2) * 0.22;
      let h = (baseNoise + detailNoise) * 1.18;

      const valleyMask = maskData[(py * GRID_RES + px) * 4] / 255;
      h *= 0.14 + 0.86 * valleyMask;

      const edgeFade = smoothstep(1.04, 0.78, Math.max(Math.abs(u), Math.abs(v)));
      grid[py * GRID_RES + px] = h * (0.35 + 0.65 * edgeFade);
    }
  }

  cachedHeightGrid = grid;
  return grid;
}

/**
 * O(1) bilinear terrain height lookup at normalized coordinates (u, v) in [-1, 1].
 */
export function evaluateWatershedHeight(u: number, v: number): number {
  const grid = ensureHeightGrid();
  const gx = THREE.MathUtils.clamp(((u + 1) * 0.5) * (GRID_RES - 1), 0, GRID_RES - 1);
  const gy = THREE.MathUtils.clamp(((1 - v) * 0.5) * (GRID_RES - 1), 0, GRID_RES - 1);

  const x0 = Math.floor(gx);
  const y0 = Math.floor(gy);
  const x1 = Math.min(GRID_RES - 1, x0 + 1);
  const y1 = Math.min(GRID_RES - 1, y0 + 1);
  const tx = gx - x0;
  const ty = gy - y0;

  const h00 = grid[y0 * GRID_RES + x0];
  const h10 = grid[y0 * GRID_RES + x1];
  const h01 = grid[y1 * GRID_RES + x0];
  const h11 = grid[y1 * GRID_RES + x1];

  const top = h00 + (h10 - h00) * tx;
  const bot = h01 + (h11 - h01) * tx;
  return top + (bot - top) * ty;
}

export interface WatershedTextures {
  colorMap: THREE.CanvasTexture;
  emissiveMap: THREE.CanvasTexture;
}

/**
 * Generates shaded 3D mountain terrain + glowing cyan rivers in ~15ms total.
 */
export function createWatershedTextures(size = 768): WatershedTextures {
  const grid = ensureHeightGrid();

  // Render shaded mountain relief on compact grid canvas first, then upscale smoothly
  const reliefCanvas = document.createElement('canvas');
  reliefCanvas.width = GRID_RES;
  reliefCanvas.height = GRID_RES;
  const rCtx = reliefCanvas.getContext('2d')!;
  const img = rCtx.createImageData(GRID_RES, GRID_RES);
  const data = img.data;

  for (let py = 0; py < GRID_RES; py++) {
    const v = 1 - (py / (GRID_RES - 1)) * 2;
    for (let px = 0; px < GRID_RES; px++) {
      const u = (px / (GRID_RES - 1)) * 2 - 1;
      const h = grid[py * GRID_RES + px];
      const ridgeTint = Math.min(1, h / 1.15);
      const greenPatch = valueNoise((u + 2.3) * 3.5, (v + 1.9) * 3.5);

      const idx = (py * GRID_RES + px) * 4;
      data[idx] = Math.round(3 + ridgeTint * 8);
      data[idx + 1] = Math.round(11 + ridgeTint * (26 + greenPatch * 18));
      data[idx + 2] = Math.round(24 + ridgeTint * 36);
      data[idx + 3] = 255;
    }
  }
  rCtx.putImageData(img, 0, 0);

  const colorCanvas = document.createElement('canvas');
  colorCanvas.width = size;
  colorCanvas.height = size;
  const cCtx = colorCanvas.getContext('2d')!;
  cCtx.drawImage(reliefCanvas, 0, 0, size, size);

  const emissiveCanvas = document.createElement('canvas');
  emissiveCanvas.width = size;
  emissiveCanvas.height = size;
  const eCtx = emissiveCanvas.getContext('2d')!;
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, size, size);

  const toPx = (pt: RiverPoint): [number, number] => [
    ((pt.u + 1) * 0.5) * size,
    ((1 - pt.v) * 0.5) * size,
  ];

  // Subtle thin navigation routes across hills
  const drawNavPath = (ctx: CanvasRenderingContext2D, alpha: number) => {
    ctx.save();
    ctx.strokeStyle = `rgba(125, 211, 252, ${alpha})`;
    ctx.lineWidth = Math.max(1.2, size * 0.0015);
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    for (const rawPts of SUBTLE_NAV_PATHS) {
      const pts = sampleSmoothSpline(rawPts, 14);
      ctx.beginPath();
      pts.forEach((p, idx) => {
        const [x, y] = toPx(p);
        if (idx === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.stroke();
    }
    ctx.restore();
  };
  drawNavPath(cCtx, 0.36);
  drawNavPath(eCtx, 0.16);

  // Mid-left glowing lake
  const drawLake = (ctx: CanvasRenderingContext2D, glowMul: number) => {
    ctx.save();
    const [lx, ly] = toPx({ u: -0.78, v: -0.04 });
    ctx.shadowColor = '#00D9FF';
    ctx.shadowBlur = size * 0.025 * glowMul;
    ctx.fillStyle = '#00D9FF';
    ctx.beginPath();
    ctx.ellipse(lx, ly, size * 0.032, size * 0.015, -0.25, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#bae6fd';
    ctx.beginPath();
    ctx.ellipse(lx, ly, size * 0.02, size * 0.008, -0.25, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  };
  drawLake(cCtx, 1.0);
  drawLake(eCtx, 1.2);

  // Variable-width glowing river & branching tributaries
  const drawStreamPass = (
    ctx: CanvasRenderingContext2D,
    pts: RiverPoint[],
    baseW: number,
    endW: number,
    strokeColor: string,
    blurPx: number,
    widthScale: number
  ) => {
    ctx.save();
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.strokeStyle = strokeColor;
    ctx.shadowColor = '#00D9FF';
    ctx.shadowBlur = blurPx;

    for (let i = 0; i < pts.length - 1; i++) {
      const t = i / Math.max(1, pts.length - 2);
      const [x1, y1] = toPx(pts[i]);
      const [x2, y2] = toPx(pts[i + 1]);
      ctx.lineWidth = (baseW + (endW - baseW) * t * t) * size * widthScale;
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      ctx.stroke();
    }
    ctx.restore();
  };

  for (const ctx of [cCtx, eCtx]) {
    for (const { branch, pts } of SAMPLED_TRIBS) {
      drawStreamPass(ctx, pts, branch.baseWidth, branch.endWidth, 'rgba(0, 180, 255, 0.45)', size * 0.014, 2.1);
      drawStreamPass(ctx, pts, branch.baseWidth, branch.endWidth, '#00D9FF', size * 0.005, 1.05);
      drawStreamPass(ctx, pts, branch.baseWidth, branch.endWidth, '#a5f3fc', 0, 0.45);
    }

    drawStreamPass(
      ctx,
      SAMPLED_MAIN,
      MAIN_RIVER.baseWidth,
      MAIN_RIVER.endWidth,
      'rgba(0, 175, 255, 0.55)',
      size * 0.028,
      2.35
    );
    drawStreamPass(
      ctx,
      SAMPLED_MAIN,
      MAIN_RIVER.baseWidth,
      MAIN_RIVER.endWidth,
      '#00D9FF',
      size * 0.011,
      1.12
    );
    drawStreamPass(
      ctx,
      SAMPLED_MAIN,
      MAIN_RIVER.baseWidth,
      MAIN_RIVER.endWidth,
      '#e0f2fe',
      0,
      0.48
    );
  }

  const colorMap = new THREE.CanvasTexture(colorCanvas);
  colorMap.colorSpace = THREE.SRGBColorSpace;
  colorMap.anisotropy = 4;
  colorMap.needsUpdate = true;

  const emissiveMap = new THREE.CanvasTexture(emissiveCanvas);
  emissiveMap.colorSpace = THREE.SRGBColorSpace;
  emissiveMap.anisotropy = 4;
  emissiveMap.needsUpdate = true;

  return { colorMap, emissiveMap };
}

export function createMistCloudTexture(): THREE.CanvasTexture {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d')!;

  const puffs = [
    [0.5, 0.54, 0.28, 0.36],
    [0.32, 0.58, 0.22, 0.3],
    [0.68, 0.57, 0.23, 0.3],
    [0.42, 0.44, 0.2, 0.28],
    [0.6, 0.46, 0.19, 0.25],
  ];

  for (const [cx, cy, r, alpha] of puffs) {
    const grad = ctx.createRadialGradient(cx * size, cy * size, 0, cx * size, cy * size, r * size);
    grad.addColorStop(0, `rgba(148, 179, 206, ${alpha})`);
    grad.addColorStop(0.55, `rgba(92, 128, 164, ${alpha * 0.45})`);
    grad.addColorStop(1, 'rgba(7, 20, 38, 0)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, size, size);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export function createHorizonGlowTexture(): THREE.CanvasTexture {
  const w = 512;
  const h = 256;
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d')!;

  const grad = ctx.createRadialGradient(w * 0.52, h * 0.68, 12, w * 0.52, h * 0.68, w * 0.48);
  grad.addColorStop(0, 'rgba(0, 217, 255, 0.42)');
  grad.addColorStop(0.35, 'rgba(59, 130, 246, 0.24)');
  grad.addColorStop(0.7, 'rgba(124, 58, 237, 0.12)');
  grad.addColorStop(1, 'rgba(2, 3, 8, 0)');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}
