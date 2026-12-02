/** Lecteur d'animations calculées (courbes, champ 2D, particules) : lecture/pause, curseur d'image, vitesse. */
import { Pause, Play, SkipBack } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { IconButton, Select } from "../components/ui";
import { useApp } from "../lib/app-state";
import { animationRange, lerpStops, minMax, PLASMA } from "./helpers";
import { Plotly } from "./PlotlyChart";
import { themeLayout } from "./PlotlyRaw";

type Anim = { kind: string; dt?: number; frames: any[]; [k: string]: any };
const COLORS = ["#4f8cff", "#a855f7", "#94a3b8", "#22d3ee", "#f472b6", "#34d399"];

function LinesFrame({ anim, i }: { anim: Anim; i: number }) {
  const el = useRef<HTMLDivElement>(null);
  const { theme } = useApp();
  const yr = useMemo(() => animationRange(anim.frames), [anim]);
  const xr = useMemo(() => {
    const xs = anim.frames[0]?.traces?.[0]?.x || [0, 1];
    return minMax(xs);
  }, [anim]);
  useEffect(() => {
    const node = el.current;
    if (!node) return;
    const f = anim.frames[i];
    const data = (f.traces || []).map((tr: any, k: number) => ({
      type: "scatter",
      mode: "lines",
      x: tr.x,
      y: tr.y,
      name: tr.name,
      line: { color: COLORS[k % COLORS.length], width: k === 0 ? 2.4 : 1.6, dash: /V|pot/i.test(tr.name || "") ? "dot" : "solid" },
    }));
    const lay = themeLayout({ x_label: anim.x_label, y_label: anim.y_label });
    Plotly.react(
      node,
      data,
      { ...lay, height: 320, xaxis: { ...lay.xaxis, range: xr, autorange: false }, yaxis: { ...lay.yaxis, range: yr, autorange: false }, transition: { duration: 0 } },
      { displaylogo: false, responsive: true },
    );
  }, [anim, i, yr, xr, theme]);
  useEffect(() => {
    const node = el.current;
    return () => {
      if (node) Plotly.purge(node);
    };
  }, []);
  return <div ref={el} style={{ width: "100%", height: 320 }} />;
}

function HeatFrame({ anim, i }: { anim: Anim; i: number }) {
  const c = useRef<HTMLCanvasElement>(null);
  const [lo, hi] = useMemo(() => {
    let a = Infinity;
    let b = -Infinity;
    for (const f of anim.frames) {
      const [x, y] = minMax((f.z as number[][]).flat());
      a = Math.min(a, x);
      b = Math.max(b, y);
    }
    return [a, b];
  }, [anim]);
  useEffect(() => {
    const cv = c.current;
    const z: number[][] = anim.frames[i]?.z;
    if (!cv || !z) return;
    const h = z.length;
    const w = z[0].length;
    cv.width = w;
    cv.height = h;
    const ctx = cv.getContext("2d")!;
    const img = ctx.createImageData(w, h);
    for (let r = 0; r < h; r++)
      for (let k = 0; k < w; k++) {
        const col = lerpStops(PLASMA, (z[h - 1 - r][k] - lo) / (hi - lo || 1));
        const p = 4 * (r * w + k);
        img.data[p] = col[0] * 255;
        img.data[p + 1] = col[1] * 255;
        img.data[p + 2] = col[2] * 255;
        img.data[p + 3] = 255;
      }
    ctx.putImageData(img, 0, 0);
  }, [anim, i, lo, hi]);
  return (
    <div className="flex flex-col items-center gap-2">
      <canvas ref={c} className="w-full max-w-[420px] aspect-square rounded border border-line" style={{ imageRendering: "auto" }} />
      <div className="flex items-center gap-2 text-[11px] text-muted">
        <span>{lo.toPrecision(3)}</span>
        <span className="h-2 w-32 rounded" style={{ background: `linear-gradient(90deg, ${PLASMA.map((p) => `rgb(${p.map((v) => v * 255).join(",")})`).join(",")})` }} />
        <span>{hi.toPrecision(3)}</span>
      </div>
    </div>
  );
}

