/**
 * Directives de rapport (miroir de backend/app/reports/render.py) — fonctions pures, testées par Vitest.
 *   {{figure:run=12:plot=energy|caption=...|label=fig-e}}   {{figure:exec=<hex>.png|caption=...}}
 *   {{table:run=12:table=levels|caption=...}}  {{scalars:run=12}}  {{params:run=12}}  {{validation:run=12}}
 *   {{ref:fig-e}}   [@bibkey]
 */
export const DIRECTIVE_RE = /\{\{\s*(figure|table|scalars|params|validation|ref)\s*:([^}]*)\}\}/g;

export interface FigureRef {
  n: number;
  run?: number;
  plot?: string;
  exec?: string;
  caption: string;
  label?: string;
}

export function parseOpts(spec: string): { main: Record<string, string>; extra: Record<string, string> } {
  const [mainPart, ...rest] = spec.split("|");
  const kv = (s: string) => {
    const i = s.indexOf("=");
    return i < 0 ? null : ([s.slice(0, i).trim(), s.slice(i + 1).trim()] as const);
  };
  const main: Record<string, string> = {};
  for (const part of mainPart.split(":")) {
    const p = kv(part);
    if (p) main[p[0]] = p[1];
  }
  const extra: Record<string, string> = {};
  for (const part of rest) {
    const p = kv(part);
    if (p) extra[p[0]] = p[1];
  }
  return { main, extra };
}

/** Figures dans l'ordre d'apparition, numérotées comme le fait le backend (1, 2, …). */
export function parseFigures(content: string): FigureRef[] {
  const out: FigureRef[] = [];
  for (const m of content.matchAll(DIRECTIVE_RE)) {
    if (m[1] !== "figure") continue;
    const { main, extra } = parseOpts(m[2]);
    out.push({
      n: out.length + 1,
      run: main.run && /^\d+$/.test(main.run) ? Number(main.run) : undefined,
      plot: main.plot,
      exec: main.exec,
      caption: extra.caption ?? "",
      label: extra.label,
    });
  }
  return out;
}

/** Découpe le Markdown résolu en segments texte / marqueurs `[[Figure N]]`. */
export function splitFigureMarkers(md: string): ({ kind: "md"; text: string } | { kind: "figure"; n: number })[] {
  const parts: ({ kind: "md"; text: string } | { kind: "figure"; n: number })[] = [];
  const re = /\[\[Figure (\d+)\]\]/g;
  let last = 0;
  let m: RegExpExecArray | null;
  while ((m = re.exec(md))) {
    if (m.index > last) parts.push({ kind: "md", text: md.slice(last, m.index) });
    parts.push({ kind: "figure", n: Number(m[1]) });
    last = m.index + m[0].length;
  }
  if (last < md.length) parts.push({ kind: "md", text: md.slice(last) });
  return parts;
}

const clean = (s: string) => s.replace(/[|{}:]/g, " ").trim();

export function figureDirective(o: { run?: number; plot?: string; exec?: string; caption?: string; label?: string }): string {
  const main = o.exec ? `exec=${o.exec}` : `run=${o.run}${o.plot ? `:plot=${o.plot}` : ""}`;
  const extra = [o.caption ? `caption=${clean(o.caption)}` : "", o.label ? `label=${o.label.replace(/[^\w-]/g, "")}` : ""].filter(Boolean);
  return `{{figure:${main}${extra.length ? "|" + extra.join("|") : ""}}}`;
}

export function tableDirective(o: { run: number; table?: string; caption?: string; label?: string }): string {
  const extra = [o.caption ? `caption=${clean(o.caption)}` : "", o.label ? `label=${o.label.replace(/[^\w-]/g, "")}` : ""].filter(Boolean);
  return `{{table:run=${o.run}${o.table ? `:table=${o.table}` : ""}${extra.length ? "|" + extra.join("|") : ""}}}`;
}

export function simpleDirective(kind: "scalars" | "params" | "validation", run: number): string {
  return `{{${kind}:run=${run}}}`;
}

/** Décode l'en-tête X-Report-Warnings (non-ASCII échappés en \xNN / \uNNNN côté serveur). */
export function decodeWarnings(h: string | null): string[] {
  if (!h) return [];
  const txt = h
    .replace(/\\u([0-9a-fA-F]{4})/g, (_, x) => String.fromCharCode(parseInt(x, 16)))
    .replace(/\\x([0-9a-fA-F]{2})/g, (_, x) => String.fromCharCode(parseInt(x, 16)));
  return txt.split(" | ").map((s) => s.trim()).filter(Boolean);
}
