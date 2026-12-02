/** Insertion de directives reliées aux données : résultats de simulation, figures de l'IDE, citations, équations. */
import clsx from "clsx";
import { Atom, Image as ImageIcon, Quote, Sigma } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useI18n, useStrings } from "../../i18n";
import type { Paper, RunSummary, SimResult } from "../../lib/types";
import { Badge, Button, Input, Label, Modal, Select, Spinner, Tabs } from "../ui";
import { Tex } from "../Markdown";
import { figureDirective, simpleDirective, tableDirective } from "./directives";

type Tab = "sim" | "exec" | "cite" | "eq";
type Kind = "figure" | "table" | "scalars" | "params" | "validation";

const S = {
  fr: {
    title: "Insérer", sim: "Simulation", exec: "Figure de l'IDE", cite: "Citation", eq: "Équation",
    run: "Résultat sauvegardé", kind: "Type", figure: "Figure", table: "Tableau", scalars: "Grandeurs calculées", params: "Paramètres", validation: "Contrôles de validation",
    plot: "Graphique", tab: "Tableau", caption: "Légende", label: "Étiquette (pour {{ref:…}})", insert: "Insérer",
    noRuns: "Aucune simulation sauvegardée. Lancez une simulation avec « Sauvegarder » dans la page Simulations.",
    noExec: "Aucune exécution avec figure.", noPapers: "Bibliothèque vide.", checks: "contrôles OK",
  },
  en: {
    title: "Insert", sim: "Simulation", exec: "IDE figure", cite: "Citation", eq: "Equation",
    run: "Saved result", kind: "Type", figure: "Figure", table: "Table", scalars: "Computed quantities", params: "Parameters", validation: "Validation checks",
    plot: "Plot", tab: "Table", caption: "Caption", label: "Label (for {{ref:…}})", insert: "Insert",
    noRuns: "No saved simulation. Run a simulation with “Save” in the Simulations page.",
    noExec: "No execution with figures.", noPapers: "Empty library.", checks: "checks OK",
  },
};

const EQUATIONS = [
  { tex: "i\\hbar\\frac{\\partial \\psi}{\\partial t} = \\hat H \\psi", label: "Schrödinger" },
  { tex: "H = -J\\sum_{\\langle i,j\\rangle} s_i s_j - h\\sum_i s_i", label: "Ising" },
  { tex: "\\frac{d\\rho}{dt} = -\\frac{i}{\\hbar}[H,\\rho] + \\sum_k \\gamma_k\\left(L_k\\rho L_k^\\dagger - \\tfrac12\\{L_k^\\dagger L_k,\\rho\\}\\right)", label: "Lindblad" },
  { tex: "\\frac{\\partial u}{\\partial t} = D\\,\\nabla^2 u", label: "Diffusion" },
  { tex: "\\sigma_{\\bar x} = \\frac{\\sigma}{\\sqrt{N}}", label: "Incertitude / uncertainty" },
  { tex: "\\chi^2 = \\sum_i \\frac{(y_i - f(x_i))^2}{\\sigma_i^2}", label: "χ²" },
];

interface Exec {
  id: number;
  figures: string[];
  created_at: string;
  status: string;
}

