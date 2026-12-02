/** Présentation d'un résultat de simulation : grandeurs, graphiques, champs, animation, tableaux, validation. */
import { CheckCircle2, CircleAlert, Info, XCircle } from "lucide-react";
import { lazy, Suspense } from "react";
import { useI18n, useStrings } from "../../i18n";
import type { Check, SimResult } from "../../lib/types";
import { AnimationPlayer } from "../../viz/AnimationPlayer";
import { FieldView } from "../../viz/FieldView";
import { Badge, fmt, Spinner } from "../ui";

const PlotlyChart = lazy(() => import("../../viz/PlotlyChart").then((m) => ({ default: m.PlotlyChart })));

const S = {
  fr: {
    scalars: "Grandeurs calculées",
    plots: "Graphiques",
    fields: "Visualisations",
    animation: "Animation",
    tables: "Tableaux",
    errors: "Estimation des erreurs numériques",
    notes: "Remarques",
    passed: "contrôles réussis",
    noChecks: "Aucun contrôle analytique disponible pour ce régime.",
    check: "Contrôle",
    value: "Valeur",
    ref: "Référence",
    err: "Écart",
    tol: "Tolérance",
    method: "Méthode",
    runtime: "Temps de calcul",
  },
  en: {
    scalars: "Computed quantities",
    plots: "Plots",
    fields: "Visualisations",
    animation: "Animation",
    tables: "Tables",
    errors: "Numerical error estimates",
    notes: "Notes",
    passed: "checks passed",
    noChecks: "No analytic check available in this regime.",
    check: "Check",
    value: "Value",
    ref: "Reference",
    err: "Deviation",
    tol: "Tolerance",
    method: "Method",
    runtime: "Runtime",
  },
};

export function ValidationBadge({ result }: { result: SimResult }) {
  const s = useStrings(S);
  const n = result.validation.length;
  const ok = result.validation.filter((c) => c.passed).length;
  const passed = result.all_checks_passed;
  return (
    <span data-testid="validation-status" data-passed={String(passed === true)}>
      {!n ? (
        <Badge tone="neutral">—</Badge>
      ) : (
        <Badge tone={ok === n ? "ok" : "err"}>
          {ok === n ? <CheckCircle2 className="size-3" /> : <XCircle className="size-3" />}
          {ok}/{n} {s.passed}
        </Badge>
      )}
    </span>
  );
}

