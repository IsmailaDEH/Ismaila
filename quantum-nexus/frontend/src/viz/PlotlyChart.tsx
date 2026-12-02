/**
 * Graphique Plotly piloté par le contrat `PlotSpec` du backend.
 * Thème-aware (sombre/clair), export PNG intégré (barre d'outils), redimensionnement automatique.
 */
import { useEffect, useRef } from "react";
import PlotlyImport from "plotly.js-dist-min";
// API utilisée (react/purge/Plots.resize/toImage) stable ; typage volontairement lâche
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const Plotly: any = PlotlyImport;
import { useApp } from "../lib/app-state";
import { useI18n } from "../i18n";
import type { PlotSpec } from "../lib/types";

const PALETTE = ["#4f8cff", "#a855f7", "#22d3ee", "#f472b6", "#34d399", "#fbbf24", "#fb7185", "#818cf8", "#2dd4bf", "#f97316"];

function cssVar(name: string) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

export function plotTraces(spec: PlotSpec) {
  return spec.traces.map((tr, i) => {
    const color = tr.color || PALETTE[i % PALETTE.length];
    if (tr.type === "heatmap") {
      return { type: "heatmap", x: tr.x, y: tr.y, z: tr.z, colorscale: "Viridis", name: tr.name };
    }
    if (tr.type === "bar") {
      return { type: "bar", x: tr.x, y: tr.y, name: tr.name, marker: { color, opacity: 0.85 } };
    }
    const mode = tr.mode || "lines";
    return {
      type: "scattergl" in Plotly && (tr.x?.length ?? 0) > 3000 ? "scattergl" : "scatter",
      mode,
      x: tr.x,
      y: tr.y,
      name: tr.name,
      line: { color, width: tr.width || 2, dash: tr.dash ? (typeof tr.dash === "string" ? tr.dash : "dash") : "solid", shape: "linear" },
      marker: { color, size: 6 },
      error_y: tr.error_y ? { type: "data", array: tr.error_y, visible: true, color, thickness: 1.2, width: 3 } : undefined,
    };
  });
}

export function PlotlyChart({ spec, height = 320, className }: { spec: PlotSpec; height?: number; className?: string }) {
  const el = useRef<HTMLDivElement>(null);
  const { theme } = useApp();
  const { L } = useI18n();

  useEffect(() => {
    const node = el.current;
    if (!node) return;
    const fg = cssVar("--text") || "#e6eaf5";
    const muted = cssVar("--text-muted") || "#94a0bd";
    const grid = cssVar("--grid") || "rgba(148,160,189,.1)";
    const line = cssVar("--border-strong") || "#2a3550";
    const axis = (title: string, log: boolean) => ({
      title: { text: title, font: { size: 12, color: muted } },
      type: log ? "log" : "linear",
      gridcolor: grid,
      zerolinecolor: line,
      linecolor: line,
      tickfont: { size: 11, color: muted },
      exponentformat: "power",
      automargin: true,
    });
    const layout = {
      title: { text: L(spec.title), font: { size: 13, color: fg }, x: 0.02, xanchor: "left" },
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: { family: "Inter Variable, system-ui, sans-serif", color: fg },
      margin: { l: 56, r: 16, t: 40, b: 48 },
      xaxis: {
        ...axis(spec.x_label, spec.log_x),
        // abscisses textuelles (ex. « 00 », « 11 ») : axe catégoriel, sinon Plotly les lit comme des nombres
        ...(!spec.log_x && typeof spec.traces[0]?.x?.[0] === "string" ? { type: "category" } : {}),
      },
      yaxis: axis(spec.y_label, spec.log_y),
      legend: { orientation: "h", y: -0.22, font: { size: 11, color: muted } },
      hovermode: "closest",
      height,
      autosize: true,
    };
    const config = {
      displaylogo: false,
      responsive: true,
      modeBarButtonsToRemove: ["lasso2d", "select2d"],
      toImageButtonOptions: { format: "png", filename: `${spec.id}`, scale: 2 },
    };
    Plotly.react(node, plotTraces(spec), layout, config);
    const ro = new ResizeObserver(() => {
      // le nœud peut être masqué/démonté entre deux observations : on ignore alors le redimensionnement
      if (!node.isConnected || !node.offsetParent) return;
      Promise.resolve(Plotly.Plots.resize(node)).catch(() => undefined);
    });
    ro.observe(node);
    return () => ro.disconnect();
  }, [spec, theme, height, L]);

  useEffect(() => {
    const node = el.current;
    return () => {
      if (node) Plotly.purge(node);
    };
  }, []);

  return <div ref={el} className={className} style={{ width: "100%", minHeight: height }} data-testid={`plot-${spec.id}`} />;
}

export { Plotly };
