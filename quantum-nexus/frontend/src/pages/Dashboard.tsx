/** Tableau de bord : indicateurs réels issus de la base locale (aucune donnée fictive). */
import { ArrowRight, Atom, CalendarClock, CheckCircle2, Circle, Code2, FileText, FolderPlus, Magnet, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Badge, Button, Empty, Panel, Spinner } from "../components/ui";
import { useI18n, useStrings } from "../i18n";
import { api } from "../lib/api";
import { useApp } from "../lib/app-state";
import { PlotlyRaw } from "../viz/PlotlyRaw";

const S = {
  fr: {
    welcome: "Bienvenue dans votre laboratoire",
    sub: "Toutes les données ci-dessous proviennent de votre base locale.",
    projects: "Projets actifs",
    runs: "Simulations enregistrées",
    validated: "validées",
    executions: "Exécutions de code",
    papers: "Articles",
    reports: "Rapports",
    tasks: "Tâches terminées",
    activity: "Activité sur 30 jours",
    upcoming: "Échéances",
    noUpcoming: "Aucune échéance planifiée.",
    recent: "Dernières simulations",
    noRecent: "Aucune simulation enregistrée.",
    quick: "Actions rapides",
    newProject: "Nouveau projet",
    runIsing: "Simulation d'Ising",
    openIde: "Ouvrir l'IDE",
    newReport: "Nouveau rapport",
    start: "Premiers pas",
    s1: "Créer un projet scientifique",
    s2: "Exécuter et enregistrer une simulation d'Ising",
    s3: "Exécuter un programme Python dans le bac à sable",
    s4: "Ajouter un article à la bibliothèque",
    s5: "Générer un rapport scientifique",
    bySim: "Modèles les plus utilisés",
    overdue: "en retard",
    sims: "simulations",
    execs: "exécutions",
  },
  en: {
    welcome: "Welcome to your laboratory",
    sub: "All data below comes from your local database.",
    projects: "Active projects",
    runs: "Saved simulations",
    validated: "validated",
    executions: "Code executions",
    papers: "Papers",
    reports: "Reports",
    tasks: "Tasks done",
    activity: "Activity over 30 days",
    upcoming: "Upcoming",
    noUpcoming: "Nothing scheduled.",
    recent: "Latest simulations",
    noRecent: "No saved simulation yet.",
    quick: "Quick actions",
    newProject: "New project",
    runIsing: "Ising simulation",
    openIde: "Open the IDE",
    newReport: "New report",
    start: "Getting started",
    s1: "Create a scientific project",
    s2: "Run and save an Ising simulation",
    s3: "Run a Python program in the sandbox",
    s4: "Add a paper to the library",
    s5: "Generate a scientific report",
    bySim: "Most used models",
    overdue: "overdue",
    sims: "simulations",
    execs: "executions",
  },
};

interface Dash {
  counts: Record<string, number>;
  upcoming: any[];
  activity: { day: string; runs: number; executions: number }[];
  by_simulation: { simulation: string; count: number }[];
  recent_runs: { id: number; name: string; simulation: string; created_at: string; all_checks_passed: boolean | null }[];
}