export function InsertModal({ open, onClose, onInsert }: { open: boolean; onClose: () => void; onInsert: (text: string) => void }) {
  const s = useStrings(S);
  const { L } = useI18n();
  const [tab, setTab] = useState<Tab>("sim");
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [runId, setRunId] = useState<number | null>(null);
  const [run, setRun] = useState<{ result: SimResult } | null>(null);
  const [kind, setKind] = useState<Kind>("figure");
  const [plot, setPlot] = useState("");
  const [table, setTable] = useState("");
  const [caption, setCaption] = useState("");
  const [label, setLabel] = useState("");
  const [execs, setExecs] = useState<Exec[] | null>(null);
  const [papers, setPapers] = useState<Paper[] | null>(null);

  useEffect(() => {
    if (!open) return;
    api.get<RunSummary[]>("/runs?limit=200").then((r) => {
      setRuns(r);
      if (r.length && runId == null) setRunId(r[0].id);
    });
    api.get<Exec[]>("/executions?limit=100").then((e) => setExecs(e.filter((x) => x.figures.length)));
    api.get<Paper[]>("/papers").then(setPapers);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  useEffect(() => {
    if (runId == null) return;
    setRun(null);
    api.get<{ result: SimResult }>(`/runs/${runId}`).then((r) => {
      setRun(r);
      setPlot(r.result.plots[0]?.id ?? "");
      setTable(r.result.tables[0]?.id ?? "");
    });
  }, [runId]);

  const insertSim = () => {
    if (runId == null) return;
    const txt =
      kind === "figure"
        ? figureDirective({ run: runId, plot, caption, label })
        : kind === "table"
          ? tableDirective({ run: runId, table, caption, label })
          : simpleDirective(kind, runId);
    onInsert(`\n${txt}\n`);
  };

  return (
    <Modal open={open} onClose={onClose} title={s.title} wide>
      <Tabs<Tab>
        className="mb-4 w-fit"
        value={tab}
        onChange={setTab}
        tabs={[
          { id: "sim", label: s.sim, icon: <Atom className="size-3.5" /> },
          { id: "exec", label: s.exec, icon: <ImageIcon className="size-3.5" /> },
          { id: "cite", label: s.cite, icon: <Quote className="size-3.5" /> },
          { id: "eq", label: s.eq, icon: <Sigma className="size-3.5" /> },
        ]}
      />
      {tab === "sim" &&
        (!runs ? (
          <Spinner />
        ) : runs.length === 0 ? (
          <p className="text-sm text-muted">{s.noRuns}</p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            <div className="md:col-span-2">
              <Label htmlFor="ins-run">{s.run}</Label>
              <Select id="ins-run" value={runId ?? ""} onChange={(e) => setRunId(Number(e.target.value))}>
                {runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    #{r.id} · {r.name || r.simulation} · {new Date(r.created_at).toLocaleString()}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label htmlFor="ins-kind">{s.kind}</Label>
              <Select id="ins-kind" value={kind} onChange={(e) => setKind(e.target.value as Kind)}>
                {(["figure", "table", "scalars", "params", "validation"] as Kind[]).map((k) => (
                  <option key={k} value={k}>{s[k]}</option>
                ))}
              </Select>
            </div>
            {kind === "figure" && (
              <div>
                <Label htmlFor="ins-plot">{s.plot}</Label>
                <Select id="ins-plot" value={plot} onChange={(e) => setPlot(e.target.value)} disabled={!run}>
                  {run?.result.plots.map((p) => (
                    <option key={p.id} value={p.id}>{L(p.title)} ({p.id})</option>
                  ))}
                </Select>
              </div>
            )}
            {kind === "table" && (
              <div>
                <Label htmlFor="ins-table">{s.tab}</Label>
                <Select id="ins-table" value={table} onChange={(e) => setTable(e.target.value)} disabled={!run}>
                  {run?.result.tables.map((t) => (
                    <option key={t.id} value={t.id}>{L(t.title)} ({t.id})</option>
                  ))}
                </Select>
              </div>
            )}
            {(kind === "figure" || kind === "table") && (
              <>
                <div>
                  <Label htmlFor="ins-cap">{s.caption}</Label>
                  <Input id="ins-cap" value={caption} onChange={(e) => setCaption(e.target.value)} />
                </div>
                <div>
                  <Label htmlFor="ins-label">{s.label}</Label>
                  <Input id="ins-label" className="font-mono" placeholder="fig-energie" value={label} onChange={(e) => setLabel(e.target.value)} />
                </div>
              </>
            )}
            {run && (
              <div className="md:col-span-2 flex items-center gap-2 text-xs text-muted">
                <Badge tone={run.result.all_checks_passed ? "ok" : run.result.all_checks_passed === false ? "err" : "neutral"}>
                  {run.result.validation.filter((v) => v.passed).length}/{run.result.validation.length} {s.checks}
                </Badge>
                seed {run.result.seed} · {run.result.simulation} · v{run.result.engine_version}
              </div>
            )}
            <div className="md:col-span-2 flex justify-end">
              <Button variant="primary" onClick={insertSim} disabled={!run} data-testid="insert-directive">
                {s.insert}
              </Button>
            </div>
          </div>
        ))}
      {tab === "exec" &&
        (!execs ? (
          <Spinner />
        ) : execs.length === 0 ? (
          <p className="text-sm text-muted">{s.noExec}</p>
        ) : (
          <div className="grid gap-2 grid-cols-[repeat(auto-fill,minmax(150px,1fr))] max-h-[50vh] overflow-y-auto">
            {execs.flatMap((e) =>
              e.figures.map((f) => (
                <button
                  key={f}
                  className="rounded-lg border border-line bg-white overflow-hidden hover:border-accent focus:border-accent"
                  onClick={() => onInsert(`\n${figureDirective({ exec: f, caption })}\n`)}
                  title={`#${e.id}`}
                >
                  <img src={`/api/figures/${f}`} alt={`exec ${e.id}`} className="h-28 w-full object-contain" loading="lazy" />
                  <div className="text-[10px] text-gray-600 py-0.5">#{e.id}</div>
                </button>
              )),
            )}
          </div>
        ))}
      {tab === "cite" &&
        (!papers ? (
          <Spinner />
        ) : papers.length === 0 ? (
          <p className="text-sm text-muted">{s.noPapers}</p>
        ) : (
          <ul className="flex flex-col gap-1 max-h-[50vh] overflow-y-auto">
            {papers.map((p) => (
              <li key={p.id}>
                <button className={clsx("w-full text-left rounded-lg px-2 py-1.5 hover:bg-sunken")} onClick={() => onInsert(`[@${p.bibkey}]`)}>
                  <span className="font-mono text-xs text-accent">@{p.bibkey}</span> <span className="text-[13px]">{p.title}</span>
                </button>
              </li>
            ))}
          </ul>
        ))}
      {tab === "eq" && (
        <ul className="grid gap-2 md:grid-cols-2">
          {EQUATIONS.map((e) => (
            <li key={e.label}>
              <button className="w-full rounded-lg border border-line p-2 hover:border-accent text-left" onClick={() => onInsert(`\n$$\n${e.tex}\n$$\n`)}>
                <div className="text-[11px] text-faint mb-1">{e.label}</div>
                <Tex className="text-sm">{e.tex}</Tex>
              </button>
            </li>
          ))}
        </ul>
      )}
    </Modal>
  );
}
