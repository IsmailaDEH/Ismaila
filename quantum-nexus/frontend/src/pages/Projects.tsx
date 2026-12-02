/** Projets scientifiques : liste, création, détail (objectifs, tâches, calendrier, notes, simulations, fichiers, sauvegarde). */
import { ArrowLeft, FolderKanban, FolderPlus, Pencil, Pin, Trash2, Upload } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, Route, Routes, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Markdown } from "../components/Markdown";
import { ProjectForm, type ProjectDraft } from "../components/projects/ProjectForm";
import { BackupTab, CalendarTab, FilesTab, NotesTab, RunsTab, TasksTab } from "../components/projects/Tabs";
import { Badge, Button, Empty, Input, Spinner, Tabs } from "../components/ui";
import { useI18n, useStrings } from "../i18n";
import { api } from "../lib/api";
import { useApp } from "../lib/app-state";
import type { Project } from "../lib/types";

const S = {
  fr: {
    title: "Projets de recherche",
    new: "Nouveau projet",
    import: "Importer",
    filter: "Filtrer…",
    none: "Aucun projet pour l'instant",
    noneHint: "Un projet regroupe simulations, code, notes, articles et rapports.",
    current: "Projet courant",
    setCurrent: "Définir comme courant",
    overview: "Vue d'ensemble", tasks: "Tâches", calendar: "Calendrier", notes: "Notes", runs: "Simulations", files: "Fichiers & versions", backup: "Sauvegarde",
    objectives: "Objectifs",
    noObj: "Aucun objectif rédigé. Cliquez sur « Modifier » pour en ajouter (Markdown + LaTeX).",
    progress: "Progression",
    created: "Créé le",
    updated: "Modifié le",
    confirmDel: "Supprimer ce projet et TOUT son contenu (simulations, fichiers, rapports) ? Pensez à l'exporter d'abord.",
    deleted: "Projet supprimé",
    created_ok: "Projet créé",
    active: "actif", paused: "en pause", done: "terminé", archived: "archivé",
    runsN: "simulations", tasksN: "tâches", filesN: "fichiers", reportsN: "rapports", notesN: "notes",
  },
  en: {
    title: "Research projects",
    new: "New project",
    import: "Import",
    filter: "Filter…",
    none: "No project yet",
    noneHint: "A project groups simulations, code, notes, papers and reports.",
    current: "Current project",
    setCurrent: "Set as current",
    overview: "Overview", tasks: "Tasks", calendar: "Calendar", notes: "Notes", runs: "Simulations", files: "Files & versions", backup: "Backup",
    objectives: "Objectives",
    noObj: "No objectives written. Click “Edit” to add some (Markdown + LaTeX).",
    progress: "Progress",
    created: "Created",
    updated: "Updated",
    confirmDel: "Delete this project and ALL its content (simulations, files, reports)? Export it first.",
    deleted: "Project deleted",
    created_ok: "Project created",
    active: "active", paused: "paused", done: "done", archived: "archived",
    runsN: "simulations", tasksN: "tasks", filesN: "files", reportsN: "reports", notesN: "notes",
  },
};

const STATUS_TONE = { active: "ok", paused: "warn", done: "accent", archived: "neutral" } as const;