export default function DashboardPage() {
  const s = useStrings(S);
  const { lang } = useI18n();
  const { backendOk } = useApp();
  const nav = useNavigate();
  const [d, setD] = useState<Dash | null>(null);
  useEffect(() => {
    api.get<Dash>("/dashboard").then(setD).catch(() => setD(null));
  }, [backendOk]);
  if (!d) return <div className="p-10 flex justify-center"><Spinner /></div>;
  const c = d.counts;
  const kpis = [
    { label: s.projects, value: c.active_projects, sub: `/ ${c.projects}`, to: "/projects" },
    { label: s.runs, value: c.runs, sub: c.runs ? `${Math.round((100 * c.runs_validated) / c.runs)} % ${s.validated}` : "", to: "/simulations" },
    { label: s.executions, value: c.executions, to: "/ide" },
    { label: s.papers, value: c.papers, to: "/research" },
    { label: s.reports, value: c.reports, to: "/reports" },
    { label: s.tasks, value: c.tasks_done, sub: `/ ${c.tasks}`, to: "/projects" },
  ];
  const steps = [
    { label: s.s1, done: c.projects > 0, to: "/projects?new=1" },
    { label: s.s2, done: c.runs > 0, to: "/simulations/ising-2d" },
    { label: s.s3, done: c.executions > 0, to: "/ide" },
    { label: s.s4, done: c.papers > 0, to: "/research" },
    { label: s.s5, done: c.reports > 0, to: "/reports" },
  ];
  const allDone = steps.every((x) => x.done);
  const days = d.activity.map((a) => a.day);
  return (
    <div className="p-6 max-w-[1400px] mx-auto space-y-5">
      <div className="flex flex-wrap items-end gap-3">
        <div>
          <h2 className="text-xl font-semibold">
            <span className="qn-gradient-text">QUANTUM NEXUS</span> — {s.welcome}
          </h2>
          <p className="text-sm text-muted mt-1">{s.sub}</p>
        </div>
        <div className="ml-auto flex flex-wrap gap-2">
          <Button size="sm" icon={<FolderPlus className="size-4" />} onClick={() => nav("/projects?new=1")}>{s.newProject}</Button>
          <Button size="sm" icon={<Magnet className="size-4" />} onClick={() => nav("/simulations/ising-2d")}>{s.runIsing}</Button>
          <Button size="sm" icon={<Code2 className="size-4" />} onClick={() => nav("/ide")}>{s.openIde}</Button>
          <Button size="sm" icon={<FileText className="size-4" />} onClick={() => nav("/reports")}>{s.newReport}</Button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-px rounded-xl overflow-hidden border border-line bg-line" data-testid="kpis">
        {kpis.map((k) => (
          <Link key={k.label} to={k.to} className="bg-panel px-4 py-3 hover:bg-sunken transition-colors">
            <div className="text-[11px] text-muted">{k.label}</div>
            <div className="mt-1 flex items-baseline gap-1.5">
              <span className="text-2xl font-semibold tabular-nums">{k.value}</span>
              {k.sub && <span className="text-xs text-faint">{k.sub}</span>}
            </div>
          </Link>
        ))}
      </div>

      {!allDone && (
        <Panel title={s.start} icon={<Atom className="size-4" />}>
          <ol className="grid sm:grid-cols-2 lg:grid-cols-5 gap-2">
            {steps.map((st, i) => (
              <li key={i}>
                <Link to={st.to} className="flex items-start gap-2 rounded-lg px-2 py-1.5 text-xs hover:bg-sunken">
                  {st.done ? <CheckCircle2 className="size-4 text-ok shrink-0" /> : <Circle className="size-4 text-faint shrink-0" />}
                  <span className={st.done ? "text-muted line-through" : "text-fg"}>{st.label}</span>
                </Link>
              </li>
            ))}
          </ol>
        </Panel>
      )}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Panel title={s.activity} bodyClassName="p-2">
          <PlotlyRaw
            height={220}
            testId="activity-chart"
            data={[
              { type: "bar", x: days, y: d.activity.map((a) => a.runs), name: s.sims, marker: { color: "#4f8cff" } },
              { type: "bar", x: days, y: d.activity.map((a) => a.executions), name: s.execs, marker: { color: "#a855f7" } },
            ]}
            layout={{ barmode: "stack", margin: { l: 32, r: 8, t: 8, b: 36 }, xaxis: { type: "date", tickformat: lang === "fr" ? "%d/%m" : "%b %d" }, yaxis: { dtick: 1, rangemode: "tozero" } }}
          />
        </Panel>
        <Panel title={s.upcoming} icon={<CalendarClock className="size-4" />} bodyClassName="p-0">
          {d.upcoming.length ? (
            <ul className="divide-y divide-line">
              {d.upcoming.map((t) => (
                <li key={t.id}>
                  <Link to={`/projects/${t.project_id}?tab=tasks`} className="flex items-center gap-3 px-4 py-2 hover:bg-sunken">
                    <span className={`font-mono text-[11px] tabular-nums ${t.overdue ? "text-err" : "text-muted"}`}>{t.due_date}</span>
                    <span className="text-xs flex-1 min-w-0 truncate">{t.title}</span>
                    {t.overdue && <Badge tone="err">{s.overdue}</Badge>}
                    <span className="hidden 2xl:inline text-[11px] text-faint truncate max-w-28">{t.project_name}</span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <Empty title={s.noUpcoming} />
          )}
        </Panel>
      </div>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Panel title={s.recent} bodyClassName="p-0">
          {d.recent_runs.length ? (
            <ul className="divide-y divide-line">
              {d.recent_runs.map((r) => (
                <li key={r.id}>
                  <Link to={`/simulations/${r.simulation}?run=${r.id}`} className="flex items-center gap-3 px-4 py-2 hover:bg-sunken group" data-testid="recent-run">
                    {r.all_checks_passed == null ? <Circle className="size-4 text-faint" /> : r.all_checks_passed ? <CheckCircle2 className="size-4 text-ok" /> : <XCircle className="size-4 text-err" />}
                    <span className="font-mono text-[11px] text-faint">#{r.id}</span>
                    <span className="text-xs truncate flex-1">{r.name}</span>
                    <span className="font-mono text-[11px] text-muted">{r.simulation}</span>
                    <span className="text-[11px] text-faint whitespace-nowrap">{new Date(r.created_at).toLocaleString(lang)}</span>
                    <ArrowRight className="size-3.5 text-faint group-hover:text-accent" />
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <Empty title={s.noRecent} action={<Button size="sm" variant="primary" onClick={() => nav("/simulations/ising-2d")}>{s.runIsing}</Button>} />
          )}
        </Panel>
        <Panel title={s.bySim}>
          {d.by_simulation.length ? (
            <ul className="space-y-1.5">
              {d.by_simulation.map((b) => {
                const max = d.by_simulation[0].count;
                return (
                  <li key={b.simulation} className="text-xs">
                    <div className="flex justify-between mb-0.5">
                      <Link className="font-mono hover:text-accent" to={`/simulations/${b.simulation}`}>{b.simulation}</Link>
                      <span className="tabular-nums text-muted">{b.count}</span>
                    </div>
                    <div className="h-1.5 rounded bg-sunken overflow-hidden">
                      <div className="h-full rounded bg-[linear-gradient(90deg,var(--accent),var(--accent-2))]" style={{ width: `${(100 * b.count) / max}%` }} />
                    </div>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="text-xs text-muted">—</p>
          )}
        </Panel>
      </div>
    </div>
  );
}
