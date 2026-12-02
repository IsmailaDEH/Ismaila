/** Réseau de spins ±1 rendu pixel par pixel sur un canvas (net, sans lissage). */
import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";

const UP: [number, number, number] = [79, 140, 255]; // bleu électrique
const DOWN: [number, number, number] = [168, 85, 247]; // violet

export interface SpinCanvasHandle {
  draw: (spins: ArrayLike<number>, w: number, h: number) => void;
  canvas: () => HTMLCanvasElement | null;
}

export function paintSpins(canvas: HTMLCanvasElement, spins: ArrayLike<number>, w: number, h: number) {
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w;
    canvas.height = h;
  }
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const img = ctx.createImageData(w, h);
  for (let i = 0; i < w * h; i++) {
    const c = spins[i] > 0 ? UP : DOWN;
    img.data[4 * i] = c[0];
    img.data[4 * i + 1] = c[1];
    img.data[4 * i + 2] = c[2];
    img.data[4 * i + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
}

export const SpinCanvas = forwardRef<
  SpinCanvasHandle,
  { spins?: ArrayLike<number>; width?: number; height?: number; className?: string; label?: string }
>(function SpinCanvas({ spins, width = 0, height = 0, className, label }, ref) {
  const c = useRef<HTMLCanvasElement>(null);
  useImperativeHandle(ref, () => ({
    draw: (s, w, h) => c.current && paintSpins(c.current, s, w, h),
    canvas: () => c.current,
  }));
  useEffect(() => {
    if (c.current && spins && width && height) paintSpins(c.current, spins, width, height);
  }, [spins, width, height]);
  return (
    <canvas
      ref={c}
      role="img"
      aria-label={label || "spin lattice"}
      className={className}
      style={{ imageRendering: "pixelated", width: "100%", aspectRatio: width && height ? `${width} / ${height}` : "1 / 1" }}
    />
  );
});

export function SpinLegend() {
  return (
    <div className="flex items-center gap-3 text-[11px] text-muted">
      <span className="flex items-center gap-1">
        <span className="size-2.5 rounded-sm" style={{ background: `rgb(${UP.join(",")})` }} /> s = +1
      </span>
      <span className="flex items-center gap-1">
        <span className="size-2.5 rounded-sm" style={{ background: `rgb(${DOWN.join(",")})` }} /> s = −1
      </span>
    </div>
  );
}
