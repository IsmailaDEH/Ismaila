/**
 * Mode temps réel du modèle d'Ising 2D : flux WebSocket du moteur Metropolis.
 * La température et le champ sont modifiés pendant la simulation ; le réseau est rendu ~30 img/s.
 */
import { Play, RotateCcw, Square } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useStrings } from "../../i18n";
import { wsUrl } from "../../lib/api";
import { decodeSpins, pushWindow } from "../../viz/helpers";
import { SpinCanvas, SpinLegend, type SpinCanvasHandle } from "../../viz/SpinCanvas";
import { Badge, Button, Label } from "../ui";

const TC = 2 / Math.log(1 + Math.SQRT2);
const S = {
  fr: { start: "Démarrer le flux", stop: "Arrêter", reset: "Réinitialiser", sweeps: "balayages", live: "EN DIRECT", tc: "T_c d'Onsager", idle: "Flux arrêté. Les paramètres L et J proviennent du formulaire ; T et h se règlent en direct.", series: "Séries temporelles (600 dernières images)" },
  en: { start: "Start stream", stop: "Stop", reset: "Reset", sweeps: "sweeps", live: "LIVE", tc: "Onsager T_c", idle: "Stream stopped. L and J come from the form; T and h are adjusted live.", series: "Time series (last 600 frames)" },
};

interface Pt {
  sweep: number;
  m: number;
  e: number;
}

function drawSeries(cv: HTMLCanvasElement, pts: Pt[]) {
  const W = (cv.width = cv.clientWidth * devicePixelRatio);
  const H = (cv.height = cv.clientHeight * devicePixelRatio);
  const ctx = cv.getContext("2d");
  if (!ctx || !pts.length) return;
  const css = getComputedStyle(document.documentElement);
  ctx.clearRect(0, 0, W, H);
  const grid = css.getPropertyValue("--grid").trim();
  ctx.strokeStyle = grid;
  ctx.lineWidth = 1;
  for (const v of [-1, -0.5, 0, 0.5, 1]) {
    const y = H / 2 - (v * H) / 2.2;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(W, y);
    ctx.stroke();
  }
  const x0 = pts[0].sweep;
  const x1 = Math.max(pts[pts.length - 1].sweep, x0 + 1);
  const line = (key: "m" | "e", color: string, scale: number) => {
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.6 * devicePixelRatio;
    ctx.beginPath();
    pts.forEach((p, i) => {
      const x = ((p.sweep - x0) / (x1 - x0)) * W;
      const y = H / 2 - ((p[key] / scale) * H) / 2.2;
      if (i) ctx.lineTo(x, y);
      else ctx.moveTo(x, y);
    });
    ctx.stroke();
  };
  line("m", "#4f8cff", 1);
  line("e", "#a855f7", 2);
  ctx.fillStyle = css.getPropertyValue("--text-muted").trim();
  ctx.font = `${10 * devicePixelRatio}px Inter, sans-serif`;
  ctx.fillText("m (bleu/blue) ∈ [−1,1]   e/2 (violet) ∈ [−1,1]", 6 * devicePixelRatio, 12 * devicePixelRatio);
}