function ParticlesFrame({ anim, i }: { anim: Anim; i: number }) {
  const c = useRef<HTMLCanvasElement>(null);
  const { theme } = useApp();
  const b: number[] = useMemo(() => {
    if (anim.bounds) return anim.bounds;
    const all = anim.frames.flatMap((f: any) => f.points);
    const [x0, x1] = minMax(all.map((p: number[]) => p[0]));
    const [y0, y1] = minMax(all.map((p: number[]) => p[1]));
    return [x0, x1, y0, y1];
  }, [anim]);
  useEffect(() => {
    const cv = c.current;
    if (!cv) return;
    const W = (cv.width = cv.clientWidth * devicePixelRatio || 600);
    const H = (cv.height = cv.clientHeight * devicePixelRatio || 400);
    const ctx = cv.getContext("2d")!;
    const css = getComputedStyle(document.documentElement);
    ctx.fillStyle = css.getPropertyValue("--bg-sunken").trim() || "#05070d";
    ctx.fillRect(0, 0, W, H);
    const [x0, x1, y0, y1] = b;
    const s = Math.min(W / (x1 - x0), H / (y1 - y0)) * 0.92;
    const cx = W / 2 - ((x0 + x1) / 2) * s;
    const cy = H / 2 + ((y0 + y1) / 2) * s;
    const P = (p: number[]) => [cx + p[0] * s, cy - p[1] * s];
    const pts: number[][] = anim.frames[i].points;
    if (anim.trail) {
      pts.forEach((_, k) => {
        ctx.strokeStyle = COLORS[k % COLORS.length] + "88";
        ctx.lineWidth = 1.2 * devicePixelRatio;
        ctx.beginPath();
        for (let j = Math.max(0, i - 400); j <= i; j++) {
          const [X, Y] = P(anim.frames[j].points[k]);
          if (j === Math.max(0, i - 400)) ctx.moveTo(X, Y);
          else ctx.lineTo(X, Y);
        }
        ctx.stroke();
      });
    }
    if (anim.pivot) {
      ctx.strokeStyle = css.getPropertyValue("--text-muted").trim();
      ctx.lineWidth = 2 * devicePixelRatio;
      ctx.beginPath();
      const [px, py] = P(anim.pivot);
      ctx.moveTo(px, py);
      for (const p of pts) {
        const [X, Y] = P(p);
        ctx.lineTo(X, Y);
      }
      ctx.stroke();
      ctx.fillStyle = css.getPropertyValue("--text-faint").trim();
      ctx.fillRect(px - 5 * devicePixelRatio, py - 2, 10 * devicePixelRatio, 4);
    }
    pts.forEach((p, k) => {
      const [X, Y] = P(p);
      ctx.fillStyle = COLORS[k % COLORS.length];
      ctx.beginPath();
      ctx.arc(X, Y, (anim.pivot ? 9 : 5) * devicePixelRatio, 0, 2 * Math.PI);
      ctx.fill();
    });
  }, [anim, i, b, theme]);
  return <canvas ref={c} className="w-full h-[340px] rounded-lg border border-line" />;
}

export function AnimationPlayer({ anim }: { anim: Anim }) {
  const n = anim.frames.length;
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const last = useRef(0);
  useEffect(() => {
    setI(0);
    setPlaying(false);
  }, [anim]);
  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    const fps = (anim.kind === "lines" ? 20 : 30) * speed;
    const tick = (t: number) => {
      if (t - last.current > 1000 / fps) {
        last.current = t;
        setI((k) => (k + 1) % n);
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, speed, n, anim.kind]);
  if (!n) return null;
  const t = anim.frames[i]?.t;
  const unit = anim.time_unit || "s";
  return (
    <div className="space-y-2" data-testid="animation">
      {anim.kind === "lines" && <LinesFrame anim={anim} i={i} />}
      {anim.kind === "heatmap" && <HeatFrame anim={anim} i={i} />}
      {anim.kind === "particles2d" && <ParticlesFrame anim={anim} i={i} />}
      <div className="flex items-center gap-2">
        <IconButton label={playing ? "Pause" : "Play"} onClick={() => setPlaying((p) => !p)} active={playing}>
          {playing ? <Pause className="size-4" /> : <Play className="size-4" />}
        </IconButton>
        <IconButton label="Rewind" onClick={() => setI(0)}>
          <SkipBack className="size-4" />
        </IconButton>
        <input
          type="range"
          min={0}
          max={n - 1}
          value={i}
          onChange={(e) => setI(Number(e.target.value))}
          aria-label="frame"
          className="flex-1"
        />
        <span className="w-28 text-right font-mono text-[11px] text-muted tabular-nums">
          t = {typeof t === "number" ? t.toPrecision(4) : "—"} {unit}
        </span>
        <Select aria-label="speed" className="h-7 w-20! text-xs" value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>
          {[0.25, 0.5, 1, 2, 4].map((s) => (
            <option key={s} value={s}>
              ×{s}
            </option>
          ))}
        </Select>
      </div>
    </div>
  );
}
