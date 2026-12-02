/**
 * Visualiseur 3D (Three.js / WebGL) pour les champs calculés par les moteurs :
 * points3d, vectors3d, trajectories3d, bloch. Rotation/zoom/déplacement (OrbitControls),
 * réinitialisation de la caméra, capture PNG, libération des ressources GPU au démontage.
 */
import { Camera, Download, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { useApp } from "../lib/app-state";
import { IconButton } from "../components/ui";
import { bounds3d, DIVERGING, lerpStops, minMax, PLASMA, type RGB } from "./helpers";

type Data = Record<string, any>;
interface Legend {
  title: string;
  items?: { color: string; label: string }[];
  gradient?: { lo: string; hi: string; stops: string[] };
}

const SPECIES = ["#4f8cff", "#a855f7", "#22d3ee", "#f472b6", "#34d399", "#fbbf24"];
const PATHS = ["#4f8cff", "#a855f7", "#22d3ee", "#f472b6", "#34d399", "#fbbf24", "#fb7185", "#818cf8"];
const rgbCss = (c: RGB) => `rgb(${Math.round(c[0] * 255)},${Math.round(c[1] * 255)},${Math.round(c[2] * 255)})`;

function cssVar(name: string, fallback: string) {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return v || fallback;
}

function textSprite(text: string, color: string, scale: number) {
  const c = document.createElement("canvas");
  const ctx = c.getContext("2d")!;
  const font = 44;
  ctx.font = `600 ${font}px Inter, system-ui, sans-serif`;
  const w = Math.ceil(ctx.measureText(text).width) + 16;
  c.width = w;
  c.height = font + 16;
  ctx.font = `600 ${font}px Inter, system-ui, sans-serif`;
  ctx.fillStyle = color;
  ctx.textBaseline = "middle";
  ctx.fillText(text, 8, c.height / 2);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false }));
  sp.scale.set((scale * w) / c.height, scale, 1);
  return sp;
}

function buildPoints(group: THREE.Group, d: Data): Legend {
  const pts: number[][] = d.points || [];
  const vals: number[] | undefined = d.values;
  const n = pts.length;
  const { radius } = bounds3d(pts);
  const size = Number(d.size) || radius / Math.max(20, Math.cbrt(n) * 4);
  const seg = n > 4000 ? 6 : n > 1000 ? 10 : 16;
  const geo = new THREE.SphereGeometry(size, seg, Math.max(4, seg - 2));
  const mat = new THREE.MeshStandardMaterial({ roughness: 0.35, metalness: 0.1 });
  const mesh = new THREE.InstancedMesh(geo, mat, n);
  const m = new THREE.Matrix4();
  const col = new THREE.Color();
  const cmap: string = d.colormap || (vals ? "value" : "uniform");
  const [lo, hi] = vals ? minMax(vals) : [0, 1];
  let legend: Legend = { title: d.label || "" };
  for (let i = 0; i < n; i++) {
    m.makeTranslation(pts[i][0], pts[i][1], pts[i][2]);
    mesh.setMatrixAt(i, m);
    const v = vals ? vals[i] : 0;
    let c: RGB;
    if (cmap === "species") {
      col.set(SPECIES[Math.abs(Math.round(v)) % SPECIES.length]);
      mesh.setColorAt(i, col);
      continue;
    }
    if (cmap === "diverging" || cmap === "spins") c = v > 0 ? DIVERGING[0] : DIVERGING[2];
    else if (cmap === "uniform") c = DIVERGING[0];
    else c = lerpStops(PLASMA, (v - lo) / (hi - lo));
    col.setRGB(c[0], c[1], c[2], THREE.SRGBColorSpace);
    mesh.setColorAt(i, col);
  }
  mesh.instanceMatrix.needsUpdate = true;
  if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  group.add(mesh);
  if (cmap === "diverging") legend.items = [{ color: rgbCss(DIVERGING[0]), label: "ψ > 0" }, { color: rgbCss(DIVERGING[2]), label: "ψ < 0" }];
  else if (cmap === "spins") legend.items = [{ color: rgbCss(DIVERGING[0]), label: "s = +1" }, { color: rgbCss(DIVERGING[2]), label: "s = −1" }];
  else if (cmap === "species") {
    const names: string[] | null = d.species_names;
    const uniq = Array.from(new Set((vals || [0]).map((x) => Math.abs(Math.round(x))))).sort();
    legend.items = uniq.map((u) => ({ color: SPECIES[u % SPECIES.length], label: names?.[u] ?? `#${u}` }));
  } else if (cmap === "value")
    legend.gradient = { lo: lo.toPrecision(3), hi: hi.toPrecision(3), stops: PLASMA.map(rgbCss) };
  legend.title = `${d.label ?? ""} ${n.toLocaleString()} pts${d.unit ? ` · ${d.unit}` : ""}`.trim();

  const bonds: number[][] | undefined = d.bonds;
  if (bonds?.length) {
    const arr = new Float32Array(bonds.length * 6);
    bonds.forEach(([a, b], k) => {
      arr.set(pts[a], k * 6);
      arr.set(pts[b], k * 6 + 3);
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(arr, 3));
    group.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: 0x8a92ab, transparent: true, opacity: 0.55 })));
  }
  if (d.box) {
    const L = Number(d.box);
    const box = new THREE.LineSegments(
      new THREE.EdgesGeometry(new THREE.BoxGeometry(L, L, L)),
      new THREE.LineBasicMaterial({ color: 0x5f6a86, transparent: true, opacity: 0.4 }),
    );
    const { center } = bounds3d(pts);
    box.position.set(...center);
    group.add(box);
  }
  return legend;
}

