/** Simulations : catalogue + paillasse de travail (paramètres, résultats, validation, théorie, historique, export). */
import {
  Activity,
  ArrowLeft,
  Atom,
  Bot,
  CheckCircle2,
  Download,
  FileJson,
  FileSpreadsheet,
  History,
  Image as ImageIcon,
  Play,
  Radio,
  Save,
  Search,
  Star,
  Trash2,
  XCircle,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, Route, Routes, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { LiveIsing } from "../components/sim/LiveIsing";
import { finalizeParams, ParamForm } from "../components/sim/ParamForm";
import { defaults, type ParamValues } from "../components/sim/paramUtils";
import { ResultView, ValidationBadge, ValidationTable } from "../components/sim/ResultView";
import { PedagogicalBanner, TheoryView } from "../components/sim/TheoryView";
import { DOMAINS, useCatalog } from "../components/sim/catalog";
import { Badge, Button, Empty, fmt, IconButton, Input, Modal, Spinner, Split, Tabs } from "../components/ui";
import { useI18n, useStrings } from "../i18n";
import { api } from "../lib/api";
import { useApp } from "../lib/app-state";
import type { RunSummary, SimMeta, SimResult } from "../lib/types";
import { Plotly } from "../viz/PlotlyChart";

const S = {
  fr: {
    title: "Catalogue des simulations",
    subtitle: "Moteurs numériques validés contre des solutions analytiques ou des lois de conservation.",
    search: "Rechercher un modèle, une méthode…",
    models: "modèles",
    params: "Paramètres",
    run: "Lancer",
    save: "Enregistrer dans le projet",
    saveName: "Nom de l'expérience (optionnel)",
    noProject: "Aucun projet courant : le résultat sera enregistré hors projet.",
    results: "Résultats",
    validation: "Validation",
    theory: "Théorie",
    history: "Historique",
    export: "Export",
    live: "Temps réel",
    empty: "Réglez les paramètres puis lancez le calcul",
    emptyHint: "Les graphiques, champs et contrôles de validation sont calculés par le moteur Python à partir de vos paramètres.",
    runFailed: "Échec du calcul",
    saved: "Résultat enregistré",
    noRuns: "Aucun résultat enregistré pour ce modèle.",
    load: "Charger",
    compare: "Comparer la sélection",
    compareTitle: "Comparaison d'expériences",
    deleted: "Supprimé",
    csv: "Données CSV",
    json: "Résultat complet JSON",
    png: "Tous les graphiques en PNG",
    exportHint: "Le CSV contient paramètres, graine, grandeurs, contrôles, courbes et tableaux. Le JSON permet de reproduire exactement le calcul.",
    ask: "Demander à l'assistant",
    stochastic: "stochastique",
    streamable: "temps réel",
    back: "Catalogue",
    unsaved: "non enregistré",
    params_col: "Paramètre",
    scalars_col: "Grandeur",
    running: "Calcul en cours…",
  },
  en: {
    title: "Simulation catalogue",
    subtitle: "Numerical engines validated against analytic solutions or conservation laws.",
    search: "Search a model, a method…",
    models: "models",
    params: "Parameters",
    run: "Run",
    save: "Save to project",
    saveName: "Experiment name (optional)",
    noProject: "No current project: the result will be saved outside any project.",
    results: "Results",
    validation: "Validation",
    theory: "Theory",
    history: "History",
    export: "Export",
    live: "Live",
    empty: "Set the parameters and run",
    emptyHint: "Plots, fields and validation checks are computed by the Python engine from your parameters.",
    runFailed: "Run failed",
    saved: "Result saved",
    noRuns: "No saved result for this model.",
    load: "Load",
    compare: "Compare selection",
    compareTitle: "Experiment comparison",
    deleted: "Deleted",
    csv: "CSV data",
    json: "Full JSON result",
    png: "All plots as PNG",
    exportHint: "CSV contains parameters, seed, scalars, checks, curves and tables. JSON allows exact reproduction.",
    ask: "Ask the assistant",
    stochastic: "stochastic",
    streamable: "live",
    back: "Catalogue",
    unsaved: "unsaved",
    params_col: "Parameter",
    scalars_col: "Quantity",
    running: "Computing…",
  },
};

// ----------------------------------------------------------------------------- catalogue
function Catalogue() {
  const s = useStrings(S);
  const { L } = useI18n();
  const { sims, error } = useCatalog();
  const [q, setQ] = useState("");
  const [domain, setDomain] = useState<string>("all");
  const filtered = useMemo(() => {
    const k = q.toLowerCase();
    return (sims || []).filter(
      (m) =>
        (domain === "all" || m.domain === domain) &&
        (!k || [m.id, L(m.title), L(m.summary), ...m.tags].some((x) => x.toLowerCase().includes(k))),
    );
  }, [sims, q, domain, L]);
  if (error) return <Empty title={error} />;
  if (!sims) return <div className="p-10 flex justify-center"><Spinner /></div>;
  return (
    <div className="p-6 max-w-[1400px] mx-auto space-y-6">
      <div className="flex flex-wrap items-end gap-4">
        <div>
          <h2 className="text-xl font-semibold">{s.title}</h2>
          <p className="text-sm text-muted mt-1">
            {s.subtitle} <span className="text-faint">· {sims.length} {s.models}</span>
          </p>
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="size-4 absolute left-2.5 top-2.5 text-faint" />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={s.search} className="pl-8 w-72" aria-label={s.search} />
          </div>
          <Tabs
            value={domain}
            onChange={setDomain}
            tabs={[{ id: "all", label: "∗", count: sims.length }, ...DOMAINS.map((d) => ({ id: d.id, label: L(d.label), count: sims.filter((m) => m.domain === d.id).length }))]}
          />
        </div>
      </div>
      {DOMAINS.filter((d) => filtered.some((m) => m.domain === d.id)).map((d) => (
        <section key={d.id}>
          <h3 className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-faint mb-2">
            <span className="size-2 rounded-full" style={{ background: d.color }} /> {L(d.label)}
          </h3>
          <div className="rounded-xl border border-line overflow-hidden divide-y divide-line bg-panel">
            {filtered
              .filter((m) => m.domain === d.id)
              .map((m) => (
                <Link
                  key={m.id}
                  to={`/simulations/${m.id}`}
                  className="group grid grid-cols-[minmax(0,1fr)_auto] md:grid-cols-[minmax(220px,1.1fr)_minmax(0,2fr)_auto] items-center gap-x-6 gap-y-1 px-4 py-3 hover:bg-sunken transition-colors"
                  data-testid={`sim-${m.id}`}
                >
                  <div className="min-w-0">
                    <div className="text-sm font-medium group-hover:text-accent transition-colors truncate">{L(m.title)}</div>
                    <div className="text-[11px] font-mono text-faint">{m.id}</div>
                  </div>
                  <div className="hidden md:block text-xs text-muted line-clamp-2">{L(m.summary)}</div>
                  <div className="flex items-center gap-1 justify-end">
                    {m.streamable && <Badge tone="err"><Radio className="size-3" /> {s.streamable}</Badge>}
                    {m.stochastic && <Badge tone="violet">{s.stochastic}</Badge>}
                    <Badge>{m.params.length} p.</Badge>
                  </div>
                </Link>
              ))}
          </div>
        </section>
      ))}
    </div>
  );
}

// ----------------------------------------------------------------------------- historique
function HistoryTab({ meta, onLoad, refreshKey }: { meta: SimMeta; onLoad: (r: SimResult) => void; refreshKey: number }) {
  const s = useStrings(S);
  const { L } = useI18n();
  const { toast } = useApp();
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [sel, setSel] = useState<number[]>([]);
  const [cmp, setCmp] = useState<any>(null);
  const reload = useCallback(() => api.get<RunSummary[]>(`/runs?simulation=${meta.id}`).then(setRuns).catch((e) => toast(e.message, "err")), [meta.id, toast]);
  useEffect(() => {
    reload();
  }, [reload, refreshKey]);
  if (!runs) return <Spinner />;
  if (!runs.length) return <Empty icon={<History className="size-6" />} title={s.noRuns} />;
  const load = async (id: number) => {
    const r = await api.get<any>(`/runs/${id}`);
    onLoad({ ...r.result, run_id: r.id });
  };
  const keys = Object.keys(runs[0]?.scalars || {}).slice(0, 3);
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <Button size="sm" disabled={sel.length < 2} onClick={() => api.post("/runs/compare", { ids: sel }).then(setCmp).catch((e) => toast(e.message, "err"))}>
          {s.compare} ({sel.length})
        </Button>
      </div>
      <div className="overflow-x-auto rounded-lg border border-line">
        <table className="w-full text-xs">
          <thead className="bg-sunken text-muted">
            <tr className="text-left">
              <th className="px-2 py-2 w-8" />
              <th className="px-2 py-2 font-medium">#</th>
              <th className="px-2 py-2 font-medium">Nom / Name</th>
              <th className="px-2 py-2 font-medium">Date</th>
              {keys.map((k) => (
                <th key={k} className="px-2 py-2 font-medium text-right">{L(runs[0].scalars[k].label) || k}</th>
              ))}
              <th className="px-2 py-2 font-medium">✓</th>
              <th className="px-2 py-2" />
            </tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.id} className="border-t border-line/60 hover:bg-sunken/50">
                <td className="px-2 py-1.5">
                  <input
                    type="checkbox"
                    aria-label={`select run ${r.id}`}
                    checked={sel.includes(r.id)}
                    onChange={(e) => setSel((x) => (e.target.checked ? [...x, r.id] : x.filter((i) => i !== r.id)))}
                  />
                </td>
                <td className="px-2 py-1.5 font-mono text-faint">{r.id}</td>
                <td className="px-2 py-1.5 max-w-48 truncate">{r.name}</td>
                <td className="px-2 py-1.5 text-muted whitespace-nowrap">{new Date(r.created_at).toLocaleString()}</td>
                {keys.map((k) => (
                  <td key={k} className="px-2 py-1.5 text-right font-mono tabular-nums">{fmt(r.scalars[k]?.value)}</td>
                ))}
                <td className="px-2 py-1.5">
                  {r.all_checks_passed == null ? "—" : r.all_checks_passed ? <CheckCircle2 className="size-4 text-ok" /> : <XCircle className="size-4 text-err" />}
                </td>
                <td className="px-2 py-1.5">
                  <div className="flex justify-end gap-0.5">
                    <Button size="sm" variant="ghost" onClick={() => load(r.id)}>{s.load}</Button>
                    <IconButton
                      label="star"
                      active={r.starred}
                      onClick={() => api.patch(`/runs/${r.id}`, { starred: !r.starred }).then(reload)}
                    >
                      <Star className="size-3.5" fill={r.starred ? "currentColor" : "none"} />
                    </IconButton>
                    <IconButton
                      label="delete"
                      onClick={() => {
                        if (confirm(`#${r.id} ?`)) api.del(`/runs/${r.id}`).then(() => (toast(s.deleted, "ok"), reload()));
                      }}
                    >
                      <Trash2 className="size-3.5" />
                    </IconButton>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Modal open={!!cmp} onClose={() => setCmp(null)} title={s.compareTitle} wide footer={<Button onClick={() => setCmp(null)}>OK</Button>}>
        {cmp && <CompareTable data={cmp} />}
      </Modal>
    </div>
  );
}

