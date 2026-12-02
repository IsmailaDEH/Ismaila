/** Utilitaires purs pour les formulaires de paramètres (testés par vitest). */
import type { ParamSpec } from "../../lib/types";

export type ParamValues = Record<string, number | string | boolean>;

export function defaults(params: ParamSpec[]): ParamValues {
  const out: ParamValues = {};
  for (const p of params) out[p.name] = p.default;
  return out;
}

/** Valide/convertit une valeur saisie ; renvoie [valeur, erreur?]. */
export function coerce(p: ParamSpec, raw: unknown): [number | string | boolean, string | null] {
  if (p.kind === "bool") return [raw === true || raw === "true" || raw === "1" || raw === 1, null];
  if (p.kind === "choice") {
    const v = String(raw);
    if (p.choices && !p.choices.includes(v)) return [p.default, `choix invalide`];
    return [v, null];
  }
  if (p.kind === "str") {
    const v = String(raw ?? "");
    return v.length > 300 ? [v.slice(0, 300), "300 car. max"] : [v, null];
  }
  const n = typeof raw === "number" ? raw : Number(String(raw).replace(",", "."));
  if (!Number.isFinite(n)) return [p.default, "nombre invalide"];
  if (p.kind === "int" && !Number.isInteger(n)) return [Math.round(n), "entier attendu"];
  if (p.min != null && n < p.min) return [n, `≥ ${p.min}`];
  if (p.max != null && n > p.max) return [n, `≤ ${p.max}`];
  return [n, null];
}

/** Pas du curseur : explicite, sinon déduit de l'étendue. */
export function sliderStep(p: ParamSpec): number {
  if (p.step) return p.step;
  if (p.kind === "int") return 1;
  if (p.min != null && p.max != null) {
    const span = p.max - p.min;
    const e = Math.floor(Math.log10(span || 1)) - 2;
    return Math.pow(10, e);
  }
  return 0.01;
}

/** Curseur logarithmique : position ∈ [0,1000] ↔ valeur. */
export function toLogPos(p: ParamSpec, v: number): number {
  const lo = Math.log10(Math.max(p.min ?? 1e-6, 1e-12));
  const hi = Math.log10(Math.max(p.max ?? 1, 1e-12));
  return Math.round(((Math.log10(Math.max(v, 1e-12)) - lo) / (hi - lo || 1)) * 1000);
}
export function fromLogPos(p: ParamSpec, pos: number): number {
  const lo = Math.log10(Math.max(p.min ?? 1e-6, 1e-12));
  const hi = Math.log10(Math.max(p.max ?? 1, 1e-12));
  const v = Math.pow(10, lo + (pos / 1000) * (hi - lo));
  return Number(v.toPrecision(4));
}

/** Les paramètres masqués selon le mode (ex. Ising : T_min/T_max/n_T seulement en « scan »). */
export function isRelevant(p: ParamSpec, values: ParamValues): boolean {
  const mode = values["mode"];
  if (mode === "single" && ["T_min", "T_max", "n_T"].includes(p.name)) return false;
  if (mode === "scan" && p.name === "T") return false;
  const pot = values["potential"];
  if (typeof pot === "string") {
    if (p.name === "expr" && pot !== "custom") return false;
    if (p.name === "hbar_omega" && pot !== "harmonic") return false;
  }
  return true;
}

export function randomSeed(): number {
  return Math.floor(Math.random() * 2_147_483_646) + 1;
}