function buildVectors(group: THREE.Group, d: Data): Legend {
  const O: number[][] = d.origins || [];
  const V: number[][] = d.vectors || [];
  const mags: number[] = d.magnitudes || O.map(() => 1);
  const { radius } = bounds3d(O.length ? O : [[0, 0, 0]]);
  const len = (radius * 2) / Math.max(6, Math.cbrt(Math.max(O.length, 1)) * 1.6);
  const logs = mags.map((m) => Math.log10(Math.max(m, 1e-300)));
  const [lo, hi] = minMax(logs);
  const shaft = new Float32Array(O.length * 6);
  const colors = new Float32Array(O.length * 6);
  const coneGeo = new THREE.ConeGeometry(len * 0.12, len * 0.3, 8);
  coneGeo.translate(0, len * 0.15, 0);
  const cones = new THREE.InstancedMesh(coneGeo, new THREE.MeshStandardMaterial({ roughness: 0.5 }), O.length);
  const q = new THREE.Quaternion();
  const up = new THREE.Vector3(0, 1, 0);
  const m = new THREE.Matrix4();
  const col = new THREE.Color();
  O.forEach((o, i) => {
    const v = new THREE.Vector3(...(V[i] as [number, number, number]));
    const n = v.length() || 1;
    v.divideScalar(n);
    const tip = [o[0] + v.x * len * 0.7, o[1] + v.y * len * 0.7, o[2] + v.z * len * 0.7];
    shaft.set(o, i * 6);
    shaft.set(tip, i * 6 + 3);
    const c = lerpStops(PLASMA, (logs[i] - lo) / (hi - lo));
    colors.set([...c, ...c], i * 6);
    q.setFromUnitVectors(up, v);
    m.compose(new THREE.Vector3(...tip), q, new THREE.Vector3(1, 1, 1));
    cones.setMatrixAt(i, m);
    col.setRGB(c[0], c[1], c[2], THREE.SRGBColorSpace);
    cones.setColorAt(i, col);
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(shaft, 3));
  g.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  group.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial({ vertexColors: true })));
  cones.instanceMatrix.needsUpdate = true;
  if (cones.instanceColor) cones.instanceColor.needsUpdate = true;
  group.add(cones);
  for (const ch of (d.charges as { pos: number[]; q: number }[]) || []) {
    const s = new THREE.Mesh(
      new THREE.SphereGeometry(len * 0.25, 24, 16),
      new THREE.MeshStandardMaterial({ color: ch.q > 0 ? 0xf87171 : 0x60a5fa, emissive: ch.q > 0 ? 0x401010 : 0x102040 }),
    );
    s.position.set(ch.pos[0], ch.pos[1], ch.pos[2] ?? 0);
    group.add(s);
  }
  for (const w of (d.wires as number[][][]) || []) {
    const lg = new THREE.BufferGeometry().setFromPoints(w.map((p) => new THREE.Vector3(p[0], p[1], p[2])));
    group.add(new THREE.Line(lg, new THREE.LineBasicMaterial({ color: 0xfbbf24 })));
  }
  return {
    title: `${O.length} ${d.unit ? `· ${d.unit}` : ""}`,
    gradient: { lo: `10^${lo.toFixed(1)}`, hi: `10^${hi.toFixed(1)}`, stops: PLASMA.map(rgbCss) },
    items: (d.charges || []).length ? [{ color: "#f87171", label: "q > 0" }, { color: "#60a5fa", label: "q < 0" }] : undefined,
  };
}

