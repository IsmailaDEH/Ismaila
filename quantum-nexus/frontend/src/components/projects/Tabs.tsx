/** Onglets du détail d'un projet : tâches, calendrier, notes, simulations, fichiers/versions, sauvegarde. */
import { ArchiveRestore, ChevronLeft, ChevronRight, Download, FileCode2, History, Pencil, Plus, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useI18n, useStrings } from "../../i18n";
import { api } from "../../lib/api";
import { useApp } from "../../lib/app-state";
import type { Project, ProjectFile, RunSummary, Task } from "../../lib/types";
import { Markdown } from "../Markdown";
import { Badge, Button, Empty, fmt, IconButton, Input, Label, Modal, Select, Spinner, Textarea } from "../ui";
import { CompareTable } from "../../pages/Simulations";

const S = {
  fr: {
    addTask: "Ajouter",
    taskTitle: "Nouvelle tâche…",
    todo: "À faire", doing: "En cours", done: "Terminé",
    task: "tâche", goal: "objectif", milestone: "jalon", event: "événement",
    prio: "Priorité", due: "Échéance", kind: "Type", desc: "Description",
    noTasks: "Aucune tâche.",
    editTask: "Modifier la tâche",
    months: "janvier,février,mars,avril,mai,juin,juillet,août,septembre,octobre,novembre,décembre",
    days: "lun,mar,mer,jeu,ven,sam,dim",
    today: "Aujourd'hui",
    allProjects: "Tous les projets",
    newNote: "Nouvelle note",
    noNotes: "Aucune note de recherche.",
    noteTitle: "Titre",
    preview: "Aperçu",
    noRuns: "Aucune simulation enregistrée dans ce projet.",
    compare: "Comparer",
    open: "Ouvrir",
    noFiles: "Aucun fichier.",
    openIde: "Ouvrir dans l'IDE",
    versions: "Versions",
    restore: "Restaurer",
    noVersions: "Aucune version antérieure.",
    restored: "Version restaurée",
    exportP: "Exporter ce projet (ZIP)",
    exportHint: "Archive complète : tâches, notes, fichiers et leurs versions, simulations (paramètres, graines, résultats), notebooks, rapports.",
    importP: "Importer un projet (ZIP)",
    backup: "Sauvegarde complète de l'application",
    backupHint: "Tous les projets, la bibliothèque et les réglages. La restauration est additive : rien n'est supprimé.",
    restoreB: "Restaurer une sauvegarde",
    imported: "Import réussi",
    del: "Supprimer ?",
  },
  en: {
    addTask: "Add",
    taskTitle: "New task…",
    todo: "To do", doing: "In progress", done: "Done",
    task: "task", goal: "goal", milestone: "milestone", event: "event",
    prio: "Priority", due: "Due", kind: "Kind", desc: "Description",
    noTasks: "No tasks.",
    editTask: "Edit task",
    months: "January,February,March,April,May,June,July,August,September,October,November,December",
    days: "Mon,Tue,Wed,Thu,Fri,Sat,Sun",
    today: "Today",
    allProjects: "All projects",
    newNote: "New note",
    noNotes: "No research notes.",
    noteTitle: "Title",
    preview: "Preview",
    noRuns: "No saved simulation in this project.",
    compare: "Compare",
    open: "Open",
    noFiles: "No files.",
    openIde: "Open in IDE",
    versions: "Versions",
    restore: "Restore",
    noVersions: "No earlier version.",
    restored: "Version restored",
    exportP: "Export this project (ZIP)",
    exportHint: "Complete archive: tasks, notes, files and their versions, simulations (parameters, seeds, results), notebooks, reports.",
    importP: "Import a project (ZIP)",
    backup: "Full application backup",
    backupHint: "All projects, the library and settings. Restore is additive: nothing is deleted.",
    restoreB: "Restore a backup",
    imported: "Import successful",
    del: "Delete?",
  },
};

const STATUS: Task["status"][] = ["todo", "doing", "done"];
const KINDS: Task["kind"][] = ["task", "goal", "milestone", "event"];
const KIND_TONE: Record<string, "neutral" | "accent" | "violet" | "warn"> = { task: "neutral", goal: "accent", milestone: "violet", event: "warn" };