function ProjectList() {
  const s = useStrings(S);
  const { projects, reloadProjects, projectId, setProjectId, toast } = useApp();
  const [sp, setSp] = useSearchParams();
  const [open, setOpen] = useState(sp.get("new") === "1");
  const [q, setQ] = useState("");
  const nav = useNavigate();
  const imp = useRef<HTMLInputElement>(null);
  useEffect(() => {
    reloadProjects();
  }, [reloadProjects]);
  const create = async (d: ProjectDraft) => {
    try {
      const p = await api.post<Project>("/projects", d);
      await reloadProjects();
      setProjectId(p.id);
      toast(s.created_ok, "ok");
      nav(`/projects/${p.id}`);
    } catch (e: any) {
      toast(e.message, "err");
      throw e;
    }
  };
  const shown = projects.filter((p) => !q || (p.name + p.description + p.tags.join(" ")).toLowerCase().includes(q.toLowerCase()));
  return (
    <div className="p-6 max-w-[1200px] mx-auto space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-xl font-semibold">{s.title}</h2>
        <div className="ml-auto flex gap-2">
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={s.filter} className="w-56" aria-label={s.filter} />
          <Button icon={<Upload className="size-4" />} onClick={() => imp.current?.click()}>{s.import}</Button>
          <input
            ref={imp}
            type="file"
            accept=".zip,.json"
            hidden
            onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              try {
                const p = await api.upload<Project>("/projects/import", f);
                await reloadProjects();
                nav(`/projects/${p.id}`);
              } catch (er: any) {
                toast(er.message, "err");
              }
            }}
          />
          <Button variant="primary" icon={<FolderPlus className="size-4" />} onClick={() => setOpen(true)} data-testid="new-project">{s.new}</Button>
        </div>
      </div>
      {projects.length === 0 ? (
        <div className="qn-panel">
          <Empty icon={<FolderKanban className="size-8" />} title={s.none} action={<Button variant="primary" onClick={() => setOpen(true)}>{s.new}</Button>}>{s.noneHint}</Empty>
        </div>
      ) : (
        <div className="rounded-xl border border-line overflow-hidden divide-y divide-line bg-panel">
          {shown.map((p) => {
            const pct = p.counts.tasks ? Math.round((100 * p.counts.tasks_done) / p.counts.tasks) : null;
            return (
              <div key={p.id} className="flex items-center gap-4 px-4 py-3 hover:bg-sunken/60">
                <span className="w-1 self-stretch rounded" style={{ background: p.color }} />
                <Link to={`/projects/${p.id}`} className="flex-1 min-w-0" data-testid="project-row">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium truncate">{p.name}</span>
                    <Badge tone={STATUS_TONE[p.status]}>{s[p.status]}</Badge>
                    {p.id === projectId && <Badge tone="accent"><Pin className="size-3" /> {s.current}</Badge>}
                  </div>
                  <div className="text-xs text-muted truncate mt-0.5">{p.description || "—"}</div>
                </Link>
                <div className="hidden md:flex items-center gap-4 text-[11px] text-muted tabular-nums">
                  <span>{p.counts.runs} {s.runsN}</span>
                  <span>{p.counts.files} {s.filesN}</span>
                  <span>{p.counts.reports} {s.reportsN}</span>
                  {pct != null && (
                    <span className="flex items-center gap-1.5">
                      <span className="w-16 h-1.5 rounded bg-sunken overflow-hidden">
                        <span className="block h-full bg-[linear-gradient(90deg,var(--accent),var(--accent-2))]" style={{ width: `${pct}%` }} />
                      </span>
                      {pct} %
                    </span>
                  )}
                </div>
                {p.id !== projectId && <Button size="sm" variant="ghost" onClick={() => setProjectId(p.id)}>{s.setCurrent}</Button>}
              </div>
            );
          })}
        </div>
      )}
      <ProjectForm
        open={open}
        onClose={() => {
          setOpen(false);
          if (sp.get("new")) setSp({});
        }}
        onSubmit={create}
      />
    </div>
  );
}

type TabId = "overview" | "tasks" | "calendar" | "notes" | "runs" | "files" | "backup";

