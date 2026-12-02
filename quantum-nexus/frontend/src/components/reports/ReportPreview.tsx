/** Aperçu en direct : directives résolues côté serveur, figures interactives (Plotly) à partir des données sauvegardées. */
import { TriangleAlert } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api } from "../../lib/api";
import { useI18n } from "../../i18n";
import type { PlotSpec } from "../../lib/types";
import { PlotlyChart } from "../../viz/PlotlyChart";
import { Markdown } from "../Markdown";
import { Spinner } from "../ui";
import { parseFigures, splitFigureMarkers } from "./directives";

interface Resolved {
  markdown: string;
  warnings: string[];
  runs: Record<string, { id: number; simulation: string; seed: number; plots: PlotSpec[] }>;
}

export function ReportPreview({ content, language, title, author }: { content: string; language: "fr" | "en"; title: string; author: string }) {
  const { L } = useI18n();
  const [res, setRes] = useState<Resolved | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    const h = setTimeout(() => {
      setBusy(true);
      api
        .post<Resolved>("/reports/preview/resolve", { content, language })
        .then((r) => {
          setRes(r);
          setErr(null);
        })
        .catch((e) => setErr(String(e.message || e)))
        .finally(() => setBusy(false));
    }, 600);
    return () => clearTimeout(h);
  }, [content, language]);

  const figs = useMemo(() => parseFigures(content), [content]);
  const parts = useMemo(() => (res ? splitFigureMarkers(res.markdown) : []), [res]);

  return (
    <div className="relative">
      {busy && <Spinner className="absolute top-0 right-0" />}
      {err && <div className="text-sm text-err mb-2">{err}</div>}
      {res && res.warnings.length > 0 && (
        <div className="mb-4 rounded-lg border border-line bg-[color-mix(in_srgb,var(--warn)_8%,transparent)] p-3 text-xs text-warn" role="status">
          {res.warnings.map((w, i) => (
            <div key={i} className="flex gap-1.5">
              <TriangleAlert className="size-3.5 shrink-0 mt-px" /> {w}
            </div>
          ))}
        </div>
      )}
      <article className="mx-auto max-w-[760px] bg-panel text-fg border border-line rounded-lg shadow-[0_10px_40px_-15px_rgba(0,0,0,.5)] px-6 md:px-12 py-10" data-testid="report-preview">
        <h1 className="text-[1.7rem] font-semibold leading-tight text-center" style={{ fontFamily: "Georgia, 'Times New Roman', serif" }}>
          {title}
        </h1>
        {author && <p className="text-center text-sm text-muted mt-1">{author}</p>}
        <div className="report-body" style={{ fontFamily: "Georgia, 'Times New Roman', serif" }}>
          {parts.map((p, i) => {
            if (p.kind === "md") return <Markdown key={i} className="qn-report">{p.text}</Markdown>;
            const f = figs.find((x) => x.n === p.n);
            const run = f?.run != null ? res?.runs[String(f.run)] : undefined;
            const spec = run ? run.plots.find((pl) => pl.id === f?.plot) ?? run.plots[0] : undefined;
            return (
              <figure key={i} className="my-5">
                {f?.exec ? (
                  <img src={`/api/figures/${f.exec}`} alt={f.caption} className="mx-auto max-h-80 bg-white rounded" />
                ) : spec ? (
                  <div className="rounded border border-line">
                    <PlotlyChart spec={{ ...spec, title: L(spec.title) }} height={300} />
                  </div>
                ) : (
                  <div className="text-sm text-err">Figure {p.n} ?</div>
                )}
                <figcaption className="text-center text-[13px] text-muted mt-1.5">
                  <b>Figure {p.n}</b>
                  {f?.caption ? ` : ${f.caption}` : ""}
                  {run && <span className="text-faint"> (simulation #{run.id} · {run.simulation} · seed {run.seed})</span>}
                </figcaption>
              </figure>
            );
          })}
        </div>
      </article>
    </div>
  );
}
