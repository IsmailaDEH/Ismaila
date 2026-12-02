/** Catalogue des simulations (mis en cache pour la session). */
import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import type { I18nText, SimMeta } from "../../lib/types";

let cache: Promise<SimMeta[]> | null = null;

export function loadCatalog(): Promise<SimMeta[]> {
  if (!cache) cache = api.get<SimMeta[]>("/simulations").catch((e) => {
    cache = null;
    throw e;
  });
  return cache;
}

export function useCatalog() {
  const [sims, setSims] = useState<SimMeta[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    loadCatalog()
      .then((s) => alive && setSims(s))
      .catch((e) => alive && setError(String(e.message || e)));
    return () => {
      alive = false;
    };
  }, []);
  return { sims, error };
}

export const DOMAINS: { id: SimMeta["domain"]; label: I18nText; color: string }[] = [
  { id: "quantum", label: { fr: "Physique quantique", en: "Quantum physics" }, color: "#a855f7" },
  { id: "statistical", label: { fr: "Physique statistique", en: "Statistical physics" }, color: "#4f8cff" },
  { id: "classical", label: { fr: "Physique classique", en: "Classical physics" }, color: "#22d3ee" },
  { id: "engineering", label: { fr: "Ingénierie", en: "Engineering" }, color: "#34d399" },
];