function buildTrajectories(group: THREE.Group, d: Data): Legend {
  const paths: number[][][] = d.paths || [];
  const names: string[] = d.names || [];
  const all = paths.flat();
  const { radius } = bounds3d(all);
  paths.forEach((p, i) => {
    const color = PATHS[i % PATHS.length];
    const g = new THREE.BufferGeometry().setFromPoints(p.map((q) => new THREE.Vector3(q[0], q[1], q[2] ?? 0)));
    group.add(new THREE.Line(g, new THREE.LineBasicMaterial({ color })));
    const end = p[p.length - 1];
    if (end) {
      const s = new THREE.Mesh(new THREE.SphereGeometry(radius * 0.025, 16, 12), new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.3 }));
      s.position.set(end[0], end[1], end[2] ?? 0);
      group.add(s);
    }
  });
  return { title: d.unit ? `unit: ${d.unit}` : "", items: paths.map((_, i) => ({ color: PATHS[i % PATHS.length], label: names[i] ?? `#${i + 1}` })) };
}

function buildBloch(group: THREE.Group, d: Data, fg: string): Legend {
  const sphere = new THREE.Mesh(
    new THREE.SphereGeometry(1, 48, 32),
    new THREE.MeshStandardMaterial({ color: 0x4f8cff, transparent: true, opacity: 0.07, depthWrite: false, side: THREE.DoubleSide }),
  );
  group.add(sphere);
  const circle = (rot: THREE.Euler) => {
    const pts = Array.from({ length: 129 }, (_, i) => {
      const a = (i / 128) * Math.PI * 2;
      return new THREE.Vector3(Math.cos(a), Math.sin(a), 0);
    });
    const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0x5f6a86, transparent: true, opacity: 0.6 }));
    l.rotation.copy(rot);
    group.add(l);
  };
  circle(new THREE.Euler(Math.PI / 2, 0, 0));
  circle(new THREE.Euler(0, 0, 0));
  circle(new THREE.Euler(0, Math.PI / 2, 0));
  // Axes physiques : x, y, z (z vertical à l'écran → on mappe (x,y,z)_Bloch → (x, z, -y)_three)
  const map = (v: number[]) => new THREE.Vector3(v[0], v[2], -v[1]);
  const axes: [number[], string][] = [
    [[0, 0, 1], "|0⟩"],
    [[0, 0, -1], "|1⟩"],
    [[1, 0, 0], "|+⟩"],
    [[-1, 0, 0], "|−⟩"],
    [[0, 1, 0], "|+i⟩"],
    [[0, -1, 0], "|−i⟩"],
  ];
  for (const [v, lab] of axes) {
    const g = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0), map(v).multiplyScalar(1.12)]);
    group.add(new THREE.Line(g, new THREE.LineDashedMaterial({ color: 0x8a92ab, dashSize: 0.04, gapSize: 0.03 })).computeLineDistances());
    const s = textSprite(lab, fg, 0.13);
    s.position.copy(map(v).multiplyScalar(1.28));
    group.add(s);
  }
  if (d.axis) {
    const a = map(d.axis).normalize();
    const g = new THREE.BufferGeometry().setFromPoints([a.clone().multiplyScalar(-1.2), a.clone().multiplyScalar(1.2)]);
    group.add(new THREE.Line(g, new THREE.LineBasicMaterial({ color: 0xfbbf24 })));
  }
  if (d.trajectory?.length) {
    const g = new THREE.BufferGeometry().setFromPoints((d.trajectory as number[][]).map(map));
    group.add(new THREE.Line(g, new THREE.LineBasicMaterial({ color: 0x22d3ee })));
  }
  const cols = [0xa855f7, 0x4f8cff, 0xf472b6, 0x34d399];
  const vecs: number[][] = d.vectors || [];
  vecs.forEach((v, i) => {
    const dir = map(v);
    const len = dir.length();
    if (len < 1e-9) {
      const dot = new THREE.Mesh(new THREE.SphereGeometry(0.04, 16, 12), new THREE.MeshBasicMaterial({ color: cols[i % 4] }));
      group.add(dot);
      return;
    }
    group.add(new THREE.ArrowHelper(dir.clone().normalize(), new THREE.Vector3(), len, cols[i % 4], 0.12, 0.07));
  });
  return {
    title: "Bloch",
    items: [
      ...vecs.map((v, i) => ({
        color: "#" + cols[i % 4].toString(16).padStart(6, "0"),
        label: `${d.labels?.[i] ?? `r${i + 1}`} = (${v.map((x) => x.toFixed(3)).join(", ")}) |r|=${Math.hypot(v[0], v[1], v[2]).toFixed(3)}`,
      })),
      ...(d.trajectory?.length ? [{ color: "#22d3ee", label: "trajectory" }] : []),
      ...(d.axis ? [{ color: "#fbbf24", label: "rotation axis" }] : []),
    ],
  };
}