// ----------------------------------------------------------------------------- tâches
export function TasksTab({ project, onChange }: { project: Project; onChange: () => void }) {
  const s = useStrings(S);
  const { toast } = useApp();
  const [tasks, setTasks] = useState<Task[] | null>(null);
  const [title, setTitle] = useState("");
  const [kind, setKind] = useState<Task["kind"]>("task");
  const [due, setDue] = useState("");
  const [edit, setEdit] = useState<Task | null>(null);
  const reload = useCallback(() => api.get<Task[]>(`/projects/${project.id}/tasks`).then(setTasks), [project.id]);
  useEffect(() => {
    reload();
  }, [reload]);
  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    try {
      await api.post(`/projects/${project.id}/tasks`, { title: title.trim(), kind, due_date: due || null });
      setTitle("");
      setDue("");
      await reload();
      onChange();
    } catch (er: any) {
      toast(er.message, "err");
    }
  };
  const patch = async (t: Task, body: Partial<Task>) => {
    await api.patch(`/tasks/${t.id}`, body).catch((e) => toast(e.message, "err"));
    await reload();
    onChange();
  };
  const today = new Date().toISOString().slice(0, 10);
  if (!tasks) return <Spinner />;
  return (
    <div className="space-y-4">
      <form onSubmit={add} className="flex flex-wrap gap-2 items-end">
        <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder={s.taskTitle} className="flex-1! min-w-56 w-auto!" aria-label={s.taskTitle} data-testid="task-title" />
        <Select value={kind} onChange={(e) => setKind(e.target.value as Task["kind"])} className="w-36!" aria-label={s.kind}>
          {KINDS.map((k) => <option key={k} value={k}>{s[k]}</option>)}
        </Select>
        <Input type="date" value={due} onChange={(e) => setDue(e.target.value)} className="w-40!" aria-label={s.due} />
        <Button type="submit" variant="primary" icon={<Plus className="size-4" />} disabled={!title.trim()}>{s.addTask}</Button>
      </form>
      <div className="grid gap-3 md:grid-cols-3">
        {STATUS.map((st) => {
          const col = tasks.filter((t) => t.status === st);
          return (
            <div
              key={st}
              className="rounded-xl border border-line bg-sunken/50 p-2 min-h-40"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                const id = Number(e.dataTransfer.getData("text/task"));
                const t = tasks.find((x) => x.id === id);
                if (t && t.status !== st) patch(t, { status: st });
              }}
            >
              <div className="flex items-center justify-between px-1.5 pb-2 text-xs font-semibold text-muted">
                {s[st]} <span className="text-faint font-normal">{col.length}</span>
              </div>
              <ul className="space-y-1.5">
                {col.map((t) => (
                  <li
                    key={t.id}
                    draggable
                    onDragStart={(e) => e.dataTransfer.setData("text/task", String(t.id))}
                    className="group rounded-lg border border-line bg-panel px-2.5 py-2 text-xs cursor-grab"
                  >
                    <div className="flex items-start gap-2">
                      <input
                        type="checkbox"
                        aria-label="done"
                        checked={t.status === "done"}
                        onChange={(e) => patch(t, { status: e.target.checked ? "done" : "todo" })}
                        className="mt-0.5"
                      />
                      <span className={`flex-1 ${t.status === "done" ? "line-through text-muted" : ""}`}>{t.title}</span>
                      <IconButton label="edit" className="size-6 opacity-0 group-hover:opacity-100 focus:opacity-100" onClick={() => setEdit(t)}>
                        <Pencil className="size-3" />
                      </IconButton>
                    </div>
                    <div className="flex items-center gap-1.5 mt-1.5 pl-5">
                      <Badge tone={KIND_TONE[t.kind]}>{s[t.kind]}</Badge>
                      {t.priority === 1 && <Badge tone="err">P1</Badge>}
                      {t.due_date && <span className={`font-mono text-[10.5px] ${t.status !== "done" && t.due_date < today ? "text-err" : "text-faint"}`}>{t.due_date}</span>}
                      <Select
                        aria-label="status"
                        value={t.status}
                        onChange={(e) => patch(t, { status: e.target.value as Task["status"] })}
                        className="ml-auto h-6 w-24! text-[10.5px] px-1.5 md:hidden"
                      >
                        {STATUS.map((x) => <option key={x} value={x}>{s[x]}</option>)}
                      </Select>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </div>
      {!tasks.length && <p className="text-xs text-muted">{s.noTasks}</p>}
      <TaskEditor task={edit} onClose={() => setEdit(null)} onSaved={() => (reload(), onChange())} />
    </div>
  );
}

function TaskEditor({ task, onClose, onSaved }: { task: Task | null; onClose: () => void; onSaved: () => void }) {
  const s = useStrings(S);
  const { t, } = useI18n();
  const { toast } = useApp();
  const [d, setD] = useState<Task | null>(task);
  useEffect(() => setD(task), [task]);
  if (!d) return null;
  const save = async () => {
    try {
      await api.patch(`/tasks/${d.id}`, { title: d.title, kind: d.kind, status: d.status, priority: d.priority, due_date: d.due_date || null, description: d.description });
      onSaved();
      onClose();
    } catch (e: any) {
      toast(e.message, "err");
    }
  };
  const del = async () => {
    if (!confirm(s.del)) return;
    await api.del(`/tasks/${d.id}`);
    onSaved();
    onClose();
  };
  return (
    <Modal
      open={!!task}
      onClose={onClose}
      title={s.editTask}
      footer={
        <>
          <Button variant="danger" icon={<Trash2 className="size-4" />} onClick={del} className="mr-auto">{t("common.delete")}</Button>
          <Button variant="ghost" onClick={onClose}>{t("common.cancel")}</Button>
          <Button variant="primary" onClick={save}>{t("common.save")}</Button>
        </>
      }
    >
      <div className="space-y-3">
        <Input value={d.title} onChange={(e) => setD({ ...d, title: e.target.value })} aria-label="title" />
        <div className="grid grid-cols-2 gap-3">
          <div><Label>{s.kind}</Label><Select value={d.kind} onChange={(e) => setD({ ...d, kind: e.target.value as Task["kind"] })}>{KINDS.map((k) => <option key={k} value={k}>{s[k]}</option>)}</Select></div>
          <div><Label>Status</Label><Select value={d.status} onChange={(e) => setD({ ...d, status: e.target.value as Task["status"] })}>{STATUS.map((k) => <option key={k} value={k}>{s[k]}</option>)}</Select></div>
          <div><Label>{s.prio}</Label><Select value={d.priority} onChange={(e) => setD({ ...d, priority: Number(e.target.value) })}>{[1, 2, 3].map((p) => <option key={p} value={p}>P{p}</option>)}</Select></div>
          <div><Label>{s.due}</Label><Input type="date" value={d.due_date || ""} onChange={(e) => setD({ ...d, due_date: e.target.value || null })} /></div>
        </div>
        <div><Label>{s.desc}</Label><Textarea rows={4} value={d.description} onChange={(e) => setD({ ...d, description: e.target.value })} /></div>
      </div>
    </Modal>
  );
}

// ----------------------------------------------------------------------------- calendrier
export function CalendarTab({ projectId }: { projectId?: number }) {
  const s = useStrings(S);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [all, setAll] = useState(!projectId);
  const [cur, setCur] = useState(() => {
    const d = new Date();
    return new Date(d.getFullYear(), d.getMonth(), 1);
  });
  useEffect(() => {
    api.get<Task[]>("/tasks").then(setTasks);
  }, []);
  const shown = tasks.filter((t) => t.due_date && (all || t.project_id === projectId));
  const months = s.months.split(",");
  const y = cur.getFullYear();
  const m = cur.getMonth();
  const startOffset = (new Date(y, m, 1).getDay() + 6) % 7;
  const nDays = new Date(y, m + 1, 0).getDate();
  const cells = Array.from({ length: Math.ceil((startOffset + nDays) / 7) * 7 }, (_, i) => i - startOffset + 1);
  const iso = (d: number) => `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  const today = new Date().toISOString().slice(0, 10);
  return (
    <div className="space-y-3" data-testid="calendar">
      <div className="flex items-center gap-2">
        <IconButton label="previous month" onClick={() => setCur(new Date(y, m - 1, 1))}><ChevronLeft className="size-4" /></IconButton>
        <h3 className="text-sm font-semibold w-44 text-center capitalize">{months[m]} {y}</h3>
        <IconButton label="next month" onClick={() => setCur(new Date(y, m + 1, 1))}><ChevronRight className="size-4" /></IconButton>
        <Button size="sm" variant="ghost" onClick={() => { const d = new Date(); setCur(new Date(d.getFullYear(), d.getMonth(), 1)); }}>{s.today}</Button>
        {projectId && (
          <label className="ml-auto flex items-center gap-2 text-xs text-muted">
            <input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} /> {s.allProjects}
          </label>
        )}
      </div>
      <div className="grid grid-cols-7 gap-px rounded-xl overflow-hidden border border-line bg-line text-xs">
        {s.days.split(",").map((d) => (
          <div key={d} className="bg-sunken px-2 py-1.5 text-muted font-medium capitalize">{d}</div>
        ))}
        {cells.map((d, i) => {
          const inMonth = d >= 1 && d <= nDays;
          const items = inMonth ? shown.filter((t) => t.due_date === iso(d)) : [];
          return (
            <div key={i} className={`bg-panel min-h-24 p-1.5 ${inMonth ? "" : "opacity-40"}`}>
              {inMonth && (
                <div className={`text-[11px] mb-1 ${iso(d) === today ? "inline-flex size-5 items-center justify-center rounded-full bg-accent text-white" : "text-faint"}`}>{d}</div>
              )}
              <div className="space-y-0.5">
                {items.map((t) => (
                  <Link
                    key={t.id}
                    to={`/projects/${t.project_id}?tab=tasks`}
                    title={`${t.title} — ${t.project_name}`}
                    className={`block truncate rounded px-1 py-0.5 text-[10.5px] border-l-2 bg-sunken hover:bg-[var(--accent-soft)] ${t.status === "done" ? "line-through text-muted" : ""}`}
                    style={{ borderColor: t.project_color || "var(--accent)" }}
                  >
                    {t.title}
                  </Link>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ----------------------------------------------------------------------------- notes
interface Note { id: number; title: string; content: string; tags: string[]; updated_at: string }

export function NotesTab({ project }: { project: Project }) {
  const s = useStrings(S);
  const { t } = useI18n();
  const { toast } = useApp();
  const [notes, setNotes] = useState<Note[] | null>(null);
  const [sel, setSel] = useState<Note | null>(null);
  const [preview, setPreview] = useState(true);
  const reload = useCallback(() => api.get<Note[]>(`/notes?project_id=${project.id}`).then((n) => { setNotes(n); return n; }), [project.id]);
  useEffect(() => {
    reload();
  }, [reload]);
  const create = async () => {
    const n = await api.post<Note>(`/notes?project_id=${project.id}`, { title: s.newNote, content: "" });
    await reload();
    setSel(n);
    setPreview(false);
  };
  const save = async () => {
    if (!sel) return;
    await api.patch(`/notes/${sel.id}`, { title: sel.title, content: sel.content, tags: sel.tags }).then(() => toast(t("common.saved"), "ok")).catch((e) => toast(e.message, "err"));
    reload();
  };
  if (!notes) return <Spinner />;
  return (
    <div className="grid gap-4 md:grid-cols-[240px_minmax(0,1fr)] min-h-80">
      <div className="space-y-2">
        <Button size="sm" icon={<Plus className="size-4" />} onClick={create} className="w-full">{s.newNote}</Button>
        <ul className="space-y-0.5">
          {notes.map((n) => (
            <li key={n.id}>
              <button onClick={() => { setSel(n); setPreview(true); }} className={`w-full text-left px-2.5 py-1.5 rounded-md text-xs ${sel?.id === n.id ? "bg-[var(--accent-soft)]" : "hover:bg-sunken"}`}>
                <div className="truncate font-medium">{n.title || "—"}</div>
                <div className="text-[10.5px] text-faint">{new Date(n.updated_at).toLocaleDateString()}</div>
              </button>
            </li>
          ))}
        </ul>
        {!notes.length && <p className="text-xs text-muted">{s.noNotes}</p>}
      </div>
      {sel ? (
        <div className="space-y-2 min-w-0">
          <div className="flex gap-2">
            <Input value={sel.title} onChange={(e) => setSel({ ...sel, title: e.target.value })} aria-label={s.noteTitle} />
            <Button size="md" variant={preview ? "secondary" : "ghost"} onClick={() => setPreview((p) => !p)}>{preview ? t("common.edit") : s.preview}</Button>
            <Button variant="primary" onClick={save}>{t("common.save")}</Button>
            <IconButton label={t("common.delete")} onClick={async () => { if (confirm(s.del)) { await api.del(`/notes/${sel.id}`); setSel(null); reload(); } }}>
              <Trash2 className="size-4" />
            </IconButton>
          </div>
          {preview ? (
            <div className="rounded-lg border border-line p-4 min-h-64"><Markdown>{sel.content || "*—*"}</Markdown></div>
          ) : (
            <Textarea rows={16} className="font-mono text-xs" value={sel.content} onChange={(e) => setSel({ ...sel, content: e.target.value })} placeholder="# Notes  — $E = mc^2$" />
          )}
        </div>
      ) : (
        <Empty title={s.noNotes} />
      )}
    </div>
  );
}

// ----------------------------------------------------------------------------- simulations
export function RunsTab({ project }: { project: Project }) {
  const s = useStrings(S);
  const { L } = useI18n();
  const { toast } = useApp();
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [sel, setSel] = useState<number[]>([]);
  const [cmp, setCmp] = useState<any>(null);
  useEffect(() => {
    api.get<RunSummary[]>(`/runs?project_id=${project.id}`).then(setRuns);
  }, [project.id]);
  if (!runs) return <Spinner />;
  if (!runs.length) return <Empty title={s.noRuns} action={<Link to="/simulations" className="text-xs text-accent">→ /simulations</Link>} />;
  return (
    <div className="space-y-3">
      <Button size="sm" disabled={sel.length < 2} onClick={() => api.post("/runs/compare", { ids: sel }).then(setCmp).catch((e) => toast(e.message, "err"))}>
        {s.compare} ({sel.length})
      </Button>
      <div className="overflow-x-auto rounded-lg border border-line">
        <table className="w-full text-xs">
          <thead className="bg-sunken text-muted text-left">
            <tr>
              <th className="w-8" />
              <th className="px-2 py-2 font-medium">#</th>
              <th className="px-2 py-2 font-medium">Nom / Name</th>
              <th className="px-2 py-2 font-medium">Modèle / Model</th>
              <th className="px-2 py-2 font-medium">Seed</th>
              <th className="px-2 py-2 font-medium">Résumé / Summary</th>
              <th className="px-2 py-2 font-medium">✓</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {runs.map((r) => {
              const first = Object.entries(r.scalars).slice(0, 2);
              return (
                <tr key={r.id} className="border-t border-line/60">
                  <td className="px-2"><input type="checkbox" aria-label={`select ${r.id}`} checked={sel.includes(r.id)} onChange={(e) => setSel((x) => (e.target.checked ? [...x, r.id] : x.filter((i) => i !== r.id)))} /></td>
                  <td className="px-2 py-1.5 font-mono text-faint">{r.id}</td>
                  <td className="px-2 py-1.5">{r.name}</td>
                  <td className="px-2 py-1.5 font-mono">{r.simulation}</td>
                  <td className="px-2 py-1.5 font-mono">{r.seed}</td>
                  <td className="px-2 py-1.5 text-muted">{first.map(([k, v]) => `${L(v.label) || k} = ${fmt(v.value)} ${v.unit || ""}`).join(" · ")}</td>
                  <td className="px-2 py-1.5">{r.all_checks_passed == null ? "—" : r.all_checks_passed ? "✔" : "✘"}</td>
                  <td className="px-2 py-1.5"><Link className="text-accent" to={`/simulations/${r.simulation}?run=${r.id}`}>{s.open}</Link></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <Modal open={!!cmp} onClose={() => setCmp(null)} title={s.compare} wide footer={<Button onClick={() => setCmp(null)}>OK</Button>}>
        {cmp && <CompareTable data={cmp} />}
      </Modal>
    </div>
  );
}

// ----------------------------------------------------------------------------- fichiers + versions
interface Version { id: number; version: number; content: string; created_at: string }

export function FilesTab({ project }: { project: Project }) {
  const s = useStrings(S);
  const { toast } = useApp();
  const [files, setFiles] = useState<ProjectFile[] | null>(null);
  const [sel, setSel] = useState<ProjectFile | null>(null);
  const [versions, setVersions] = useState<Version[] | null>(null);
  const [view, setView] = useState<Version | null>(null);
  const reload = useCallback(() => api.get<ProjectFile[]>(`/projects/${project.id}/files`).then(setFiles), [project.id]);
  useEffect(() => {
    reload();
  }, [reload]);
  useEffect(() => {
    setVersions(null);
    setView(null);
    if (sel) api.get<Version[]>(`/files/${sel.id}/versions`).then(setVersions);
  }, [sel]);
  const restore = async (v: Version) => {
    if (!sel) return;
    const f = await api.post<ProjectFile>(`/files/${sel.id}/restore/${v.version}`);
    toast(`${s.restored} (v${v.version})`, "ok");
    await reload();
    setSel(f);
  };
  if (!files) return <Spinner />;
  return (
    <div className="grid gap-4 md:grid-cols-[260px_minmax(0,1fr)]">
      <ul className="space-y-0.5">
        {files.map((f) => (
          <li key={f.id}>
            <button onClick={() => setSel(f)} className={`w-full flex items-center gap-2 text-left px-2.5 py-1.5 rounded-md text-xs ${sel?.id === f.id ? "bg-[var(--accent-soft)]" : "hover:bg-sunken"}`}>
              <FileCode2 className="size-3.5 text-accent" />
              <span className="font-mono truncate flex-1">{f.path}</span>
              <span className="text-faint">v{f.version}</span>
            </button>
          </li>
        ))}
        {!files.length && <p className="text-xs text-muted">{s.noFiles}</p>}
      </ul>
      {sel ? (
        <div className="space-y-3 min-w-0">
          <div className="flex items-center gap-2">
            <span className="font-mono text-sm">{sel.path}</span>
            <Badge>v{sel.version}</Badge>
            <Link to={`/ide?project=${project.id}&file=${sel.id}`} className="ml-auto text-xs text-accent hover:underline">{s.openIde} →</Link>
          </div>
          <h4 className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-faint"><History className="size-3.5" /> {s.versions}</h4>
          {versions == null ? <Spinner /> : versions.length ? (
            <ul className="divide-y divide-line rounded-lg border border-line">
              {versions.map((v) => (
                <li key={v.id} className="flex items-center gap-3 px-3 py-1.5 text-xs">
                  <span className="font-mono">v{v.version}</span>
                  <span className="text-muted">{new Date(v.created_at).toLocaleString()}</span>
                  <span className="text-faint">{v.content.split("\n").length} lignes/lines</span>
                  <Button size="sm" variant="ghost" className="ml-auto" onClick={() => setView(view?.id === v.id ? null : v)}>{view?.id === v.id ? "−" : "👁"}</Button>
                  <Button size="sm" onClick={() => restore(v)}>{s.restore}</Button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-muted">{s.noVersions}</p>
          )}
          <pre className="rounded-lg border border-line bg-sunken p-3 text-[11px] font-mono overflow-auto max-h-80">{(view ?? sel).content}</pre>
        </div>
      ) : (
        <Empty title={files.length ? "←" : s.noFiles} />
      )}
    </div>
  );
}

// ----------------------------------------------------------------------------- sauvegarde
export function BackupTab({ project }: { project: Project }) {
  const s = useStrings(S);
  const { toast, reloadProjects } = useApp();
  const nav = useNavigate();
  const imp = useRef<HTMLInputElement>(null);
  const rst = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const safe = useMemo(() => project.name.replace(/[^\w-]+/g, "_"), [project.name]);
  const doImport = async (f: File | undefined, kind: "import" | "restore") => {
    if (!f) return;
    setBusy(kind);
    try {
      const r: any = await api.upload(kind === "import" ? "/projects/import" : "/restore", f);
      toast(s.imported, "ok");
      await reloadProjects();
      if (kind === "import" && r.id) nav(`/projects/${r.id}`);
    } catch (e: any) {
      toast(e.message, "err");
    } finally {
      setBusy(null);
    }
  };
  return (
    <div className="grid gap-4 md:grid-cols-2 max-w-4xl">
      <div className="rounded-xl border border-line p-4 space-y-2">
        <h4 className="text-sm font-semibold">{s.exportP}</h4>
        <p className="text-xs text-muted">{s.exportHint}</p>
        <div className="flex flex-wrap gap-2 pt-1">
          <Button icon={<Download className="size-4" />} onClick={() => api.download(`/projects/${project.id}/export`, `quantum-nexus_${safe}.zip`).catch((e) => toast(e.message, "err"))}>ZIP</Button>
          <Button icon={<Upload className="size-4" />} loading={busy === "import"} onClick={() => imp.current?.click()}>{s.importP}</Button>
          <input ref={imp} type="file" accept=".zip,.json" hidden onChange={(e) => doImport(e.target.files?.[0], "import")} />
        </div>
      </div>
      <div className="rounded-xl border border-line p-4 space-y-2">
        <h4 className="text-sm font-semibold">{s.backup}</h4>
        <p className="text-xs text-muted">{s.backupHint}</p>
        <div className="flex flex-wrap gap-2 pt-1">
          <Button icon={<Download className="size-4" />} onClick={() => api.download("/backup", `quantum-nexus-backup.zip`).catch((e) => toast(e.message, "err"))}>Backup</Button>
          <Button icon={<ArchiveRestore className="size-4" />} loading={busy === "restore"} onClick={() => rst.current?.click()}>{s.restoreB}</Button>
          <input ref={rst} type="file" accept=".zip,.json" hidden onChange={(e) => doImport(e.target.files?.[0], "restore")} />
        </div>
      </div>
    </div>
  );
}
