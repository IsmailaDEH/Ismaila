/** Fonctions pures de visualisation (testées par vitest). */

/** Décode la chaîne compacte '0101…' envoyée par le flux WebSocket d'Ising en ±1. */
export function decodeSpins(s: string): Int8Array {
  const out = new Int8Array(s.length);
  for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i) === 49 ? 1 : -1;
  return out;
}

/** Aplatit une matrice de spins (lignes) en tableau 1D, renvoie [données, largeur, hauteur]. */
export function flattenSpins(rows: number[][]): [Int8Array, number, number] {
  const h = rows.length;
  const w = h ? rows[0].length : 0;
  const out = new Int8Array(w * h);
  for (let r = 0; r < h; r++) for (let c = 0; c < w; c++) out[r * w + c] = rows[r][c] > 0 ? 1 : -1;
  return [out, w, h];
}

export type RGB = [number, number, number];

/** Interpolation linéaire entre arrêts de couleur (t ∈ [0,1]). */
export function lerpStops(stops: RGB[], t: number): RGB {
  const x = Math.min(1, Math.max(0, Number.isFinite(t) ? t : 0)) * (stops.length - 1);
  const i = Math.min(stops.length - 2, Math.floor(x));
  const f = x - i;
  const a = stops[i];
  const b = stops[i + 1];
  return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f];
}

/** Palette « plasma » simplifiée (sombre → violet → orange → jaune). */
export const PLASMA: RGB[] = [
  [0.05, 0.03, 0.53],
  [0.42, 0.0, 0.66],
  [0.69, 0.17, 0.56],
  [0.88, 0.39, 0.38],
  [0.99, 0.65, 0.21],
  [0.94, 0.98, 0.13],
];
/** Palette divergente bleu ↔ violet pour signes ± (fonctions d'onde, spins). */
export const DIVERGING: RGB[] = [
  [0.31, 0.55, 1.0],
  [0.85, 0.88, 0.95],
  [0.66, 0.33, 0.97],
];

export function minMax(values: ArrayLike<number | null>): [number, number] {
  let lo = Infinity;
  let hi = -Infinity;
  for (let i = 0; i < values.length; i++) {
    const v = values[i];
    if (v == null || !Number.isFinite(v)) continue;
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  if (!Number.isFinite(lo)) return [0, 1];
  if (lo === hi) return [lo - 1, hi + 1];
  return [lo, hi];
}

/** Boîte englobante d'un nuage de points 3D → [centre, rayon]. */
export function bounds3d(points: number[][]): { center: [number, number, number]; radius: number } {
  if (!points.length) return { center: [0, 0, 0], radius: 1 };
  const lo = [Infinity, Infinity, Infinity];
  const hi = [-Infinity, -Infinity, -Infinity];
  for (const p of points) {
    for (let k = 0; k < 3; k++) {
      const v = p[k] ?? 0;
      if (v < lo[k]) lo[k] = v;
      if (v > hi[k]) hi[k] = v;
    }
  }
  const center: [number, number, number] = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2];
  const radius = Math.max(1e-9, Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2);
  return { center, radius };
}

/** Limites globales (fixes) des axes pour une animation de courbes. */
export function animationRange(frames: { traces: { y?: (number | null)[] }[] }[]): [number, number] {
  let lo = Infinity;
  let hi = -Infinity;
  for (const f of frames)
    for (const tr of f.traces || [])
      for (const v of tr.y || []) {
        if (v == null || !Number.isFinite(v)) continue;
        if (v < lo) lo = v;
        if (v > hi) hi = v;
      }
  if (!Number.isFinite(lo)) return [0, 1];
  const pad = (hi - lo) * 0.06 || 1;
  return [lo - pad, hi + pad];
}

/** Garde une fenêtre glissante des n derniers éléments (mutation en place). */
export function pushWindow<T>(arr: T[], v: T, n: number): T[] {
  arr.push(v);
  if (arr.length > n) arr.splice(0, arr.length - n);
  return arr;
}
