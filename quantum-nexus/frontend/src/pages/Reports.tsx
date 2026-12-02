/** Générateur de rapports scientifiques : modèles, éditeur Markdown/LaTeX, aperçu en direct, versions, export. */
import Editor, { type OnMount } from "@monaco-editor/react";
import { ArrowLeft, Circle, CircleCheck, Download, FilePlus2, FileText, GitCommitHorizontal, History, Info, Plus, RotateCcw, Trash2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Route, Routes, useNavigate, useParams } from "react-router-dom";
import { editorFontSize, setupMonaco } from "../components/ide/monaco";
import { decodeWarnings } from "../components/reports/directives";
import { InsertModal } from "../components/reports/InsertModal";
import { ReportPreview } from "../components/reports/ReportPreview";
import { Badge, Button, Empty, IconButton, Input, Label, Modal, Select, Spinner, Split } from "../components/ui";
import { useI18n, useStrings } from "../i18n";
import { api } from "../lib/api";
import { useApp } from "../lib/app-state";
import type { I18nText, Report } from "../lib/types";

setupMonaco();

const S = {
  fr: {
    reports: "Rapports", new: "Nouveau rapport", title: "Titre", author: "Auteur", template: "Modèle", language: "Langue", create: "Créer",
    empty: "Aucun rapport", emptyHint: "Créez un rapport à partir d'un modèle universitaire ; insérez figures et tableaux issus de vos simulations sauvegardées.",
    blank: "Vierge", back: "Rapports", insert: "Insérer…", versions: "Versions", commit: "Enregistrer une version", message: "Message de version",
    restore: "Restaurer", noVer: "Aucune version enregistrée.", saved: "enregistré", saving: "enregistrement…", unsaved: "non enregistré",
    exporting: "Export…", pdfEngine: "Moteur PDF", latex: "LaTeX", chromium: "Chromium (HTML+MathML)", nopdf: "aucun (installez LaTeX ou Chromium)",
    repro: "Une annexe de reproductibilité (moteur, version, paramètres, graine) est ajoutée automatiquement à l'export.",
    help: "Aide", confirmDel: "Supprimer ce rapport ?", project: "Projet", none: "—", updated: "modifié",
  },
  en: {
    reports: "Reports", new: "New report", title: "Title", author: "Author", template: "Template", language: "Language", create: "Create",
    empty: "No reports", emptyHint: "Create a report from an academic template; insert figures and tables from your saved simulations.",
    blank: "Blank", back: "Reports", insert: "Insert…", versions: "Versions", commit: "Commit a version", message: "Version message",
    restore: "Restore", noVer: "No saved version.", saved: "saved", saving: "saving…", unsaved: "unsaved",
    exporting: "Exporting…", pdfEngine: "PDF engine", latex: "LaTeX", chromium: "Chromium (HTML+MathML)", nopdf: "none (install LaTeX or Chromium)",
    repro: "A reproducibility appendix (engine, version, parameters, seed) is added automatically on export.",
    help: "Help", confirmDel: "Delete this report?", project: "Project", none: "—", updated: "updated",
  },
};

interface Template {
  id: string;
  label: I18nText;
}

