/** État global léger : thème, projet courant, notifications (toasts). */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api } from "./api";
import type { Project } from "./types";

type Theme = "dark" | "light";
interface Toast {
  id: number;
  kind: "ok" | "err" | "info";
  text: string;
}

interface AppCtx {
  theme: Theme;
  setTheme: (t: Theme) => void;
  projects: Project[];
  reloadProjects: () => Promise<void>;
  projectId: number | null;
  setProjectId: (id: number | null) => void;
  project: Project | null;
  toast: (text: string, kind?: Toast["kind"]) => void;
  toasts: Toast[];
  backendOk: boolean | null;
}

const Ctx = createContext<AppCtx | null>(null);

function read<T>(k: string, d: T): T {
  try {
    const v = localStorage.getItem(k);
    return v == null ? d : (JSON.parse(v) as T);
  } catch {
    return d;
  }
}
function write(k: string, v: unknown) {
  try {
    localStorage.setItem(k, JSON.stringify(v));
  } catch {
    /* ignore */
  }
}

export function AppStateProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<Theme>(() => read<Theme>("qn.theme", "dark"));
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectIdState] = useState<number | null>(() => read<number | null>("qn.project", null));
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [backendOk, setBackendOk] = useState<boolean | null>(null);
  const nextId = useRef(1);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  const setTheme = useCallback((t: Theme) => {
    setThemeState(t);
    write("qn.theme", t);
  }, []);
  const setProjectId = useCallback((id: number | null) => {
    setProjectIdState(id);
    write("qn.project", id);
  }, []);

  const toast = useCallback((text: string, kind: Toast["kind"] = "info") => {
    const id = nextId.current++;
    setToasts((ts) => [...ts, { id, kind, text }]);
    setTimeout(() => setToasts((ts) => ts.filter((t) => t.id !== id)), kind === "err" ? 7000 : 3500);
  }, []);

  const reloadProjects = useCallback(async () => {
    try {
      const ps = await api.get<Project[]>("/projects");
      setProjects(ps);
      setBackendOk(true);
      setProjectIdState((cur) => (cur != null && !ps.some((p) => p.id === cur) ? null : cur));
    } catch {
      setBackendOk(false);
    }
  }, []);

  useEffect(() => {
    reloadProjects();
  }, [reloadProjects]);

  const value = useMemo<AppCtx>(
    () => ({
      theme,
      setTheme,
      projects,
      reloadProjects,
      projectId,
      setProjectId,
      project: projects.find((p) => p.id === projectId) ?? null,
      toast,
      toasts,
      backendOk,
    }),
    [theme, setTheme, projects, reloadProjects, projectId, setProjectId, toast, toasts, backendOk],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useApp() {
  const c = useContext(Ctx);
  if (!c) throw new Error("AppStateProvider manquant");
  return c;
}