export function Viewer3D({ kind, data, height = 420, className, fill }: { kind: string; data: Data; height?: number; className?: string; fill?: boolean }) {
  const host = useRef<HTMLDivElement>(null);
  const api = useRef<{ reset: () => void; shot: () => string } | null>(null);
  const [legend, setLegend] = useState<Legend | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const { theme } = useApp();

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, alpha: false });
    } catch {
      setErr("WebGL indisponible / unavailable");
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    el.appendChild(renderer.domElement);
    renderer.domElement.style.display = "block";
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(cssVar("--bg-sunken", "#05070d"));
    const camera = new THREE.PerspectiveCamera(45, 1, 0.001, 1e6);
    scene.add(new THREE.AmbientLight(0xffffff, 0.75));
    const dl = new THREE.DirectionalLight(0xffffff, 1.6);
    dl.position.set(3, 5, 4);
    scene.add(dl);
    const group = new THREE.Group();
    scene.add(group);
    const fg = cssVar("--text", "#e6eaf5");
    let lg: Legend;
    if (kind === "points3d") lg = buildPoints(group, data);
    else if (kind === "vectors3d") lg = buildVectors(group, data);
    else if (kind === "trajectories3d") lg = buildTrajectories(group, data);
    else lg = buildBloch(group, data, fg);
    setLegend(lg);

    const box = new THREE.Box3().setFromObject(group);
    const center = box.getCenter(new THREE.Vector3());
    const r = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 1e-6);
    const home = kind === "bloch" ? new THREE.Vector3(2.6, 1.9, 3.1) : center.clone().add(new THREE.Vector3(r * 1.05, r * 0.8, r * 1.35));
    camera.position.copy(home);
    camera.near = r / 1000;
    camera.far = r * 100;
    camera.updateProjectionMatrix();
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.copy(kind === "bloch" ? new THREE.Vector3() : center);
    controls.enableDamping = true;
    controls.update();
    const homeTarget = controls.target.clone();

    const resize = () => {
      const w = el.clientWidth || 300;
      const h = el.clientHeight || height;
      renderer.setSize(w, h, false);
      renderer.domElement.style.width = "100%";
      renderer.domElement.style.height = "100%";
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    let raf = 0;
    const loop = () => {
      controls.update();
      renderer.render(scene, camera);
      raf = requestAnimationFrame(loop);
    };
    loop();
    api.current = {
      reset: () => {
        camera.position.copy(home);
        controls.target.copy(homeTarget);
        controls.update();
      },
      shot: () => {
        renderer.render(scene, camera);
        return renderer.domElement.toDataURL("image/png");
      },
    };
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      controls.dispose();
      scene.traverse((o) => {
        const anyO = o as any;
        anyO.geometry?.dispose?.();
        const mats = Array.isArray(anyO.material) ? anyO.material : anyO.material ? [anyO.material] : [];
        mats.forEach((m: any) => {
          m.map?.dispose?.();
          m.dispose?.();
        });
      });
      renderer.dispose();
      renderer.domElement.remove();
      api.current = null;
    };
  }, [kind, data, theme, height]);

  const shot = () => {
    const url = api.current?.shot();
    if (!url) return;
    const a = document.createElement("a");
    a.href = url;
    a.download = `quantum-nexus-${kind}.png`;
    a.click();
  };

  return (
    <div className={className} style={{ position: "relative", height: fill ? "100%" : height }} data-testid={`viewer3d-${kind}`}>
      <div ref={host} className="absolute inset-0 rounded-lg overflow-hidden border border-line" />
      {err && <div className="absolute inset-0 flex items-center justify-center text-sm text-warn">{err}</div>}
      <div className="absolute top-2 right-2 flex gap-1 bg-panel/80 backdrop-blur rounded-lg border border-line p-0.5">
        <IconButton label="Reset camera" onClick={() => api.current?.reset()}>
          <RotateCcw className="size-4" />
        </IconButton>
        <IconButton label="PNG" onClick={shot}>
          <Camera className="size-4" />
        </IconButton>
      </div>
      {legend && (legend.items?.length || legend.gradient || legend.title) && (
        <div className="absolute bottom-2 left-2 max-w-[70%] bg-panel/85 backdrop-blur rounded-lg border border-line px-2.5 py-1.5 text-[11px] text-muted space-y-1 pointer-events-none">
          {legend.title && <div className="font-medium text-fg">{legend.title}</div>}
          {legend.items?.map((it, i) => (
            <div key={i} className="flex items-center gap-1.5">
              <span className="size-2.5 rounded-full shrink-0" style={{ background: it.color }} />
              <span className="truncate">{it.label}</span>
            </div>
          ))}
          {legend.gradient && (
            <div className="flex items-center gap-1.5">
              <span>{legend.gradient.lo}</span>
              <span className="h-2 w-24 rounded" style={{ background: `linear-gradient(90deg, ${legend.gradient.stops.join(",")})` }} />
              <span>{legend.gradient.hi}</span>
            </div>
          )}
        </div>
      )}
      <span className="sr-only">
        <Download /> 3D: drag to rotate, scroll to zoom, right-drag to pan
      </span>
    </div>
  );
}
