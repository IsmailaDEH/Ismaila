/** Aiguillage des champs calculés (`result.fields`) vers le bon moteur de rendu. */
import { lazy, Suspense, useMemo } from "react";
import { Spinner } from "../components/ui";
import { useI18n } from "../i18n";
import type { FieldSpec } from "../lib/types";
import { CircuitDiagram } from "./CircuitDiagram";
import { flattenSpins } from "./helpers";
import { PlotlyRaw } from "./PlotlyRaw";
import { SpinCanvas, SpinLegend } from "./SpinCanvas";

const Viewer3D = lazy(() => import("./Viewer3D").then((m) => ({ default: m.Viewer3D })));
export const KINDS_3D = ["points3d", "vectors3d", "trajectories3d", "bloch"];

const COLORS = ["#4f8cff", "#a855f7", "#22d3ee", "#f472b6", "#34d399", "#fbbf24", "#fb7185", "#818cf8"];

function Spins({ d }: { d: any }) {
  const [arr, w, h] = useMemo(() => flattenSpins(d.spins || []), [d]);
  const mag = useMemo(() => arr.reduce((s, v) => s + v, 0) / (arr.length || 1), [arr]);
  return (
    <div className="flex flex-col items-center gap-2">
      <div className={h === 1 ? "w-full" : "w-full max-w-[380px]"}>
        <SpinCanvas spins={arr} width={w} height={h} className="rounded border border-line" />
      </div>
      <div className="flex items-center gap-4">
        <SpinLegend />
        <span className="text-[11px] text-muted font-mono">
          {w}×{h} · m = {mag.toFixed(4)}
        </span>
      </div>
    </div>
  );
}

export function FieldView({ field, height = 380 }: { field: FieldSpec; height?: number }) {
  const { L } = useI18n();
  const d = field.data;
  const title = L(field.title);
  switch (field.kind) {
    case "spins2d":
      return <Spins d={d} />;
    case "wave1d": {
      const data = [
        { type: "scatter", mode: "lines", x: d.x, y: d.V, name: "V(x)", line: { color: "#94a3b8", width: 2.5 } },
        ...(d.psi as number[][]).map((p, n) => {
          const scale = 0.4 * ((d.E[1] ?? d.E[0] * 2) - d.E[0] || 1) / Math.max(...p.map(Math.abs), 1e-12);
          return { type: "scatter", mode: "lines", x: d.x, y: p.map((v) => d.E[n] + scale * v), name: `ψ${n}`, line: { color: COLORS[n % COLORS.length], width: 1.8 } };
        }),
      ];
      return <PlotlyRaw data={data} title={title} x_label="x" y_label="E" height={height} />;
    }
    case "heatmap":
      return (
        <PlotlyRaw
          data={[{ type: "heatmap", x: d.x, y: d.y, z: d.z, colorscale: d.colorscale || "Viridis", colorbar: { title: { text: d.z_label || "" }, thickness: 12 } }]}
          title={title}
          x_label={d.x_label}
          y_label={d.y_label}
          height={height}
          layout={{ yaxis: { scaleanchor: d.y?.length > 2 && d.x?.length > 2 ? "x" : undefined } }}
        />
      );
    case "surface":
      return (
        <PlotlyRaw
          data={[{ type: "surface", x: d.x, y: d.y, z: d.z, colorscale: "Viridis" }]}
          title={title}
          height={height + 40}
          layout={{ scene: { xaxis: { title: { text: d.x_label } }, yaxis: { title: { text: d.y_label } }, zaxis: { title: { text: d.z_label } } } }}
        />
      );
    case "density_matrix": {
      const labels = d.labels || [];
      const mk = (z: number[][], name: string) => ({
        type: "heatmap",
        z,
        x: labels,
        y: labels,
        colorscale: "RdBu",
        zmid: 0,
        zmin: -0.5,
        zmax: 0.5,
        showscale: name === "Im ρ",
        xaxis: name === "Re ρ" ? "x" : "x2",
        yaxis: "y",
        name,
        hovertemplate: `${name}[%{y},%{x}] = %{z:.4f}<extra></extra>`,
      });
      return (
        <PlotlyRaw
          data={[mk(d.re, "Re ρ"), mk(d.im, "Im ρ")]}
          title={`${title} — Re ρ | Im ρ`}
          height={height - 40}
          layout={{
            xaxis: { domain: [0, 0.46], title: { text: "Re ρ" } },
            xaxis2: { domain: [0.54, 1], title: { text: "Im ρ" } },
            yaxis: { autorange: "reversed" },
          }}
        />
      );
    }
    case "circuit":
      return <CircuitDiagram n={d.n_qubits} gates={d.gates || []} />;
    case "points3d":
    case "vectors3d":
    case "trajectories3d":
    case "bloch":
      return (
        <Suspense fallback={<Spinner />}>
          <Viewer3D kind={field.kind} data={d} height={height + 40} />
        </Suspense>
      );
    default:
      return <pre className="text-xs text-muted overflow-auto max-h-60">{JSON.stringify(d).slice(0, 2000)}</pre>;
  }
}
