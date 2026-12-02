/** Lecteur : PDF intégré, annotations (CRUD), notes liées à l'article, résumé par l'assistant. */
import clsx from "clsx";
import { Bot, FileX2, Highlighter, NotebookPen, Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useApp } from "../../lib/app-state";
import { useStrings } from "../../i18n";
import type { Paper } from "../../lib/types";
import { AssistantDrawer } from "../assistant/AssistantDrawer";
import { Markdown } from "../Markdown";
import { Button, Empty, IconButton, Input, Select, Split, Tabs, Textarea } from "../ui";
import { authorsShort, IdLinks, VerifiedBadge } from "./PaperBits";

interface Annotation {
  id: number;
  page: number | null;
  quote: string;
  comment: string;
  color: string;
}
interface Note {
  id: number;
  title: string;
  content: string;
  updated_at: string;
}

const COLORS: Record<string, string> = { yellow: "#facc15", green: "#34d399", blue: "#4f8cff", pink: "#f472b6", purple: "#a855f7" };

const S = {
  fr: {
    pick: "Choisissez un article dans la bibliothèque.", noPdf: "Pas de PDF pour cet article", noPdfHint: "Seules les métadonnées sont disponibles (résumé ci-dessous).",
    annotations: "Annotations", notes: "Notes", add: "Ajouter", page: "Page", quote: "Passage cité", comment: "Commentaire", color: "Couleur",
    noAnn: "Aucune annotation.", noNotes: "Aucune note liée.", noteTitle: "Titre de la note", noteBody: "Note (Markdown + LaTeX)", summarise: "Résumer avec l'assistant",
    del: "Supprimer", paper: "Article", abstract: "Résumé",
  },
  en: {
    pick: "Pick a paper from the library.", noPdf: "No PDF for this paper", noPdfHint: "Only metadata is available (abstract below).",
    annotations: "Annotations", notes: "Notes", add: "Add", page: "Page", quote: "Quoted passage", comment: "Comment", color: "Colour",
    noAnn: "No annotations.", noNotes: "No linked notes.", noteTitle: "Note title", noteBody: "Note (Markdown + LaTeX)", summarise: "Summarise with the assistant",
    del: "Delete", paper: "Paper", abstract: "Abstract",
  },
};

