/** Coque de l'application : navigation latérale, barre supérieure, sélecteur de projet, toasts. */
import clsx from "clsx";
import {
  Atom,
  Bot,
  Box,
  ChevronsLeft,
  ChevronsRight,
  Code2,
  FileText,
  FolderKanban,
  Gauge,
  Languages,
  LibraryBig,
  Moon,
  Settings,
  Sun,
  TriangleAlert,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useI18n, type CommonKey } from "../i18n";
import { useApp } from "../lib/app-state";
import { IconButton, Select } from "./ui";

const NAV: { to: string; key: CommonKey; icon: ReactNode; hotkey: string }[] = [
  { to: "/", key: "nav.dashboard", icon: <Gauge className="size-[18px]" />, hotkey: "1" },
  { to: "/projects", key: "nav.projects", icon: <FolderKanban className="size-[18px]" />, hotkey: "2" },
  { to: "/simulations", key: "nav.simulations", icon: <Atom className="size-[18px]" />, hotkey: "3" },
  { to: "/lab3d", key: "nav.lab3d", icon: <Box className="size-[18px]" />, hotkey: "4" },
  { to: "/ide", key: "nav.ide", icon: <Code2 className="size-[18px]" />, hotkey: "5" },
  { to: "/assistant", key: "nav.assistant", icon: <Bot className="size-[18px]" />, hotkey: "6" },
  { to: "/research", key: "nav.research", icon: <LibraryBig className="size-[18px]" />, hotkey: "7" },
  { to: "/reports", key: "nav.reports", icon: <FileText className="size-[18px]" />, hotkey: "8" },
];

export function Logo({ compact }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5 min-w-0">
      <img src="/favicon.svg" alt="" className="size-8 shrink-0" />
      {!compact && (
        <div className="leading-tight min-w-0">
          <div className="text-[13px] font-bold tracking-[0.18em] qn-gradient-text">QUANTUM NEXUS</div>
          <div className="text-[10.5px] text-faint truncate">v0.1 · local</div>
        </div>
      )}
    </div>
  );
}

export function Layout() {
  const { t, lang, setLang } = useI18n();
  const { theme, setTheme, projects, projectId, setProjectId, toasts, backendOk } = useApp();
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem("qn.nav.collapsed") === "1";
    } catch {
      return false;
    }
  });
  const nav = useNavigate();
  const loc = useLocation();

  useEffect(() => {
    try {
      localStorage.setItem("qn.nav.collapsed", collapsed ? "1" : "0");
    } catch {
      /* ignore */
    }
  }, [collapsed]);

  // Raccourcis clavier : Alt+1…8 pour naviguer
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!e.altKey || e.ctrlKey || e.metaKey) return;
      const item = NAV.find((n) => n.hotkey === e.key);
      if (item) {
        e.preventDefault();
        nav(item.to);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [nav]);

  const current = NAV.find((n) => (n.to === "/" ? loc.pathname === "/" : loc.pathname.startsWith(n.to)));

  return (
    <div className="h-full flex bg-bg qn-backdrop text-fg">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:m-2 focus:p-2 focus:bg-panel">
        Skip to content
      </a>
      <aside
        className={clsx(
          "shrink-0 flex flex-col border-r border-line bg-elev/80 backdrop-blur transition-[width] duration-200",
          collapsed ? "w-[60px]" : "w-[228px]",
        )}
        aria-label="Navigation"
      >
        <div className={clsx("h-14 flex items-center border-b border-line", collapsed ? "justify-center" : "px-4")}>
          <Logo compact={collapsed} />
        </div>
        <nav className="flex-1 overflow-y-auto py-3 px-2 flex flex-col gap-0.5">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.to === "/"}
              title={`${t(n.key)} (Alt+${n.hotkey})`}
              className={({ isActive }) =>
                clsx(
                  "group relative flex items-center gap-3 h-9 rounded-lg text-[13px] font-medium transition-colors",
                  collapsed ? "justify-center" : "px-3",
                  isActive ? "text-fg bg-[var(--accent-soft)]" : "text-muted hover:text-fg hover:bg-sunken",
                )
              }
            >
              {({ isActive }) => (
                <>
                  {isActive && <span className="absolute left-0 top-2 bottom-2 w-[3px] rounded-r bg-[linear-gradient(var(--accent),var(--accent-2))]" />}
                  <span className={clsx(isActive && "text-accent")}>{n.icon}</span>
                  {!collapsed && <span className="truncate">{t(n.key)}</span>}
                </>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-line p-2 flex flex-col gap-0.5">
          <NavLink
            to="/settings"
            className={({ isActive }) =>
              clsx(
                "flex items-center gap-3 h-9 rounded-lg text-[13px] font-medium",
                collapsed ? "justify-center" : "px-3",
                isActive ? "text-fg bg-[var(--accent-soft)]" : "text-muted hover:text-fg hover:bg-sunken",
              )
            }
          >
            <Settings className="size-[18px]" />
            {!collapsed && t("nav.settings")}
          </NavLink>
          <button
            onClick={() => setCollapsed((c) => !c)}
            className={clsx("flex items-center gap-3 h-9 rounded-lg text-[13px] text-faint hover:text-fg hover:bg-sunken", collapsed ? "justify-center" : "px-3")}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <ChevronsRight className="size-[18px]" /> : <ChevronsLeft className="size-[18px]" />}
          </button>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-14 shrink-0 flex items-center gap-3 px-5 border-b border-line bg-elev/60 backdrop-blur">
          <h1 className="text-sm font-semibold truncate">{current ? t(current.key) : loc.pathname.startsWith("/settings") ? t("nav.settings") : ""}</h1>
          <div className="ml-auto flex items-center gap-2">
            <label className="hidden md:flex items-center gap-2 text-xs text-muted">
              <span>{t("common.project")}</span>
              <Select
                aria-label={t("common.project")}
                className="h-8 w-56 text-xs"
                value={projectId ?? ""}
                onChange={(e) => setProjectId(e.target.value ? Number(e.target.value) : null)}
              >
                <option value="">{t("common.noProject")}</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </Select>
            </label>
            <IconButton label={t("lang.switch")} onClick={() => setLang(lang === "fr" ? "en" : "fr")}>
              <span className="flex items-center gap-1 text-[11px] font-semibold">
                <Languages className="size-4" />
                {lang.toUpperCase()}
              </span>
            </IconButton>
            <IconButton label={theme === "dark" ? t("theme.light") : t("theme.dark")} onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
              {theme === "dark" ? <Sun className="size-4" /> : <Moon className="size-4" />}
            </IconButton>
          </div>
        </header>
        {backendOk === false && (
          <div role="alert" className="flex items-center gap-2 px-5 py-2 text-xs text-warn bg-[color-mix(in_srgb,var(--warn)_10%,transparent)] border-b border-line">
            <TriangleAlert className="size-4" /> {t("common.backendDown")}
          </div>
        )}
        <main id="main" className="flex-1 min-h-0 overflow-auto">
          <Outlet />
        </main>
      </div>

      <div aria-live="polite" className="fixed bottom-4 right-4 z-[60] flex flex-col gap-2 max-w-sm">
        {toasts.map((x) => (
          <div
            key={x.id}
            className={clsx(
              "qn-panel qn-fade-in px-4 py-2.5 text-sm border-l-4",
              x.kind === "ok" && "border-l-[var(--ok)]",
              x.kind === "err" && "border-l-[var(--err)]",
              x.kind === "info" && "border-l-[var(--accent)]",
            )}
          >
            {x.text}
          </div>
        ))}
      </div>
    </div>
  );
}
