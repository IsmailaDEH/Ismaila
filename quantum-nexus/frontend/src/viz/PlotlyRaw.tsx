/** Plotly générique (heatmap, surface, barres 3D…) avec mise en page thématisée. */
import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";
import { Plotly } from "./PlotlyChart";
import { useApp } from "../lib/app-state";

export function themeLayout(extra: Record<string, any> = {}) {
  const css = (n: string, d: string) => getComputedStyle(document.documentElement).getPropertyValue(n).trim() || d;
  const fg = css("--text", "#e6eaf5");
  const muted = css("--text-muted", "#94a0bd");
  const grid = css("--grid", "rgba(148,160,189,.1)");
  const line = css("--border-strong", "#2a3550");
  const ax = (title?: string) => ({
    title: { text: title || "", font: { size: 12, color: muted } },
    gridcolor: grid,
    zerolinecolor: line,
    linecolor: line,
    tickfont: { size: 11, color: muted },
    automargin: true,
  });
  return {
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { family: "Inter Variable, system-ui, sans-serif", color: fg, size: 12 },
    margin: { l: 56, r: 16, t: 36, b: 48 },
    legend: { orientation: "h", y: -0.2, font: { size: 11, color: muted } },
    ...extra.layout,
    xaxis: { ...ax(extra.x_label), ...(extra.layout?.xaxis || {}) },
    yaxis: { ...ax(extra.y_label), ...(extra.layout?.yaxis || {}) },
    ...(extra.layout?.xaxis2 ? { xaxis2: { ...ax(), ...extra.layout.xaxis2 } } : {}),
    title: extra.title ? { text: extra.title, font: { size: 13, color: fg }, x: 0.02, xanchor: "left" } : undefined,
  };
}

export interface PlotlyRawHandle {
  node: () => HTMLDivElement | null;
}

export const PlotlyRaw = forwardRef<
  PlotlyRawHandle,
  { data: any[]; layout?: Record<string, any>; height?: number; title?: string; x_label?: string; y_label?: string; testId?: string }
>(function PlotlyRaw({ data, layout, height = 340, title, x_label, y_label, testId }, ref) {
  const el = useRef<HTMLDivElement>(null);
  const { theme } = useApp();
  useImperativeHandle(ref, () => ({ node: () => el.current }));
  useEffect(() => {
    const node = el.current;
    if (!node) return;
    const lay = { ...themeLayout({ title, x_label, y_label, layout }), height, autosize: true };
    Plotly.react(node, data, lay, { displaylogo: false, responsive: true, toImageButtonOptions: { format: "png", scale: 2 } });
    const ro = new ResizeObserver(() => {
      // le nœud peut être masqué/démonté entre deux observations : on ignore alors le redimensionnement
      if (!node.isConnected || !node.offsetParent) return;
      Promise.resolve(Plotly.Plots.resize(node)).catch(() => undefined);
    });
    ro.observe(node);
    return () => ro.disconnect();
  }, [data, layout, height, title, x_label, y_label, theme]);
  useEffect(() => {
    const node = el.current;
    return () => {
      if (node) Plotly.purge(node);
    };
  }, []);
  return <div ref={el} style={{ width: "100%", minHeight: height }} data-testid={testId} />;
});