export function LiveIsing({ baseParams, seed }: { baseParams: Record<string, any>; seed: string }) {
  const s = useStrings(S);
  const ws = useRef<WebSocket | null>(null);
  const canvas = useRef<SpinCanvasHandle>(null);
  const series = useRef<HTMLCanvasElement>(null);
  const pts = useRef<Pt[]>([]);
  const [running, setRunning] = useState(false);
  const [T, setT] = useState<number>(Number(baseParams.T) || 2.0);
  const [h, setH] = useState<number>(Number(baseParams.h) || 0);
  const [stat, setStat] = useState<{ sweep: number; m: number; e: number } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const stop = useCallback(() => {
    const w = ws.current;
    if (w && w.readyState === WebSocket.OPEN) w.send(JSON.stringify({ stop: true }));
    w?.close();
    ws.current = null;
    setRunning(false);
  }, []);

  useEffect(() => () => stop(), [stop]);

  const start = () => {
    stop();
    setError(null);
    pts.current = [];
    const params = { L: baseParams.L, J: baseParams.J, T, h };
    const url = wsUrl(`/ws/simulations/ising-2d?params=${encodeURIComponent(JSON.stringify(params))}&seed=${seed || 0}`);
    const sock = new WebSocket(url);
    ws.current = sock;
    let lastPlot = 0;
    sock.onopen = () => setRunning(true);
    sock.onmessage = (ev) => {
      const f = JSON.parse(ev.data);
      if (f.error) {
        setError(f.error);
        return;
      }
      canvas.current?.draw(decodeSpins(f.spins), f.L, f.L);
      pushWindow(pts.current, { sweep: f.sweep, m: f.m, e: f.e }, 600);
      const now = performance.now();
      if (now - lastPlot > 100) {
        lastPlot = now;
        setStat({ sweep: f.sweep, m: f.m, e: f.e });
        if (series.current) drawSeries(series.current, pts.current);
      }
    };
    sock.onclose = () => setRunning(false);
    sock.onerror = () => setError("WebSocket error");
  };

  const send = (msg: Record<string, unknown>) => {
    if (ws.current?.readyState === WebSocket.OPEN) ws.current.send(JSON.stringify(msg));
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]" data-testid="live-ising">
      <div className="space-y-2">
        <div className="relative rounded-lg border border-line overflow-hidden bg-sunken">
          <SpinCanvas ref={canvas} label="live Ising lattice" />
          {!running && !stat && <div className="absolute inset-0 flex items-center justify-center p-6 text-center text-xs text-muted">{s.idle}</div>}
          {running && (
            <span className="absolute top-2 left-2 rounded-md bg-panel/90">
              <Badge tone="err">● {s.live}</Badge>
            </span>
          )}
        </div>
        <SpinLegend />
      </div>
      <div className="space-y-4">
        <div className="flex flex-wrap gap-2">
          {!running ? (
            <Button variant="primary" icon={<Play className="size-4" />} onClick={start}>
              {s.start}
            </Button>
          ) : (
            <Button icon={<Square className="size-4" />} onClick={stop}>
              {s.stop}
            </Button>
          )}
          <Button icon={<RotateCcw className="size-4" />} onClick={() => send({ reset: true })} disabled={!running}>
            {s.reset}
          </Button>
        </div>
        <div>
          <Label htmlFor="live-T" hint={<span className="font-mono">T = {T.toFixed(3)} J/k_B</span>}>
            Temperature
          </Label>
          <div className="relative">
            <input
              id="live-T"
              type="range"
              min={0.5}
              max={5}
              step={0.01}
              value={T}
              className="w-full"
              onChange={(e) => {
                const v = Number(e.target.value);
                setT(v);
                send({ T: v });
              }}
            />
            <div className="absolute -bottom-4 text-[10px] text-accent2 font-mono -translate-x-1/2" style={{ left: `${((TC - 0.5) / 4.5) * 100}%` }}>
              ▲ {s.tc} {TC.toFixed(3)}
            </div>
          </div>
        </div>
        <div className="pt-3">
          <Label htmlFor="live-h" hint={<span className="font-mono">h = {h.toFixed(2)} J</span>}>
            Field h
          </Label>
          <input
            id="live-h"
            type="range"
            min={-1}
            max={1}
            step={0.01}
            value={h}
            className="w-full"
            onChange={(e) => {
              const v = Number(e.target.value);
              setH(v);
              send({ h: v });
            }}
          />
        </div>
        <div className="grid grid-cols-3 gap-px bg-line rounded-lg overflow-hidden border border-line text-center">
          {[
            ["sweep", stat?.sweep ?? "—"],
            ["m", stat ? stat.m.toFixed(4) : "—"],
            ["e [J]", stat ? stat.e.toFixed(4) : "—"],
          ].map(([k, v]) => (
            <div key={k} className="bg-panel py-2">
              <div className="text-[10.5px] text-muted">{k}</div>
              <div className="font-mono tabular-nums text-sm" data-testid={`live-${k}`}>
                {v}
              </div>
            </div>
          ))}
        </div>
        <div>
          <div className="text-[11px] text-faint mb-1">{s.series}</div>
          <canvas ref={series} className="w-full h-36 rounded-lg border border-line bg-sunken" />
        </div>
        {error && <p className="text-xs text-err">{error}</p>}
      </div>
    </div>
  );
}