export function ValidationTable({ checks }: { checks: Check[] }) {
  const s = useStrings(S);
  const { L } = useI18n();
  if (!checks.length) return <p className="text-sm text-muted">{s.noChecks}</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs" data-testid="validation-table">
        <thead className="text-muted">
          <tr className="border-b border-line text-left">
            <th className="py-2 pr-3 font-medium">{s.check}</th>
            <th className="py-2 pr-3 font-medium text-right">{s.value}</th>
            <th className="py-2 pr-3 font-medium text-right">{s.ref}</th>
            <th className="py-2 pr-3 font-medium text-right">{s.err}</th>
            <th className="py-2 pr-3 font-medium text-right">{s.tol}</th>
            <th className="py-2 font-medium" />
          </tr>
        </thead>
        <tbody>
          {checks.map((c, i) => (
            <tr key={i} className="border-b border-line/60">
              <td className="py-2 pr-3">
                <div className="text-fg">{L(c.name)}</div>
                {c.reference_label && <div className="text-faint text-[10.5px]">{c.reference_label}</div>}
              </td>
              <td className="py-2 pr-3 text-right font-mono tabular-nums">
                {fmt(c.value, 7)} {c.unit}
              </td>
              <td className="py-2 pr-3 text-right font-mono tabular-nums">{fmt(c.reference, 7)}</td>
              <td className="py-2 pr-3 text-right font-mono tabular-nums">
                {c.error.toExponential(2)} {c.mode === "rel" ? "(rel)" : ""}
              </td>
              <td className="py-2 pr-3 text-right font-mono tabular-nums text-muted">{c.tol.toExponential(1)}</td>
              <td className="py-2">
                {c.passed ? <CheckCircle2 className="size-4 text-ok" aria-label="pass" /> : <XCircle className="size-4 text-err" aria-label="fail" />}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-2.5">
      <h3 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint">{title}</h3>
      {children}
    </section>
  );
}

export function ScalarGrid({ result }: { result: SimResult }) {
  const { L } = useI18n();
  const entries = Object.entries(result.scalars).filter(([, v]) => v.value != null);
  return (
    <div className="grid grid-cols-[repeat(auto-fill,minmax(170px,1fr))] gap-px bg-panel rounded-lg overflow-hidden border border-line" data-testid="scalars">
      {entries.map(([k, v]) => (
        <div key={k} className="bg-panel px-3 py-2.5 min-w-0 shadow-[0_0_0_1px_var(--border)]" data-testid={`scalar-${k}`} data-value={String(v.value)}>
          <div className="text-[11px] text-muted truncate" title={L(v.label)}>
            {L(v.label)}
          </div>
          <div className="font-mono text-[15px] tabular-nums text-fg mt-0.5 truncate">
            {fmt(v.value, 6)}
            {v.uncertainty != null && <span className="text-muted text-xs"> ± {fmt(v.uncertainty, 2)}</span>}
            {v.unit && <span className="text-faint text-xs"> {v.unit}</span>}
          </div>
        </div>
      ))}
    </div>
  );
}

export function ResultView({ result, compactPlots }: { result: SimResult; compactPlots?: boolean }) {
  const s = useStrings(S);
  const { L } = useI18n();
  return (
    <div className="space-y-6 qn-fade-in">
      {result.notes.length > 0 && (
        <div className="space-y-1.5">
          {result.notes.map((n, i) => (
            <div key={i} className="flex gap-2 rounded-lg border border-line bg-[color-mix(in_srgb,var(--warn)_8%,transparent)] px-3 py-2 text-xs text-fg">
              <CircleAlert className="size-4 text-warn shrink-0" /> {L(n)}
            </div>
          ))}
        </div>
      )}
      <Section title={s.scalars}>
        <ScalarGrid result={result} />
      </Section>
      {result.fields.length > 0 && (
        <Section title={s.fields}>
          <div className="grid gap-4 xl:grid-cols-2">
            {result.fields.map((f) => (
              <div key={f.id} className="rounded-lg border border-line p-3 min-w-0">
                <div className="text-xs font-medium mb-2">{L(f.title)}</div>
                <FieldView field={f} height={340} />
              </div>
            ))}
          </div>
        </Section>
      )}
      {result.animation && result.animation.frames?.length > 0 && (
        <Section title={s.animation}>
          <AnimationPlayer anim={result.animation} />
        </Section>
      )}
      {result.plots.length > 0 && (
        <Section title={s.plots}>
          <Suspense fallback={<Spinner />}>
            <div className={compactPlots ? "grid gap-3" : "grid gap-4 2xl:grid-cols-2"}>
              {result.plots.map((p) => (
                <div key={p.id} className="rounded-lg border border-line p-2 min-w-0">
                  <PlotlyChart spec={p} height={300} />
                </div>
              ))}
            </div>
          </Suspense>
        </Section>
      )}
      {result.tables.map((tb) => (
        <Section key={tb.id} title={`${s.tables} — ${L(tb.title)}`}>
          <div className="overflow-x-auto max-h-80 rounded-lg border border-line">
            <table className="w-full text-xs font-mono tabular-nums">
              <thead className="sticky top-0 bg-sunken text-muted">
                <tr>
                  {tb.columns.map((c) => (
                    <th key={c} className="px-3 py-1.5 text-left font-medium font-sans">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {tb.rows.map((r, i) => (
                  <tr key={i} className="border-t border-line/60">
                    {r.map((v, j) => (
                      <td key={j} className="px-3 py-1">
                        {typeof v === "number" ? fmt(v, 7) : String(v)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      ))}
      {result.error_estimate.length > 0 && (
        <Section title={s.errors}>
          <ul className="space-y-1 text-xs">
            {result.error_estimate.map((e, i) => (
              <li key={i} className="flex items-baseline gap-2">
                <Info className="size-3.5 text-accent shrink-0 translate-y-0.5" />
                <span className="text-fg">{L(e.name)}</span>
                <span className="font-mono tabular-nums">{fmt(e.value, 3)}</span>
                <span className="text-faint">— {L(e.method)}</span>
              </li>
            ))}
          </ul>
        </Section>
      )}
      <div className="text-[11px] text-faint font-mono">
        {result.simulation} · engine {result.engine_version} · seed {result.seed} · {s.runtime} {result.runtime_s.toFixed(3)} s
        {result.run_id ? ` · run #${result.run_id}` : ""}
      </div>
    </div>
  );
}
