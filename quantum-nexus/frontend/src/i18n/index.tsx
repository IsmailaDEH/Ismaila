/**
 * Internationalisation FR/EN.
 * - `t(key)` : chaînes communes de l'interface (ci-dessous) ;
 * - `L(text)` : sélectionne la langue d'un objet bilingue `{fr, en}` venant du backend ;
 * - `useStrings(dict)` : dictionnaire local à une page `{fr:{...}, en:{...}}` (évite un fichier géant).
 */
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import type { I18nText, Lang } from "../lib/types";

const common = {
  fr: {
    "app.tagline": "Laboratoire scientifique numérique",
    "nav.dashboard": "Tableau de bord",
    "nav.projects": "Projets",
    "nav.simulations": "Simulations",
    "nav.lab3d": "Labo 3D",
    "nav.ide": "IDE & notebooks",
    "nav.assistant": "Assistant",
    "nav.research": "Recherche",
    "nav.reports": "Rapports",
    "nav.settings": "Réglages",
    "common.save": "Enregistrer",
    "common.saved": "Enregistré",
    "common.cancel": "Annuler",
    "common.delete": "Supprimer",
    "common.create": "Créer",
    "common.edit": "Modifier",
    "common.close": "Fermer",
    "common.run": "Exécuter",
    "common.running": "Calcul…",
    "common.loading": "Chargement…",
    "common.export": "Exporter",
    "common.import": "Importer",
    "common.search": "Rechercher",
    "common.none": "Aucun",
    "common.all": "Tous",
    "common.project": "Projet",
    "common.noProject": "Aucun projet",
    "common.confirmDelete": "Supprimer définitivement ?",
    "common.error": "Erreur",
    "common.copy": "Copier",
    "common.copied": "Copié",
    "common.version": "Version",
    "common.history": "Historique",
    "common.seed": "Graine",
    "common.params": "Paramètres",
    "common.results": "Résultats",
    "common.validation": "Validation",
    "common.new": "Nouveau",
    "common.open": "Ouvrir",
    "common.backendDown": "Le serveur local ne répond pas. Lancez `make dev` ou `make serve`.",
    "theme.dark": "Thème sombre",
    "theme.light": "Thème clair",
    "lang.switch": "English",
    "pedagogical": "Modèle pédagogique — pas un simulateur certifié",
    "demo": "Données de démonstration",
  },
  en: {
    "app.tagline": "Digital scientific laboratory",
    "nav.dashboard": "Dashboard",
    "nav.projects": "Projects",
    "nav.simulations": "Simulations",
    "nav.lab3d": "3D Lab",
    "nav.ide": "IDE & notebooks",
    "nav.assistant": "Assistant",
    "nav.research": "Research",
    "nav.reports": "Reports",
    "nav.settings": "Settings",
    "common.save": "Save",
    "common.saved": "Saved",
    "common.cancel": "Cancel",
    "common.delete": "Delete",
    "common.create": "Create",
    "common.edit": "Edit",
    "common.close": "Close",
    "common.run": "Run",
    "common.running": "Computing…",
    "common.loading": "Loading…",
    "common.export": "Export",
    "common.import": "Import",
    "common.search": "Search",
    "common.none": "None",
    "common.all": "All",
    "common.project": "Project",
    "common.noProject": "No project",
    "common.confirmDelete": "Delete permanently?",
    "common.error": "Error",
    "common.copy": "Copy",
    "common.copied": "Copied",
    "common.version": "Version",
    "common.history": "History",
    "common.seed": "Seed",
    "common.params": "Parameters",
    "common.results": "Results",
    "common.validation": "Validation",
    "common.new": "New",
    "common.open": "Open",
    "common.backendDown": "The local server is not responding. Run `make dev` or `make serve`.",
    "theme.dark": "Dark theme",
    "theme.light": "Light theme",
    "lang.switch": "Français",
    "pedagogical": "Pedagogical model — not a certified simulator",
    "demo": "Demo data",
  },
} as const;

export type CommonKey = keyof (typeof common)["fr"];

interface I18nCtx {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (k: CommonKey) => string;
  L: (x: I18nText | string | null | undefined) => string;
}

const Ctx = createContext<I18nCtx | null>(null);

function initialLang(): Lang {
  try {
    const s = localStorage.getItem("qn.lang");
    if (s === "fr" || s === "en") return s;
  } catch {
    /* stockage indisponible */
  }
  return navigator.language?.startsWith("fr") ? "fr" : "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initialLang);
  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    try {
      localStorage.setItem("qn.lang", l);
    } catch {
      /* ignore */
    }
    document.documentElement.lang = l;
  }, []);
  const value = useMemo<I18nCtx>(
    () => ({
      lang,
      setLang,
      t: (k) => common[lang][k] ?? k,
      L: (x) => (x == null ? "" : typeof x === "string" ? x : x[lang] || x.en || x.fr || ""),
    }),
    [lang, setLang],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useI18n() {
  const c = useContext(Ctx);
  if (!c) throw new Error("I18nProvider manquant");
  return c;
}

/** Dictionnaire local d'une page : `const s = useStrings(S)` puis `s.title`. */
export function useStrings<T extends Record<string, string>>(dict: { fr: T; en: T }): T {
  const { lang } = useI18n();
  return dict[lang];
}
