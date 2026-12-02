/** IDE scientifique : explorateur, éditeur Monaco local, exécution isolée, figures, historique, notebooks. */
import Editor, { type OnMount } from "@monaco-editor/react";
import clsx from "clsx";
import { BookOpen, Circle, CircleCheck, Code2, FolderPlus, NotebookPen, Play, Save, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AssistantDrawer } from "../components/assistant/AssistantDrawer";
import { BottomTabs, ConsoleView, FigureGallery, HistoryList, VersionsList, type ExecRecord, type PanelTab } from "../components/ide/BottomPanel";
import { ExamplesModal, type Example } from "../components/ide/ExamplesModal";
import { FileExplorer } from "../components/ide/FileExplorer";
import { backendLanguage, editorFontSize, languageOf, setupMonaco } from "../components/ide/monaco";
import { Notebooks } from "../components/ide/Notebooks";
import { Badge, Button, KeyHint, Split, Tabs } from "../components/ui";
import { useI18n, useStrings } from "../i18n";
import { api } from "../lib/api";
import { useApp } from "../lib/app-state";
import type { ExecResult, Project, ProjectFile } from "../lib/types";

setupMonaco();

const S = {
  fr: {
    editor: "Éditeur", notebooks: "Notebooks", run: "Exécuter", examples: "Exemples", snapshot: "Instantané (Ctrl+S)",
    saved: "enregistré", unsaved: "modifications non enregistrées", saving: "enregistrement…",
    scratch: "Brouillon (non rattaché à un projet)", scratchHint: "Sans projet, le code est conservé dans ce navigateur et exécuté dans le bac à sable. Créez un projet pour gérer fichiers, versions et historique.",
    createProject: "Créer un projet", noFile: "Sélectionnez ou créez un fichier.", snapOk: "Instantané enregistré (version archivée)",
    sandbox: "Bac à sable : processus isolé, limites CPU/mémoire, sans réseau ni accès aux fichiers personnels.",
    newProjectName: "Mon projet scientifique", opened: "Exemple ouvert",
  },
  en: {
    editor: "Editor", notebooks: "Notebooks", run: "Run", examples: "Examples", snapshot: "Snapshot (Ctrl+S)",
    saved: "saved", unsaved: "unsaved changes", saving: "saving…",
    scratch: "Scratch buffer (no project)", scratchHint: "Without a project, code is kept in this browser and run in the sandbox. Create a project to manage files, versions and history.",
    createProject: "Create a project", noFile: "Select or create a file.", snapOk: "Snapshot saved (version archived)",
    sandbox: "Sandbox: isolated process, CPU/memory limits, no network or access to personal files.",
    newProjectName: "My scientific project", opened: "Example opened",
  },
};

const SCRATCH_KEY = "qn.ide.scratch";
const DEFAULT_SCRATCH = `import numpy as np
import matplotlib.pyplot as plt

t = np.linspace(0, 10, 500)
plt.plot(t, np.exp(-0.3 * t) * np.cos(2 * t))
plt.xlabel("t [s]"); plt.ylabel("x(t)"); plt.title("Oscillateur amorti")
plt.show()
print("max |x| =", np.abs(np.exp(-0.3 * t) * np.cos(2 * t)).max())
`;

type SaveState = "saved" | "dirty" | "saving";