export function CompareTable({ data }: { data: any }) {
  const s = useStrings(S);
  const runs: any[] = data.runs;
  const differs = (vals: any[]) => new Set(vals.map((v) => JSON.stringify(v))).size > 1;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs font-mono tabular-nums" data-testid="compare-table">
        <thead>
          <tr className="text-left text-muted border-b border-line">
            <th className="py-1.5 pr-3 font-sans font-medium">{s.params_col}</th>
            {runs.map((r) => (
              <th key={r.id} className="py-1.5 pr-3 font-sans font-medium">
                #{r.id} <span className="text-faint">{r.name}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Object.entries(data.params).map(([k, vals]: [string, any]) => (
            <tr key={k} className={`border-b border-line/50 ${differs(vals) ? "text-accent" : ""}`}>
              <td className="py-1 pr-3 font-sans">{k}</td>
              {vals.map((v: any, i: number) => (
                <td key={i} className="py-1 pr-3">{typeof v === "number" ? fmt(v) : String(v)}</td>
              ))}
            </tr>
          ))}
          <tr>
            <td colSpan={runs.length + 1} className="pt-3 pb-1 font-sans text-[11px] uppercase tracking-wider text-faint">{s.scalars_col}</td>
          </tr>
          {Object.entries(data.scalars).map(([k, vals]: [string, any]) => (
            <tr key={k} className="border-b border-line/50">
              <td className="py-1 pr-3 font-sans">
                {k} <span className="text-faint">{data.units?.[k]}</span>
              </td>
              {vals.map((v: any, i: number) => (
                <td key={i} className="py-1 pr-3">{fmt(v, 6)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ----------------------------------------------------------------------------- export
function ExportTab({ result }: { result: SimResult | null }) {
  const s = useStrings(S);
  const { toast } = useApp();
  if (!result) return <Empty title="—" />;
  const name = `${result.simulation}_seed${result.seed}`;
  const dl = (fmtx: "csv" | "json") =>
    (result.run_id
      ? api.download(`/runs/${result.run_id}/export?format=${fmtx}`, `run${result.run_id}_${result.simulation}.${fmtx}`)
      : api.download(`/simulations/export?format=${fmtx}`, `${name}.${fmtx}`, "POST", result)
    ).catch((e) => toast(e.message, "err"));
  const pngs = async () => {
    const nodes = Array.from(document.querySelectorAll<HTMLElement>("[data-testid^='plot-']"));
    for (const n of nodes) await Plotly.downloadImage(n, { format: "png", scale: 2, filename: `${name}_${n.dataset.testid?.slice(5)}`, width: 900, height: 560 });
    if (!nodes.length) toast("Ouvrez l'onglet Résultats / open Results tab first", "info");
  };
  return (
    <div className="space-y-4 max-w-xl">
      <p className="text-sm text-muted">{s.exportHint}</p>
      <div className="flex flex-wrap gap-2">
        <Button icon={<FileSpreadsheet className="size-4" />} onClick={() => dl("csv")}>{s.csv}</Button>
        <Button icon={<FileJson className="size-4" />} onClick={() => dl("json")}>{s.json}</Button>
        <Button icon={<ImageIcon className="size-4" />} onClick={pngs}>{s.png}</Button>
      </div>
      <p className="text-[11px] text-faint font-mono">
        {result.run_id ? `run #${result.run_id}` : s.unsaved} · seed {result.seed} · engine {result.engine_version}
      </p>
    </div>
  );
}

// ----------------------------------------------------------------------------- paillasse
type Tab = "results" | "live" | "validation" | "theory" | "history" | "export";

function Workbench() {
  const { id = "" } = useParams();
  const [sp] = useSearchParams();
  const s = useStrings(S);
  const { L } = useI18n();
  const { sims, error } = useCatalog();
  const { project, toast } = useApp();
  const nav = useNavigate();
  const meta = sims?.find((m) => m.id === id);
  const [values, setValues] = useState<ParamValues>({});
  const [seed, setSeed] = useState("42");
  const [result, setResult] = useState<SimResult | null>(null);
  const [running, setRunning] = useState(false);
  const [save, setSave] = useState(false);
  const [name, setName] = useState("");
  const [tab, setTab] = useState<Tab>("results");
  const [historyKey, setHistoryKey] = useState(0);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!meta) return;
    setValues(defaults(meta.params));
    setResult(null);
    setErr(null);
    setTab("results");
  }, [meta]);

  // ?run=<id> : charge un résultat enregistré
  const runParam = sp.get("run");
  useEffect(() => {
    if (!runParam || !meta) return;
    api
      .get<any>(`/runs/${runParam}`)
      .then((r) => {
        setResult({ ...r.result, run_id: r.id });
        setValues({ ...defaults(meta.params), ...r.params });
        setSeed(String(r.seed));
      })
      .catch((e) => toast(e.message, "err"));
  }, [runParam, meta, toast]);

  const run = useCallback(async () => {
    if (!meta || running) return;
    const [params, errs] = finalizeParams(meta.params, values);
    if (errs.length) {
      setErr(errs.join(" ; "));
      return;
    }
    setRunning(true);
    setErr(null);
    try {
      const body: any = { params, save, name: name || undefined, project_id: save ? project?.id ?? null : null };
      if (seed) body.seed = Number(seed);
      const r = await api.post<SimResult>(`/simulations/${meta.id}/run`, body);
      setResult(r);
      if (!seed) setSeed(String(r.seed));
      if (tab !== "validation" && tab !== "results") setTab("results");
      if (r.run_id) {
        toast(`${s.saved} (#${r.run_id})`, "ok");
        setHistoryKey((k) => k + 1);
      }
    } catch (e: any) {
      setErr(e.message);
      toast(`${s.runFailed} : ${e.message}`, "err");
    } finally {
      setRunning(false);
    }
  }, [meta, running, values, save, name, project, seed, tab, toast, s]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        run();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [run]);

  if (error) return <Empty title={error} />;
  if (!sims) return <div className="p-10 flex justify-center"><Spinner /></div>;
  if (!meta) return <Empty title={`? ${id}`} action={<Button onClick={() => nav("/simulations")}>{s.back}</Button>} />;

  const tabs: { id: Tab; label: string; icon?: React.ReactNode }[] = [
    { id: "results", label: s.results, icon: <Activity className="size-3.5" /> },
    ...(meta.streamable ? [{ id: "live" as Tab, label: s.live, icon: <Radio className="size-3.5" /> }] : []),
    { id: "validation", label: s.validation },
    { id: "theory", label: s.theory },
    { id: "history", label: s.history },
    { id: "export", label: s.export, icon: <Download className="size-3.5" /> },
  ];

  const left = (
    <div className="h-full flex flex-col bg-elev/40">
      <div className="px-4 pt-4 pb-3 border-b border-line space-y-1">
        <Link to="/simulations" className="inline-flex items-center gap-1 text-[11px] text-faint hover:text-accent">
          <ArrowLeft className="size-3" /> {s.back}
        </Link>
        <h2 className="text-[15px] font-semibold leading-snug">{L(meta.title)}</h2>
        <p className="text-xs text-muted leading-relaxed">{L(meta.summary)}</p>
      </div>
      <div className="flex-1 overflow-y-auto px-4 py-4">
        <h3 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint mb-3">{s.params}</h3>
        <ParamForm params={meta.params} values={values} onChange={setValues} seed={seed} onSeed={setSeed} stochastic={meta.stochastic} />
      </div>
      <div className="border-t border-line p-4 space-y-2.5">
        <label className="flex items-center gap-2 text-xs text-muted">
          <input type="checkbox" checked={save} onChange={(e) => setSave(e.target.checked)} />
          <Save className="size-3.5" /> {s.save}
          {save && project && <Badge tone="accent">{project.name}</Badge>}
        </label>
        {save && (
          <>
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder={s.saveName} className="h-8 text-xs" aria-label={s.saveName} />
            {!project && <p className="text-[11px] text-warn">{s.noProject}</p>}
          </>
        )}
        <Button variant="primary" className="w-full" onClick={run} loading={running} icon={<Play className="size-4" />} data-testid="run-sim">
          {s.run} <span className="text-white/70 text-[11px] font-normal">Ctrl+↵</span>
        </Button>
        {err && <p className="text-xs text-err break-words" role="alert">{err}</p>}
      </div>
    </div>
  );

  const right = (
    <div className="h-full flex flex-col min-w-0">
      <div className="flex flex-wrap items-center gap-2 px-4 h-12 border-b border-line shrink-0">
        <Tabs value={tab} onChange={setTab} tabs={tabs} />
        <div className="ml-auto flex items-center gap-2">
          {result && <ValidationBadge result={result} />}
          {result?.run_id && <Badge tone="accent">#{result.run_id}</Badge>}
          <Link
            to={`/assistant?sim=${meta.id}${result?.run_id ? `&run=${result.run_id}` : ""}`}
            className="inline-flex items-center gap-1 text-xs text-muted hover:text-accent px-2 h-7 rounded-md hover:bg-sunken"
          >
            <Bot className="size-3.5" /> {s.ask}
          </Link>
        </div>
      </div>
      <div className="flex-1 overflow-y-auto p-5 min-w-0">
        {tab === "results" &&
          (running && !result ? (
            <div className="flex flex-col items-center gap-3 py-16 text-sm text-muted"><Spinner className="size-6" /> {s.running}</div>
          ) : result ? (
            <div className="space-y-4">
              {meta.pedagogical && <PedagogicalBanner />}
              <ResultView result={result} />
            </div>
          ) : (
            <Empty icon={<Atom className="size-8" />} title={s.empty} action={<Button variant="primary" onClick={run} loading={running} icon={<Play className="size-4" />}>{s.run}</Button>}>
              {s.emptyHint}
            </Empty>
          ))}
        {tab === "live" && meta.streamable && <LiveIsing baseParams={values} seed={seed} />}
        {tab === "validation" && (result ? <ValidationTable checks={result.validation} /> : <Empty title={s.empty} />)}
        {tab === "theory" && <TheoryView meta={meta} />}
        {tab === "history" && (
          <HistoryTab
            meta={meta}
            refreshKey={historyKey}
            onLoad={(r) => {
              setResult(r);
              setValues({ ...defaults(meta.params), ...r.params });
              setSeed(String(r.seed));
              setTab("results");
            }}
          />
        )}
        {tab === "export" && <ExportTab result={result} />}
      </div>
    </div>
  );

  return <Split className="h-full" left={left} right={right} initial={0.27} min={0.18} storageKey="sim-workbench" />;
}

export default function SimulationsPage() {
  return (
    <Routes>
      <Route index element={<Catalogue />} />
      <Route path=":id" element={<Workbench />} />
    </Routes>
  );
}