function ReportList() {
  const s = useStrings(S);
  const { L, lang } = useI18n();
  const { projectId, projects, toast } = useApp();
  const nav = useNavigate();
  const [items, setItems] = useState<Report[] | null>(null);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ title: "", author: "", template: "article", language: lang as string });

  const load = useCallback(() => {
    api.get<Report[]>(`/reports${projectId != null ? `?project_id=${projectId}` : ""}`).then(setItems).catch(() => setItems([]));
  }, [projectId]);
  useEffect(load, [load]);
  useEffect(() => {
    api.get<Template[]>("/reports/templates").then(setTemplates).catch(() => {});
    api.get<Record<string, unknown>>("/settings").then((st) => typeof st.author_name === "string" && setForm((f) => ({ ...f, author: f.author || (st.author_name as string) }))).catch(() => {});
  }, []);

  const create = async () => {
    try {
      const r = await api.post<Report>("/reports", { ...form, title: form.title || s.new, project_id: projectId });
      nav(`/reports/${r.id}`);
    } catch (e: any) {
      toast(String(e.message), "err");
    }
  };

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <div className="flex items-center gap-3 mb-5">
        <h2 className="text-lg font-semibold">{s.reports}</h2>
        <Button variant="primary" className="ml-auto" icon={<FilePlus2 className="size-4" />} onClick={() => setOpen(true)}>
          {s.new}
        </Button>
      </div>
      {!items ? (
        <Spinner />
      ) : items.length === 0 ? (
        <div className="qn-panel">
          <Empty icon={<FileText className="size-7" />} title={s.empty} action={<Button variant="primary" icon={<Plus className="size-4" />} onClick={() => setOpen(true)}>{s.new}</Button>}>
            {s.emptyHint}
          </Empty>
        </div>
      ) : (
        <ul className="grid gap-3 md:grid-cols-2">
          {items.map((r) => (
            <li key={r.id} className="qn-panel p-4 flex gap-3 hover:border-line-strong transition-colors">
              <div className="size-10 rounded-lg bg-[linear-gradient(135deg,var(--accent-soft),var(--violet-soft))] flex items-center justify-center shrink-0">
                <FileText className="size-5 text-accent" />
              </div>
              <button className="min-w-0 flex-1 text-left" onClick={() => nav(`/reports/${r.id}`)}>
                <div className="text-sm font-semibold truncate">{r.title}</div>
                <div className="text-xs text-muted mt-0.5 truncate">{r.author || "—"}</div>
                <div className="flex flex-wrap gap-1 mt-2">
                  <Badge>{L(templates.find((t) => t.id === r.template)?.label) || r.template}</Badge>
                  <Badge tone="accent">{r.language.toUpperCase()}</Badge>
                  <Badge>v{r.version}</Badge>
                  {r.project_id && <Badge tone="violet">{projects.find((p) => p.id === r.project_id)?.name ?? `#${r.project_id}`}</Badge>}
                  <span className="text-[11px] text-faint ml-1">{s.updated} {new Date(r.updated_at).toLocaleString()}</span>
                </div>
              </button>
              <IconButton
                label={s.confirmDel}
                className="hover:text-err"
                onClick={async () => {
                  if (!confirm(s.confirmDel)) return;
                  await api.del(`/reports/${r.id}`);
                  load();
                }}
              >
                <Trash2 className="size-4" />
              </IconButton>
            </li>
          ))}
        </ul>
      )}
      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title={s.new}
        footer={
          <>
            <Button variant="ghost" onClick={() => setOpen(false)}>✕</Button>
            <Button variant="primary" onClick={create} data-testid="create-report">{s.create}</Button>
          </>
        }
      >
        <div className="grid gap-3">
          <div>
            <Label htmlFor="r-title">{s.title}</Label>
            <Input id="r-title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} onKeyDown={(e) => e.key === "Enter" && create()} />
          </div>
          <div>
            <Label htmlFor="r-author">{s.author}</Label>
            <Input id="r-author" value={form.author} onChange={(e) => setForm({ ...form, author: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label htmlFor="r-tpl">{s.template}</Label>
              <Select id="r-tpl" value={form.template} onChange={(e) => setForm({ ...form, template: e.target.value })}>
                {templates.map((t) => (
                  <option key={t.id} value={t.id}>{L(t.label)}</option>
                ))}
                <option value="blank">{s.blank}</option>
              </Select>
            </div>
            <div>
              <Label htmlFor="r-lang">{s.language}</Label>
              <Select id="r-lang" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>
                <option value="fr">Français</option>
                <option value="en">English</option>
              </Select>
            </div>
          </div>
        </div>
      </Modal>
    </div>
  );
}

interface Version {
  id: number;
  version: number;
  title: string;
  message: string;
  created_at: string;
}

function ReportEditor() {
  const s = useStrings(S);
  const { id } = useParams();
  const nav = useNavigate();
  const { theme, toast, projects } = useApp();
  const [rep, setRep] = useState<Report | null>(null);
  const [state, setState] = useState<"saved" | "dirty" | "saving">("saved");
  const [insert, setInsert] = useState(false);
  const [verOpen, setVerOpen] = useState(false);
  const [versions, setVersions] = useState<Version[]>([]);
  const [msg, setMsg] = useState("");
  const [exporting, setExporting] = useState<string | null>(null);
  const [caps, setCaps] = useState<{ latex_engine: string | null; chromium: boolean; pdf: boolean } | null>(null);
  const edRef = useRef<Parameters<OnMount>[0] | null>(null);
  const repRef = useRef(rep);
  repRef.current = rep;

  useEffect(() => {
    api.get<Report>(`/reports/${id}`).then(setRep).catch((e) => toast(String(e.message), "err"));
    api.get<typeof caps>("/reports/capabilities").then(setCaps).catch(() => {});
  }, [id, toast]);

  const save = useCallback(async () => {
    const r = repRef.current;
    if (!r) return;
    setState("saving");
    try {
      await api.patch(`/reports/${r.id}`, { title: r.title, author: r.author, content: r.content, language: r.language, project_id: r.project_id });
      setState((st) => (st === "saving" ? "saved" : st));
    } catch (e: any) {
      setState("dirty");
      toast(String(e.message), "err");
    }
  }, [toast]);
  useEffect(() => {
    if (state !== "dirty") return;
    const h = setTimeout(save, 900);
    return () => clearTimeout(h);
  }, [rep, state, save]);

  const upd = (patch: Partial<Report>) => {
    setRep((r) => (r ? { ...r, ...patch } : r));
    setState("dirty");
  };

  const loadVersions = useCallback(() => {
    api.get<Version[]>(`/reports/${id}/versions`).then(setVersions).catch(() => {});
  }, [id]);
  useEffect(() => {
    if (verOpen) loadVersions();
  }, [verOpen, loadVersions]);

  const doInsert = (text: string) => {
    const ed = edRef.current;
    setInsert(false);
    if (ed) {
      const sel = ed.getSelection();
      if (sel) ed.executeEdits("insert", [{ range: sel, text, forceMoveMarkers: true }]);
      ed.focus();
    } else upd({ content: (rep?.content ?? "") + text });
  };

  const exportAs = async (fmt: "md" | "html" | "tex" | "pdf") => {
    if (!rep) return;
    setExporting(fmt);
    try {
      if (state !== "saved") await save();
      const safe = rep.title.replace(/[^\w\-]+/g, "_").slice(0, 60) || "rapport";
      const res = await api.download(`/reports/${rep.id}/render?format=${fmt}&download=true`, `${safe}.${fmt}`, "POST");
      decodeWarnings(res.headers.get("X-Report-Warnings")).forEach((w) => toast(w, "info"));
    } catch (e: any) {
      toast(String(e.message), "err");
    } finally {
      setExporting(null);
    }
  };

  if (!rep) return <div className="p-6"><Spinner /></div>;

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="shrink-0 flex flex-wrap items-center gap-2 px-4 py-2 border-b border-line">
        <IconButton label={s.back} onClick={() => nav("/reports")}>
          <ArrowLeft className="size-4" />
        </IconButton>
        <div className="w-72"><Input aria-label={s.title} className="h-8 font-semibold bg-transparent border-transparent hover:border-line" value={rep.title} onChange={(e) => upd({ title: e.target.value })} /></div>
        <div className="w-44"><Input aria-label={s.author} className="h-8 text-xs bg-transparent border-transparent hover:border-line" placeholder={s.author} value={rep.author} onChange={(e) => upd({ author: e.target.value })} /></div>
        <div className="w-20"><Select aria-label={s.language} className="h-8 text-xs" value={rep.language} onChange={(e) => upd({ language: e.target.value as Report["language"] })}>
          <option value="fr">FR</option>
          <option value="en">EN</option>
        </Select></div>
        <div className="w-44"><Select aria-label={s.project} className="h-8 text-xs" value={rep.project_id ?? ""} onChange={(e) => upd({ project_id: e.target.value ? Number(e.target.value) : null })}>
          <option value="">{s.project} : {s.none}</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>{p.name}</option>
          ))}
        </Select></div>
        {state === "saved" ? (
          <span className="inline-flex items-center gap-1 text-[11px] text-faint"><CircleCheck className="size-3.5 text-ok" />{s.saved}</span>
        ) : (
          <span className="inline-flex items-center gap-1 text-[11px] text-warn"><Circle className="size-3 fill-current" />{state === "saving" ? s.saving : s.unsaved}</span>
        )}
        <Badge>v{rep.version}</Badge>
        <div className="ml-auto flex flex-wrap items-center gap-1.5">
          <Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setInsert(true)} data-testid="open-insert">
            {s.insert}
          </Button>
          <Button size="sm" variant="ghost" icon={<History className="size-3.5" />} onClick={() => setVerOpen(true)}>
            {s.versions}
          </Button>
          <span className="w-px h-5 bg-line mx-1" />
          {(["md", "html", "tex", "pdf"] as const).map((f) => (
            <Button
              key={f}
              size="sm"
              variant={f === "pdf" ? "primary" : "secondary"}
              icon={<Download className="size-3.5" />}
              loading={exporting === f}
              disabled={exporting != null || (f === "pdf" && caps != null && !caps.pdf)}
              onClick={() => exportAs(f)}
              data-testid={`export-${f}`}
            >
              {f.toUpperCase()}
            </Button>
          ))}
        </div>
      </div>
      <div className="shrink-0 flex flex-wrap items-center gap-3 px-4 py-1.5 border-b border-line text-[11px] text-faint">
        <Info className="size-3.5" />
        <span>{s.repro}</span>
        {caps && (
          <span className="ml-auto">
            {s.pdfEngine} : {caps.latex_engine ? `${s.latex} (${caps.latex_engine})` : caps.chromium ? s.chromium : s.nopdf}
          </span>
        )}
      </div>
      <Split
        className="flex-1"
        initial={0.48}
        storageKey="report"
        left={
          <div className="h-full min-h-0" data-testid="report-editor">
            <Editor
              language="markdown"
              theme={theme === "dark" ? "qn-dark" : "qn-light"}
              value={rep.content}
              onMount={(ed, m) => {
                edRef.current = ed;
                ed.addCommand(m.KeyMod.CtrlCmd | m.KeyCode.KeyS, () => save());
              }}
              onChange={(v) => upd({ content: v ?? "" })}
              options={{
                wordWrap: "on",
                fontSize: editorFontSize(),
                fontFamily: "JetBrains Mono Variable, monospace",
                minimap: { enabled: false },
                automaticLayout: true,
                lineNumbers: "on",
                padding: { top: 12 },
                scrollBeyondLastLine: false,
              }}
            />
          </div>
        }
        right={
          <div className="h-full overflow-y-auto p-6 bg-sunken/50 qn-grid-bg">
            <ReportPreview content={rep.content} language={rep.language} title={rep.title} author={rep.author} />
          </div>
        }
      />
      <InsertModal open={insert} onClose={() => setInsert(false)} onInsert={doInsert} />
      <Modal open={verOpen} onClose={() => setVerOpen(false)} title={s.versions}>
        <div className="flex gap-2 mb-4">
          <Input aria-label={s.message} placeholder={s.message} value={msg} onChange={(e) => setMsg(e.target.value)} />
          <Button
            variant="primary"
            icon={<GitCommitHorizontal className="size-4" />}
            onClick={async () => {
              await save();
              await api.post(`/reports/${rep.id}/versions`, { message: msg });
              setRep((r) => (r ? { ...r, version: r.version + 1 } : r));
              setMsg("");
              loadVersions();
            }}
          >
            {s.commit}
          </Button>
        </div>
        {versions.length === 0 ? (
          <p className="text-xs text-faint">{s.noVer}</p>
        ) : (
          <ul className="divide-y divide-line">
            {versions.map((v) => (
              <li key={v.id} className="flex items-center gap-2 py-2 text-xs">
                <Badge>v{v.version}</Badge>
                <span className="truncate">{v.message || v.title}</span>
                <span className="text-faint">{new Date(v.created_at).toLocaleString()}</span>
                <Button
                  size="sm"
                  variant="ghost"
                  className="ml-auto"
                  icon={<RotateCcw className="size-3.5" />}
                  onClick={async () => {
                    const r = await api.post<Report>(`/reports/${rep.id}/versions/${v.version}/restore`);
                    setRep(r);
                    setState("saved");
                    loadVersions();
                  }}
                >
                  {s.restore}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Modal>
    </div>
  );
}

export default function ReportsPage() {
  return (
    <Routes>
      <Route index element={<ReportList />} />
      <Route path=":id" element={<ReportEditor />} />
    </Routes>
  );
}
