/** Laboratoire 3D : les scènes sont construites à partir des champs CALCULÉS par les moteurs (pas d'animation décorative). */
import { Box, Play } from "lucide-react";
import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { finalizeParams, ParamForm } from "../components/sim/ParamForm";
import { defaults, type ParamValues } from "../components/sim/paramUtils";
import { ScalarGrid, ValidationBadge, ValidationTable } from "../components/sim/ResultView";
import { useCatalog } from "../components/sim/catalog";
import { Badge, Button, Empty, Spinner, Tabs } from "../components/ui";
import { useI18n, useStrings } from "../i18n";
import { api } from "../lib/api";
import { useApp } from "../lib/app-state";
import type { SimResult } from "../lib/types";
import { KINDS_3D } from "../viz/FieldView";

const Viewer3D = lazy(() => import("../viz/Viewer3D").then((m) => ({ default: m.Viewer3D })));

// Modèles dont le résultat contient des champs 3D (vérifiés contre le catalogue au chargement)
const MODELS = [
  "hydrogen-orbital",
  "crystal-lattice",
  "spin-configuration-3d",
  "qubit-bloch",
  "decoherence-lindblad",
  "bell-states",
  "electrostatics",
  "magnetostatics",
  "n-body",
  "random-walk-diffusion",
];

const S = {
  fr: {
    title: "Laboratoire 3D",
    models: "Modèles",
    params: "Paramètres",
    run: "Calculer la scène",
    hint: "Choisissez un modèle et lancez le calcul : la scène 3D est générée à partir du résultat numérique du moteur.",
    source: "Scène calculée par",
    controls: "Glisser : rotation · Molette : zoom · Clic droit : déplacement",
    validation: "Validation",
    quantities: "Grandeurs",
    no3d: "Ce résultat ne contient pas de champ 3D.",
  },
  en: {
    title: "3D Laboratory",
    models: "Models",
    params: "Parameters",
    run: "Compute scene",
    hint: "Pick a model and run it: the 3D scene is generated from the engine's numerical result.",
    source: "Scene computed by",
    controls: "Drag: rotate · Wheel: zoom · Right-drag: pan",
    validation: "Validation",
    quantities: "Quantities",
    no3d: "This result has no 3D field.",
  },
};

export default function Lab3DPage() {
  const s = useStrings(S);
  const { L } = useI18n();
  const { toast } = useApp();
  const { sims } = useCatalog();
  const [sp, setSp] = useSearchParams();
  const available = useMemo(() => (sims || []).filter((m) => MODELS.includes(m.id)).sort((a, b) => MODELS.indexOf(a.id) - MODELS.indexOf(b.id)), [sims]);
  const id = sp.get("model") || available[0]?.id || "";
  const meta = available.find((m) => m.id === id);
  const [values, setValues] = useState<ParamValues>({});
  const [seed, setSeed] = useState("7");
  const [result, setResult] = useState<SimResult | null>(null);
  const [running, setRunning] = useState(false);
  const [fieldIdx, setFieldIdx] = useState("0");
  const [side, setSide] = useState<"q" | "v">("q");

  useEffect(() => {
    if (meta) {
      setValues(defaults(meta.params));
      setResult(null);
    }
  }, [meta]);

  const run = useCallback(async () => {
    if (!meta) return;
    const [params, errs] = finalizeParams(meta.params, values);
    if (errs.length) return toast(errs.join(" ; "), "err");
    setRunning(true);
    try {
      const r = await api.post<SimResult>(`/simulations/${meta.id}/run`, { params, seed: seed ? Number(seed) : undefined });
      setResult(r);
      setFieldIdx("0");
    } catch (e: any) {
      toast(e.message, "err");
    } finally {
      setRunning(false);
    }
  }, [meta, values, seed, toast]);

  const fields3d = (result?.fields || []).filter((f) => KINDS_3D.includes(f.kind));
  const field = fields3d[Number(fieldIdx)] || fields3d[0];

  if (!sims) return <div className="p-10 flex justify-center"><Spinner /></div>;
  return (
    <div className="h-full grid grid-cols-1 lg:grid-cols-[300px_minmax(0,1fr)_300px] min-h-0">
      <aside className="border-r border-line bg-elev/40 flex flex-col min-h-0">
        <div className="p-3 border-b border-line">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint mb-2">{s.models}</h2>
          <div className="flex flex-col gap-0.5" role="listbox" aria-label={s.models}>
            {available.map((m) => (
              <button
                key={m.id}
                role="option"
                aria-selected={m.id === id}
                onClick={() => setSp({ model: m.id })}
                className={`text-left px-2.5 py-1.5 rounded-md text-xs transition-colors ${m.id === id ? "bg-[var(--accent-soft)] text-fg" : "text-muted hover:bg-sunken hover:text-fg"}`}
              >
                {L(m.title)}
              </button>
            ))}
          </div>
        </div>
        {meta && (
          <div className="flex-1 overflow-y-auto p-3">
            <h2 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint mb-2">{s.params}</h2>
            <ParamForm params={meta.params} values={values} onChange={setValues} seed={seed} onSeed={setSeed} stochastic={meta.stochastic} />
          </div>
        )}
        <div className="p-3 border-t border-line">
          <Button variant="primary" className="w-full" onClick={run} loading={running} icon={<Play className="size-4" />} disabled={!meta} data-testid="run-lab3d">
            {s.run}
          </Button>
        </div>
      </aside>

      <section className="relative min-h-[480px] p-3 flex flex-col gap-2 min-w-0">
        {result && field ? (
          <>
            <div className="flex items-center gap-2 text-xs text-muted flex-wrap">
              <Box className="size-4 text-accent" />
              <span className="font-medium text-fg">{L(field.title)}</span>
              <span className="text-faint">
                · {s.source} <span className="font-mono">{result.simulation}</span> v{result.engine_version}, seed {result.seed}
              </span>
              {fields3d.length > 1 && (
                <Tabs className="ml-auto" value={fieldIdx} onChange={setFieldIdx} tabs={fields3d.map((f, i) => ({ id: String(i), label: L(f.title) }))} />
              )}
            </div>
            <div className="flex-1 min-h-[420px]">
              <Suspense fallback={<Spinner />}>
                <Viewer3D key={`${result.seed}-${result.runtime_s}-${fieldIdx}`} kind={field.kind} data={field.data} fill />
              </Suspense>
            </div>
            <p className="text-[11px] text-faint">{s.controls}</p>
          </>
        ) : result ? (
          <Empty title={s.no3d} />
        ) : (
          <div className="flex-1 rounded-xl border border-dashed border-line qn-grid-bg flex items-center justify-center">
            <Empty icon={<Box className="size-8" />} title={meta ? L(meta.title) : s.title} action={<Button variant="primary" onClick={run} loading={running} icon={<Play className="size-4" />}>{s.run}</Button>}>
              {s.hint}
            </Empty>
          </div>
        )}
      </section>

      <aside className="border-l border-line bg-elev/40 overflow-y-auto p-3 space-y-3">
        {result ? (
          <>
            <div className="flex items-center gap-2">
              <Tabs value={side} onChange={setSide} tabs={[{ id: "q", label: s.quantities }, { id: "v", label: s.validation }]} />
              <ValidationBadge result={result} />
            </div>
            {side === "q" ? <ScalarGrid result={result} /> : <ValidationTable checks={result.validation} />}
            {result.pedagogical && <Badge tone="violet">pedagogical</Badge>}
          </>
        ) : (
          meta && <p className="text-xs text-muted leading-relaxed">{L(meta.summary)}</p>
        )}
      </aside>
    </div>
  );
}