export default function IDEPage() {
  const s = useStrings(S);
  const { lang } = useI18n();
  const { theme, projectId, setProjectId, toast, reloadProjects } = useApp();
  const [params, setParams] = useSearchParams();
  const nav = useNavigate();
  const [mode, setMode] = useState<"editor" | "notebooks">(params.get("mode") === "notebooks" ? "notebooks" : "editor");
  const [files, setFiles] = useState<ProjectFile[]>([]);
  const [active, setActive] = useState<ProjectFile | null>(null);
  const [code, setCode] = useState<string>("");
  const [saveState, setSaveState] = useState<SaveState>("saved");
  const [result, setResult] = useState<ExecResult | null>(null);
  const [running, setRunning] = useState(false);
  const [tab, setTab] = useState<PanelTab>("console");
  const [histKey, setHistKey] = useState(0);
  const [verKey, setVerKey] = useState(0);
  const [examples, setExamples] = useState(false);
  const [drawer, setDrawer] = useState<Record<string, unknown> | null>(null);
  const codeRef = useRef(code);
  codeRef.current = code;
  const activeRef = useRef(active);
  activeRef.current = active;

  // Projet demandé par l'URL
  useEffect(() => {
    const p = params.get("project");
    if (p && Number(p) !== projectId) setProjectId(Number(p));
  }, [params, projectId, setProjectId]);

  // Charger les fichiers du projet
  const loadFiles = useCallback(
    async (selectId?: number | null) => {
      if (projectId == null) {
        setFiles([]);
        setActive(null);
        let sc = DEFAULT_SCRATCH;
        try {
          sc = localStorage.getItem(SCRATCH_KEY) ?? DEFAULT_SCRATCH;
        } catch {
          /* ignore */
        }
        setCode(sc);
        return;
      }
      try {
        const fs = await api.get<ProjectFile[]>(`/projects/${projectId}/files`);
        setFiles(fs);
        const want = selectId ?? (params.get("file") ? Number(params.get("file")) : activeRef.current?.id);
        const f = fs.find((x) => x.id === want) ?? fs.find((x) => x.path === "main.py") ?? fs.find((x) => x.path.endsWith(".py")) ?? fs[0] ?? null;
        setActive(f);
        setCode(f?.content ?? "");
        setSaveState("saved");
      } catch (e: any) {
        toast(String(e.message), "err");
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [projectId],
  );
  useEffect(() => {
    loadFiles();
  }, [loadFiles]);

  // Sauvegarde automatique (anti-rebond)
  const persist = useCallback(
    async (snapshot = false) => {
      const f = activeRef.current;
      if (!f) {
        try {
          localStorage.setItem(SCRATCH_KEY, codeRef.current);
        } catch {
          /* ignore */
        }
        setSaveState("saved");
        return;
      }
      setSaveState("saving");
      try {
        const upd = await api.patch<ProjectFile>(`/files/${f.id}`, { content: codeRef.current, snapshot });
        setFiles((fs) => fs.map((x) => (x.id === upd.id ? upd : x)));
        setActive((a) => (a && a.id === upd.id ? { ...upd } : a));
        setSaveState(codeRef.current === upd.content ? "saved" : "dirty");
        setVerKey((k) => k + 1);
        if (snapshot) toast(s.snapOk, "ok");
      } catch (e: any) {
        setSaveState("dirty");
        toast(String(e.message), "err");
      }
    },
    [toast, s.snapOk],
  );
  useEffect(() => {
    if (saveState !== "dirty") return;
    const h = setTimeout(() => persist(false), 1000);
    return () => clearTimeout(h);
  }, [code, saveState, persist]);

  const runCode = useCallback(async () => {
    setRunning(true);
    setTab("console");
    try {
      if (activeRef.current && saveState !== "saved") await persist(false);
      const r = await api.post<ExecResult>("/sandbox/run", {
        code: codeRef.current,
        project_id: projectId,
        file_id: activeRef.current?.id ?? null,
      });
      setResult(r);
      if (r.figure_urls.length && r.status === "ok") setTab("figures");
      setHistKey((k) => k + 1);
    } catch (e: any) {
      toast(String(e.message), "err");
    } finally {
      setRunning(false);
    }
  }, [projectId, persist, saveState, toast]);
  const runRef = useRef(runCode);
  runRef.current = runCode;
  const persistRef = useRef(persist);
  persistRef.current = persist;

  const onMount: OnMount = (ed, m) => {
    ed.addCommand(m.KeyMod.CtrlCmd | m.KeyCode.Enter, () => runRef.current());
    ed.addCommand(m.KeyMod.CtrlCmd | m.KeyCode.KeyS, () => persistRef.current(true));
  };

  // Ctrl+Entrée / Ctrl+S hors de l'éditeur aussi
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (mode !== "editor" || !(e.ctrlKey || e.metaKey)) return;
      if (e.key === "Enter") {
        e.preventDefault();
        runRef.current();
      } else if (e.key.toLowerCase() === "s") {
        e.preventDefault();
        persistRef.current(true);
      }
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [mode]);

  const openFile = async (f: ProjectFile) => {
    if (saveState !== "saved") await persist(false);
    setActive(f);
    setCode(f.content);
    setSaveState("saved");
    setParams((p) => {
      p.set("file", String(f.id));
      return p;
    }, { replace: true });
  };

  const createFile = async (path: string, content = "") => {
    if (projectId == null) return;
    try {
      const f = await api.post<ProjectFile>(`/projects/${projectId}/files`, { path, content, language: backendLanguage(path) });
      await loadFiles(f.id);
    } catch (e: any) {
      toast(String(e.message), "err");
    }
  };

  const createProject = async () => {
    const p = await api.post<Project>("/projects", { name: s.newProjectName });
    await reloadProjects();
    setProjectId(p.id);
  };

  const openExample = async (ex: Example) => {
    setExamples(false);
    if (projectId == null) {
      setCode(ex.code);
      setSaveState("dirty");
    } else {
      let path = `${ex.id}.py`;
      let i = 2;
      while (files.some((f) => f.path === path)) path = `${ex.id}_${i++}.py`;
      await createFile(path, ex.code);
    }
    toast(s.opened, "ok");
  };

  const loadExecution = (e: ExecRecord) => {
    setCode(e.code);
    setSaveState(activeRef.current ? "dirty" : "saved");
    setResult({ id: e.id, status: e.status as ExecResult["status"], stdout: e.stdout, stderr: e.stderr, figures: e.figures, figure_urls: e.figures.map((f) => `/api/figures/${f}`), duration_s: e.duration_s, exit_code: null, network_isolated: true, limits: { timeout_s: 0, memory_mb: 0 } });
    setTab("console");
  };

  const statusBadge =
    saveState === "saved" ? (
      <span className="inline-flex items-center gap-1 text-[11px] text-faint"><CircleCheck className="size-3.5 text-ok" />{s.saved}</span>
    ) : (
      <span className="inline-flex items-center gap-1 text-[11px] text-warn"><Circle className="size-3 fill-current" />{saveState === "saving" ? s.saving : s.unsaved}</span>
    );

  const editorPane = (
    <div className="flex flex-col h-full min-h-0">
      <div className="h-9 shrink-0 flex items-center gap-2 px-3 border-b border-line bg-elev/60">
        <span className="font-mono text-[12px] text-fg truncate">{active ? active.path : s.scratch}</span>
        {active && <Badge>v{active.version}</Badge>}
        {statusBadge}
      </div>
      <div className="flex-1 min-h-0" data-testid="code-editor">
        {projectId != null && !active ? (
          <div className="p-6 text-sm text-muted">{s.noFile}</div>
        ) : (
          <Editor
            key={active?.id ?? "scratch"}
            path={active ? `file-${active.id}-${active.path}` : "scratch.py"}
            language={active ? languageOf(active.path) : "python"}
            theme={theme === "dark" ? "qn-dark" : "qn-light"}
            value={code}
            onMount={onMount}
            onChange={(v) => {
              setCode(v ?? "");
              setSaveState("dirty");
            }}
            options={{
              fontSize: editorFontSize(),
              fontFamily: "JetBrains Mono Variable, monospace",
              fontLigatures: true,
              minimap: { enabled: true, scale: 1, renderCharacters: false },
              automaticLayout: true,
              scrollBeyondLastLine: false,
              padding: { top: 10 },
              smoothScrolling: true,
              tabSize: 4,
              renderWhitespace: "selection",
              bracketPairColorization: { enabled: true },
            }}
          />
        )}
      </div>
    </div>
  );

  const bottom = (
    <div className="flex flex-col h-full min-h-0 border-t border-line bg-elev/40">
      <div className="h-10 shrink-0 flex items-center gap-2 px-3 border-b border-line">
        <BottomTabs value={tab} onChange={setTab} figCount={result?.figure_urls.length ?? 0} />
        <span className="ml-auto hidden lg:inline-flex items-center gap-1 text-[11px] text-faint">
          <ShieldCheck className="size-3.5 text-ok" /> {s.sandbox}
        </span>
      </div>
      <div className="flex-1 min-h-0 overflow-auto">
        {tab === "console" && (
          <ConsoleView
            result={result}
            running={running}
            onExplain={() => setDrawer({ task: "debug", code: codeRef.current, stderr: result?.stderr ?? "", messages: [{ role: "user", content: lang === "fr" ? "Explique cette erreur." : "Explain this error." }] })}
          />
        )}
        {tab === "figures" && <FigureGallery urls={result?.figure_urls ?? []} />}
        {tab === "history" && <HistoryList projectId={projectId} refreshKey={histKey} onLoad={loadExecution} />}
        {tab === "versions" && <VersionsList fileId={active?.id ?? null} refreshKey={verKey} onRestored={() => loadFiles(active?.id)} />}
      </div>
    </div>
  );

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="h-12 shrink-0 flex items-center gap-2 px-4 border-b border-line">
        <Tabs
          value={mode}
          onChange={(m) => {
            setMode(m);
            setParams((p) => {
              p.set("mode", m);
              return p;
            }, { replace: true });
          }}
          tabs={[
            { id: "editor", label: s.editor, icon: <Code2 className="size-3.5" /> },
            { id: "notebooks", label: s.notebooks, icon: <NotebookPen className="size-3.5" /> },
          ]}
        />
        {mode === "editor" && (
          <div className="ml-auto flex items-center gap-2">
            <Button variant="ghost" size="sm" icon={<BookOpen className="size-3.5" />} onClick={() => setExamples(true)}>
              {s.examples}
            </Button>
            {active && (
              <Button variant="ghost" size="sm" icon={<Save className="size-3.5" />} onClick={() => persist(true)}>
                {s.snapshot}
              </Button>
            )}
            <Button variant="primary" icon={<Play className="size-4" />} loading={running} onClick={runCode} data-testid="run-code">
              {s.run} <KeyHint>Ctrl ↵</KeyHint>
            </Button>
          </div>
        )}
      </div>

      {mode === "notebooks" ? (
        <div className="flex-1 min-h-0">
          <Notebooks projectId={projectId} />
        </div>
      ) : projectId == null ? (
        <div className="flex-1 min-h-0 flex flex-col">
          <div className="flex flex-wrap items-center gap-3 px-4 py-2 text-xs text-muted border-b border-line bg-[var(--accent-soft)]">
            <span>{s.scratchHint}</span>
            <Button size="sm" variant="secondary" icon={<FolderPlus className="size-3.5" />} onClick={createProject}>
              {s.createProject}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => nav("/projects")}>
              {lang === "fr" ? "Voir les projets" : "Browse projects"}
            </Button>
          </div>
          <Split direction="vertical" initial={0.62} storageKey="ide.v" className="flex-1" left={editorPane} right={bottom} />
        </div>
      ) : (
        <Split
          className="flex-1"
          initial={0.18}
          min={0.1}
          storageKey="ide.h"
          left={
            <div className={clsx("h-full border-r border-line bg-elev/40")}>
              <FileExplorer
                files={files}
                activeId={active?.id ?? null}
                onOpen={openFile}
                onCreate={(p) => createFile(p)}
                onRename={async (f, path) => {
                  if (!path || path === f.path) return;
                  try {
                    await api.patch(`/files/${f.id}`, { path });
                    await loadFiles(f.id);
                  } catch (e: any) {
                    toast(String(e.message), "err");
                  }
                }}
                onDelete={async (f) => {
                  await api.del(`/files/${f.id}`);
                  if (active?.id === f.id) setActive(null);
                  await loadFiles(active?.id === f.id ? null : active?.id);
                }}
              />
            </div>
          }
          right={<Split direction="vertical" initial={0.62} storageKey="ide.v" left={editorPane} right={bottom} />}
        />
      )}

      <ExamplesModal open={examples} onClose={() => setExamples(false)} onOpen={openExample} />
      <AssistantDrawer open={drawer != null} payload={drawer} onClose={() => setDrawer(null)} />
    </div>
  );
}