function ProjectDetail() {
  const { id } = useParams();
  const pid = Number(id);
  const s = useStrings(S);
  const { t, lang } = useI18n();
  const { setProjectId, projectId, reloadProjects, toast } = useApp();
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const tab = (sp.get("tab") as TabId) || "overview";
  const [p, setP] = useState<Project | null>(null);
  const [edit, setEdit] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const reload = () => api.get<Project>(`/projects/${pid}`).then(setP).catch((e) => setErr(e.message));
  useEffect(() => {
    reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pid]);
  if (err) return <Empty title={err} action={<Button onClick={() => nav("/projects")}>←</Button>} />;
  if (!p) return <div className="p-10 flex justify-center"><Spinner /></div>;
  const pct = p.counts.tasks ? Math.round((100 * p.counts.tasks_done) / p.counts.tasks) : 0;
  const save = async (d: ProjectDraft) => {
    await api.patch(`/projects/${p.id}`, d).catch((e) => (toast(e.message, "err"), Promise.reject(e)));
    await reload();
    reloadProjects();
  };
  const del = async () => {
    if (!confirm(s.confirmDel)) return;
    await api.del(`/projects/${p.id}`);
    if (projectId === p.id) setProjectId(null);
    await reloadProjects();
    toast(s.deleted, "ok");
    nav("/projects");
  };
  const tabs: { id: TabId; label: string; count?: number }[] = [
    { id: "overview", label: s.overview },
    { id: "tasks", label: s.tasks, count: p.counts.tasks },
    { id: "calendar", label: s.calendar },
    { id: "notes", label: s.notes, count: p.counts.notes },
    { id: "runs", label: s.runs, count: p.counts.runs },
    { id: "files", label: s.files, count: p.counts.files },
    { id: "backup", label: s.backup },
  ];
  return (
    <div className="p-6 max-w-[1300px] mx-auto space-y-5">
      <div>
        <Link to="/projects" className="inline-flex items-center gap-1 text-[11px] text-faint hover:text-accent"><ArrowLeft className="size-3" /> {s.title}</Link>
        <div className="flex flex-wrap items-center gap-3 mt-1">
          <span className="size-3 rounded-full" style={{ background: p.color }} />
          <h2 className="text-xl font-semibold" data-testid="project-name">{p.name}</h2>
          <Badge tone={STATUS_TONE[p.status]}>{s[p.status]}</Badge>
          {p.tags.map((tg) => <Badge key={tg}>#{tg}</Badge>)}
          <div className="ml-auto flex gap-2">
            {projectId === p.id ? <Badge tone="accent"><Pin className="size-3" /> {s.current}</Badge> : <Button size="sm" onClick={() => setProjectId(p.id)}>{s.setCurrent}</Button>}
            <Button size="sm" icon={<Pencil className="size-3.5" />} onClick={() => setEdit(true)}>{t("common.edit")}</Button>
            <Button size="sm" variant="danger" icon={<Trash2 className="size-3.5" />} onClick={del}>{t("common.delete")}</Button>
          </div>
        </div>
        {p.description && <p className="text-sm text-muted mt-1.5 max-w-3xl">{p.description}</p>}
      </div>
      <Tabs value={tab} onChange={(v) => setSp({ tab: v })} tabs={tabs} className="w-fit flex-wrap" />
      <div className="qn-panel p-5">
        {tab === "overview" && (
          <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <div>
              <h3 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint mb-2">{s.objectives}</h3>
              {p.objectives ? <Markdown>{p.objectives}</Markdown> : <p className="text-sm text-muted">{s.noObj}</p>}
            </div>
            <div className="space-y-4">
              <div>
                <h3 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint mb-2">{s.progress}</h3>
                <div className="flex items-center gap-3">
                  <div className="flex-1 h-2 rounded bg-sunken overflow-hidden">
                    <div className="h-full bg-[linear-gradient(90deg,var(--accent),var(--accent-2))]" style={{ width: `${pct}%` }} />
                  </div>
                  <span className="text-sm tabular-nums">{pct} %</span>
                </div>
                <p className="text-xs text-muted mt-1">{p.counts.tasks_done} / {p.counts.tasks} {s.tasksN}</p>
              </div>
              <dl className="grid grid-cols-2 gap-px rounded-lg overflow-hidden border border-line bg-line text-center">
                {([["runs", s.runsN], ["files", s.filesN], ["reports", s.reportsN], ["notes", s.notesN]] as const).map(([k, lab]) => (
                  <div key={k} className="bg-panel py-2.5">
                    <dt className="text-[11px] text-muted">{lab}</dt>
                    <dd className="text-lg font-semibold tabular-nums">{p.counts[k]}</dd>
                  </div>
                ))}
              </dl>
              <p className="text-[11px] text-faint">
                {s.created} {new Date(p.created_at).toLocaleDateString(lang)} · {s.updated} {new Date(p.updated_at).toLocaleString(lang)}
              </p>
            </div>
          </div>
        )}
        {tab === "tasks" && <TasksTab project={p} onChange={reload} />}
        {tab === "calendar" && <CalendarTab projectId={p.id} />}
        {tab === "notes" && <NotesTab project={p} />}
        {tab === "runs" && <RunsTab project={p} />}
        {tab === "files" && <FilesTab project={p} />}
        {tab === "backup" && <BackupTab project={p} />}
      </div>
      <ProjectForm open={edit} initial={p} onClose={() => setEdit(false)} onSubmit={save} />
    </div>
  );
}

export default function ProjectsPage() {
  return (
    <Routes>
      <Route index element={<ProjectList />} />
      <Route path=":id" element={<ProjectDetail />} />
    </Routes>
  );
}