export function ReaderTab({ papers, paperId, setPaperId, reload }: { papers: Paper[]; paperId: number | null; setPaperId: (id: number) => void; reload: () => void }) {
  const s = useStrings(S);
  const { toast, projectId } = useApp();
  const paper = papers.find((p) => p.id === paperId) ?? null;
  const [side, setSide] = useState<"ann" | "notes">("ann");
  const [anns, setAnns] = useState<Annotation[]>([]);
  const [notes, setNotes] = useState<Note[]>([]);
  const [form, setForm] = useState({ page: "", quote: "", comment: "", color: "yellow" });
  const [note, setNote] = useState({ title: "", content: "" });
  const [drawer, setDrawer] = useState<Record<string, unknown> | null>(null);

  const load = useCallback(async () => {
    if (!paperId) return;
    const d = await api.get<Paper & { annotations: Annotation[] }>(`/papers/${paperId}`);
    setAnns(d.annotations);
    setNotes(await api.get<Note[]>(`/notes?paper_id=${paperId}`));
  }, [paperId]);
  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  const addAnn = async () => {
    if (!form.quote.trim() && !form.comment.trim()) return;
    try {
      await api.post(`/papers/${paperId}/annotations`, { page: form.page ? Number(form.page) : null, quote: form.quote, comment: form.comment, color: form.color });
      setForm({ page: form.page, quote: "", comment: "", color: form.color });
      await load();
      reload();
    } catch (e: any) {
      toast(String(e.message), "err");
    }
  };
  const addNote = async () => {
    if (!note.content.trim()) return;
    await api.post(`/notes${projectId != null ? `?project_id=${projectId}` : ""}`, { title: note.title || paper?.title.slice(0, 80) || "Note", content: note.content, paper_id: paperId });
    setNote({ title: "", content: "" });
    await load();
  };

  return (
    <div className="flex flex-col gap-3 h-[calc(100vh-200px)] min-h-[520px]">
      <div className="flex items-center gap-2">
        <Select aria-label={s.paper} className="max-w-xl" value={paperId ?? ""} onChange={(e) => setPaperId(Number(e.target.value))}>
          <option value="" disabled>{s.pick}</option>
          {papers.map((p) => (
            <option key={p.id} value={p.id}>{p.title.slice(0, 100)}</option>
          ))}
        </Select>
        {paper && (
          <Button
            className="ml-auto"
            icon={<Bot className="size-4" />}
            onClick={() => setDrawer({ task: "summarize_document", paper_id: paper.id, messages: [{ role: "user", content: paper.title }] })}
          >
            {s.summarise}
          </Button>
        )}
      </div>
      {!paper ? (
        <Empty title={s.pick} />
      ) : (
        <Split
          className="flex-1 min-h-0"
          initial={0.64}
          storageKey="reader"
          left={
            <div className="qn-panel h-full overflow-hidden flex flex-col">
              <div className="px-4 py-2 border-b border-line">
                <div className="text-sm font-semibold truncate">{paper.title}</div>
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted mt-0.5">
                  {authorsShort(paper.authors)} {paper.year && `· ${paper.year}`}
                  <VerifiedBadge ok={paper.metadata_verified} />
                  <IdLinks doi={paper.doi} arxiv={paper.arxiv_id} url={paper.url} />
                </div>
              </div>
              {paper.has_pdf ? (
                <iframe title={paper.title} src={`/api/papers/${paper.id}/pdf`} className="flex-1 w-full bg-white" />
              ) : (
                <div className="flex-1 overflow-y-auto">
                  <Empty icon={<FileX2 className="size-7" />} title={s.noPdf}>{s.noPdfHint}</Empty>
                  {paper.abstract && (
                    <div className="px-6 pb-6">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-faint mb-2">{s.abstract}</h3>
                      <p className="text-sm text-muted leading-relaxed">{paper.abstract}</p>
                    </div>
                  )}
                </div>
              )}
            </div>
          }
          right={
            <div className="qn-panel h-full flex flex-col min-h-0">
              <div className="p-2 border-b border-line">
                <Tabs
                  value={side}
                  onChange={setSide}
                  tabs={[
                    { id: "ann", label: s.annotations, icon: <Highlighter className="size-3.5" />, count: anns.length },
                    { id: "notes", label: s.notes, icon: <NotebookPen className="size-3.5" />, count: notes.length },
                  ]}
                />
              </div>
              <div className="flex-1 overflow-y-auto p-3 flex flex-col gap-3">
                {side === "ann" ? (
                  <>
                    <div className="flex flex-col gap-2 rounded-lg border border-line p-3 bg-sunken/50">
                      <div className="flex gap-2">
                        <div className="w-20"><Input aria-label={s.page} type="number" min={1} placeholder={s.page} value={form.page} onChange={(e) => setForm({ ...form, page: e.target.value })} /></div>
                        <div className="flex items-center gap-1" role="radiogroup" aria-label={s.color}>
                          {Object.entries(COLORS).map(([k, c]) => (
                            <button
                              key={k}
                              role="radio"
                              aria-checked={form.color === k}
                              aria-label={k}
                              onClick={() => setForm({ ...form, color: k })}
                              className={clsx("size-5 rounded-full border-2", form.color === k ? "border-fg" : "border-transparent")}
                              style={{ background: c }}
                            />
                          ))}
                        </div>
                      </div>
                      <Textarea aria-label={s.quote} rows={2} placeholder={s.quote} value={form.quote} onChange={(e) => setForm({ ...form, quote: e.target.value })} />
                      <Textarea aria-label={s.comment} rows={2} placeholder={s.comment} value={form.comment} onChange={(e) => setForm({ ...form, comment: e.target.value })} />
                      <Button size="sm" variant="primary" icon={<Plus className="size-3.5" />} onClick={addAnn} data-testid="add-annotation">
                        {s.add}
                      </Button>
                    </div>
                    {anns.length === 0 && <div className="text-xs text-faint">{s.noAnn}</div>}
                    {anns.map((a) => (
                      <div key={a.id} className="rounded-lg border border-line p-3 border-l-4" style={{ borderLeftColor: COLORS[a.color] }}>
                        <div className="flex items-center gap-2 text-[11px] text-faint">
                          {a.page && <span>p. {a.page}</span>}
                          <IconButton
                            label={s.del}
                            className="ml-auto size-6 hover:text-err"
                            onClick={async () => {
                              await api.del(`/annotations/${a.id}`);
                              await load();
                              reload();
                            }}
                          >
                            <Trash2 className="size-3.5" />
                          </IconButton>
                        </div>
                        {a.quote && <blockquote className="text-[12.5px] italic text-muted border-l-2 border-line pl-2 my-1">« {a.quote} »</blockquote>}
                        {a.comment && <p className="text-[13px]">{a.comment}</p>}
                      </div>
                    ))}
                  </>
                ) : (
                  <>
                    <div className="flex flex-col gap-2 rounded-lg border border-line p-3 bg-sunken/50">
                      <Input aria-label={s.noteTitle} placeholder={s.noteTitle} value={note.title} onChange={(e) => setNote({ ...note, title: e.target.value })} />
                      <Textarea aria-label={s.noteBody} rows={4} className="font-mono text-[12px]" placeholder={s.noteBody} value={note.content} onChange={(e) => setNote({ ...note, content: e.target.value })} />
                      <Button size="sm" variant="primary" icon={<Plus className="size-3.5" />} onClick={addNote}>
                        {s.add}
                      </Button>
                    </div>
                    {notes.length === 0 && <div className="text-xs text-faint">{s.noNotes}</div>}
                    {notes.map((n) => (
                      <div key={n.id} className="rounded-lg border border-line p-3">
                        <div className="flex items-center gap-2">
                          <div className="text-[13px] font-semibold truncate">{n.title}</div>
                          <IconButton
                            label={s.del}
                            className="ml-auto size-6 hover:text-err"
                            onClick={async () => {
                              await api.del(`/notes/${n.id}`);
                              await load();
                            }}
                          >
                            <Trash2 className="size-3.5" />
                          </IconButton>
                        </div>
                        <Markdown className="text-[13px]">{n.content}</Markdown>
                      </div>
                    ))}
                  </>
                )}
              </div>
            </div>
          }
        />
      )}
      <AssistantDrawer open={drawer != null} payload={drawer} onClose={() => setDrawer(null)} />
    </div>
  );
}
