/** Notebooks scientifiques : cellules code / Markdown, rejeu déterministe dans le bac à sable. */
import Editor from "@monaco-editor/react";
import clsx from "clsx";
import {
  ArrowDown,
  ArrowUp,
  BookText,
  ChevronRight,
  Code2,
  NotebookPen,
  Play,
  PlayCircle,
  Plus,
  Trash2,
  Type,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../lib/api";
import { useApp } from "../../lib/app-state";
import { useStrings } from "../../i18n";
import { Markdown } from "../Markdown";
import { Badge, Button, Empty, IconButton, Input, Spinner } from "../ui";
import { editorFontSize, setupMonaco } from "./monaco";
import { FigureGallery } from "./BottomPanel";

setupMonaco();

export interface Cell {
  id: string;
  type: "code" | "markdown";
  source: string;
  outputs?: { stdout: string; stderr: string; figures: string[]; status: "ok" | "error" | "skipped"; run_index: number } | null;
}
interface Notebook {
  id: number;
  title: string;
  project_id: number | null;
  cells: Cell[];
  updated_at: string;
}

const S = {
  fr: {
    notebooks: "Notebooks", new: "Nouveau notebook", none: "Aucun notebook", noneHint: "Créez un notebook pour mêler code, équations et résultats.",
    runAll: "Tout exécuter", runUpto: "Exécuter jusqu'ici", addCode: "Code", addMd: "Markdown", del: "Supprimer le notebook",
    confirm: "Supprimer ce notebook ?", replay: "Exécution déterministe : à chaque lancement, les cellules sont rejouées dans l'ordre dans un interpréteur vierge et isolé — pas d'état caché, résultat reproductible.",
    saved: "enregistré", saving: "enregistrement…", skipped: "non exécutée", ok: "ok", error: "erreur", edit: "Double-cliquez pour éditer",
    up: "Monter", down: "Descendre", delCell: "Supprimer la cellule", title: "Titre",
  },
  en: {
    notebooks: "Notebooks", new: "New notebook", none: "No notebook", noneHint: "Create a notebook to mix code, equations and results.",
    runAll: "Run all", runUpto: "Run up to here", addCode: "Code", addMd: "Markdown", del: "Delete notebook",
    confirm: "Delete this notebook?", replay: "Deterministic execution: on each run, cells are replayed in order in a fresh isolated interpreter — no hidden state, reproducible results.",
    saved: "saved", saving: "saving…", skipped: "not run", ok: "ok", error: "error", edit: "Double-click to edit",
    up: "Move up", down: "Move down", delCell: "Delete cell", title: "Title",
  },
};

const uid = () => Math.random().toString(16).slice(2, 10);

function CodeCell({ cell, onChange, onRun, theme }: { cell: Cell; onChange: (s: string) => void; onRun: () => void; theme: string }) {
  const lines = Math.max(3, cell.source.split("\n").length);
  const runRef = useRef(onRun);
  runRef.current = onRun;
  return (
    <div className="rounded-lg border border-line overflow-hidden" style={{ height: Math.min(lines, 40) * 19 + 14 }}>
      <Editor
        language="python"
        theme={theme === "dark" ? "qn-dark" : "qn-light"}
        value={cell.source}
        onChange={(v) => onChange(v ?? "")}
        onMount={(ed, m) => {
          ed.addCommand(m.KeyMod.Shift | m.KeyCode.Enter, () => runRef.current());
          ed.addCommand(m.KeyMod.CtrlCmd | m.KeyCode.Enter, () => runRef.current());
        }}
        options={{
          minimap: { enabled: false },
          fontSize: editorFontSize(),
          fontFamily: "JetBrains Mono Variable, monospace",
          lineNumbers: "on",
          scrollBeyondLastLine: false,
          automaticLayout: true,
          padding: { top: 6, bottom: 6 },
          scrollbar: { alwaysConsumeMouseWheel: false },
          renderLineHighlight: "none",
          overviewRulerLanes: 0,
        }}
      />
    </div>
  );
}

export function Notebooks({ projectId }: { projectId: number | null }) {
  const s = useStrings(S);
  const { theme, toast } = useApp();
  const [list, setList] = useState<Notebook[] | null>(null);
  const [nb, setNb] = useState<Notebook | null>(null);
  const [dirty, setDirty] = useState(false);
  const [running, setRunning] = useState<number | null>(null);
  const [editingMd, setEditingMd] = useState<string | null>(null);
  const nbRef = useRef<Notebook | null>(null);
  nbRef.current = nb;

  const load = useCallback(() => {
    api
      .get<Notebook[]>(`/notebooks${projectId != null ? `?project_id=${projectId}` : ""}`)
      .then((l) => {
        setList(l);
        setNb((cur) => (cur && l.some((x) => x.id === cur.id) ? cur : l[0] ?? null));
      })
      .catch(() => setList([]));
  }, [projectId]);
  useEffect(load, [load]);

  const save = useCallback(async () => {
    const n = nbRef.current;
    if (!n) return;
    await api.patch(`/notebooks/${n.id}`, { title: n.title, cells: n.cells });
    setDirty(false);
  }, []);

  useEffect(() => {
    if (!dirty) return;
    const h = setTimeout(() => save().catch((e) => toast(String(e.message), "err")), 900);
    return () => clearTimeout(h);
  }, [dirty, nb, save, toast]);

  const update = (f: (n: Notebook) => Notebook) => {
    setNb((n) => (n ? f(n) : n));
    setDirty(true);
  };
  const setCell = (id: string, patch: Partial<Cell>) => update((n) => ({ ...n, cells: n.cells.map((c) => (c.id === id ? { ...c, ...patch } : c)) }));
  const addCell = (type: Cell["type"], after?: number) =>
    update((n) => {
      const cells = [...n.cells];
      const c: Cell = { id: uid(), type, source: type === "code" ? "" : "## " };
      cells.splice(after == null ? cells.length : after + 1, 0, c);
      if (type === "markdown") setEditingMd(c.id);
      return { ...n, cells };
    });
  const move = (i: number, d: -1 | 1) =>
    update((n) => {
      const cells = [...n.cells];
      const j = i + d;
      if (j < 0 || j >= cells.length) return n;
      [cells[i], cells[j]] = [cells[j], cells[i]];
      return { ...n, cells };
    });

  const run = async (upto?: number) => {
    if (!nb) return;
    setRunning(upto ?? -1);
    try {
      await save();
      const out = await api.post<Notebook & { run: { status: string; duration_s: number } }>(`/notebooks/${nb.id}/run`, { upto: upto ?? null });
      setNb(out);
      setDirty(false);
      toast(`${out.run?.status ?? "ok"} · ${out.run?.duration_s?.toFixed(2) ?? "?"} s`, out.run?.status === "ok" ? "ok" : "err");
    } catch (e: any) {
      toast(String(e.message || e), "err");
    } finally {
      setRunning(null);
    }
  };

  const create = async () => {
    const n = await api.post<Notebook>("/notebooks", { title: "Notebook", project_id: projectId });
    setList((l) => [n, ...(l || [])]);
    setNb(n);
  };

  if (!list) return <div className="p-6"><Spinner /></div>;

  return (
    <div className="flex h-full min-h-0">
      <aside className="w-56 shrink-0 border-r border-line flex flex-col">
        <div className="h-9 flex items-center px-3 border-b border-line text-[11px] font-semibold uppercase tracking-wider text-faint">
          {s.notebooks}
          <IconButton label={s.new} className="ml-auto size-7" onClick={create}>
            <Plus className="size-4" />
          </IconButton>
        </div>
        <ul className="flex-1 overflow-y-auto py-1">
          {list.map((n) => (
            <li key={n.id}>
              <button
                onClick={async () => {
                  if (dirty) await save();
                  setNb(n.id === nb?.id ? nb : (await api.get<Notebook>(`/notebooks/${n.id}`)));
                }}
                className={clsx(
                  "w-full flex items-center gap-2 h-8 px-3 text-[13px] text-left",
                  n.id === nb?.id ? "bg-[var(--accent-soft)] text-fg" : "text-muted hover:bg-sunken hover:text-fg",
                )}
              >
                <NotebookPen className="size-4 text-accent2 shrink-0" />
                <span className="truncate">{n.id === nb?.id ? nb.title : n.title}</span>
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <div className="flex-1 min-w-0 overflow-y-auto">
        {!nb ? (
          <Empty icon={<BookText className="size-7" />} title={s.none} action={<Button variant="primary" icon={<Plus className="size-4" />} onClick={create}>{s.new}</Button>}>
            {s.noneHint}
          </Empty>
        ) : (
          <div className="max-w-4xl mx-auto px-6 py-5">
            <div className="flex flex-wrap items-center gap-2 mb-3">
              <Input
                aria-label={s.title}
                className="h-9 text-base font-semibold max-w-md bg-transparent border-transparent hover:border-line"
                value={nb.title}
                onChange={(e) => update((n) => ({ ...n, title: e.target.value }))}
              />
              <span className="text-[11px] text-faint">{dirty ? s.saving : s.saved}</span>
              <div className="ml-auto flex gap-2">
                <Button variant="primary" icon={<PlayCircle className="size-4" />} loading={running === -1} disabled={running != null} onClick={() => run()}>
                  {s.runAll}
                </Button>
                <IconButton
                  label={s.del}
                  className="hover:text-err"
                  onClick={async () => {
                    if (!confirm(s.confirm)) return;
                    await api.del(`/notebooks/${nb.id}`);
                    setNb(null);
                    load();
                  }}
                >
                  <Trash2 className="size-4" />
                </IconButton>
              </div>
            </div>
            <p className="text-[11.5px] text-muted mb-4 rounded-lg border border-line bg-sunken px-3 py-2">{s.replay}</p>

            <ol className="flex flex-col gap-3" data-testid="notebook-cells">
              {nb.cells.map((c, i) => (
                <li key={c.id} className="group relative pl-12">
                  <div className="absolute left-0 top-1 w-10 text-right font-mono text-[11px] text-faint select-none">
                    {c.type === "code" ? `[${c.outputs?.run_index ?? " "}]` : "md"}
                  </div>
                  <div className="absolute right-1 -top-3 z-10 hidden group-hover:flex group-focus-within:flex gap-0.5 rounded-lg border border-line bg-panel p-0.5 shadow">
                    {c.type === "code" && (
                      <IconButton label={s.runUpto} className="size-6" onClick={() => run(i)} disabled={running != null}>
                        <Play className="size-3.5" />
                      </IconButton>
                    )}
                    <IconButton label={s.up} className="size-6" onClick={() => move(i, -1)}>
                      <ArrowUp className="size-3.5" />
                    </IconButton>
                    <IconButton label={s.down} className="size-6" onClick={() => move(i, 1)}>
                      <ArrowDown className="size-3.5" />
                    </IconButton>
                    <IconButton label={s.delCell} className="size-6 hover:text-err" onClick={() => update((n) => ({ ...n, cells: n.cells.filter((x) => x.id !== c.id) }))}>
                      <Trash2 className="size-3.5" />
                    </IconButton>
                  </div>
                  {c.type === "code" ? (
                    <>
                      <CodeCell cell={c} theme={theme} onChange={(src) => setCell(c.id, { source: src })} onRun={() => run(i)} />
                      {running != null && (running === -1 || running >= i) && (
                        <div className="mt-1 text-[11px] text-muted flex items-center gap-1"><Spinner className="size-3" /> …</div>
                      )}
                      {c.outputs && running == null && (
                        <div className="mt-1.5 rounded-lg border border-line bg-sunken/60">
                          <div className="flex items-center gap-2 px-2.5 pt-1.5">
                            <ChevronRight className="size-3 text-faint" />
                            <Badge tone={c.outputs.status === "ok" ? "ok" : c.outputs.status === "error" ? "err" : "neutral"}>
                              {s[c.outputs.status] ?? c.outputs.status}
                            </Badge>
                          </div>
                          {c.outputs.stdout && <pre className="px-3 py-1.5 font-mono text-[12px] whitespace-pre-wrap">{c.outputs.stdout}</pre>}
                          {c.outputs.stderr && <pre className="px-3 py-1.5 font-mono text-[12px] whitespace-pre-wrap text-err">{c.outputs.stderr}</pre>}
                          {c.outputs.figures?.length > 0 && <FigureGallery urls={c.outputs.figures} />}
                          {!c.outputs.stdout && !c.outputs.stderr && !c.outputs.figures?.length && <div className="h-1.5" />}
                        </div>
                      )}
                    </>
                  ) : editingMd === c.id ? (
                    <textarea
                      autoFocus
                      aria-label="markdown"
                      className="w-full rounded-lg border border-accent bg-sunken p-3 font-mono text-[12.5px] leading-relaxed min-h-24 focus:outline-none"
                      rows={Math.max(3, c.source.split("\n").length + 1)}
                      value={c.source}
                      onChange={(e) => setCell(c.id, { source: e.target.value })}
                      onBlur={() => setEditingMd(null)}
                      onKeyDown={(e) => {
                        if ((e.key === "Enter" && e.shiftKey) || e.key === "Escape") {
                          e.preventDefault();
                          setEditingMd(null);
                        }
                      }}
                    />
                  ) : (
                    <div
                      tabIndex={0}
                      title={s.edit}
                      onDoubleClick={() => setEditingMd(c.id)}
                      onKeyDown={(e) => e.key === "Enter" && setEditingMd(c.id)}
                      className="rounded-lg border border-transparent hover:border-line px-3 py-1 cursor-text"
                    >
                      <Markdown>{c.source || "*…*"}</Markdown>
                    </div>
                  )}
                  <div className="flex justify-center gap-2 h-4 opacity-0 group-hover:opacity-100 focus-within:opacity-100 mt-1">
                    <button className="text-[11px] text-faint hover:text-accent inline-flex items-center gap-1" onClick={() => addCell("code", i)}>
                      <Code2 className="size-3" /> + {s.addCode}
                    </button>
                    <button className="text-[11px] text-faint hover:text-accent inline-flex items-center gap-1" onClick={() => addCell("markdown", i)}>
                      <Type className="size-3" /> + {s.addMd}
                    </button>
                  </div>
                </li>
              ))}
            </ol>
            <div className="flex gap-2 mt-4 pl-12">
              <Button size="sm" icon={<Code2 className="size-3.5" />} onClick={() => addCell("code")}>
                + {s.addCode}
              </Button>
              <Button size="sm" icon={<Type className="size-3.5" />} onClick={() => addCell("markdown")}>
                + {s.addMd}
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
