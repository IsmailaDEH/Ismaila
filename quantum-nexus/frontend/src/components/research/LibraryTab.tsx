/** Bibliothèque personnelle : filtres, métadonnées, BibTeX, import PDF, vérification Crossref. */
import clsx from "clsx";
import { BookOpenText, Braces, Check, Copy, Download, FileUp, Library, ShieldCheck, Trash2 } from "lucide-react";
import { useRef, useState } from "react";
import { api } from "../../lib/api";
import { useApp } from "../../lib/app-state";
import { useStrings } from "../../i18n";
import type { Paper } from "../../lib/types";
import { Badge, Button, Empty, IconButton, Input, Select } from "../ui";
import { authorsShort, IdLinks, VerifiedBadge } from "./PaperBits";

const S = {
  fr: {
    filter: "Filtrer (titre, résumé, texte intégral…)", all: "Tous statuts", unread: "non lu", reading: "en cours", read: "lu",
    upload: "Importer un PDF", bibAll: "BibTeX (tout)", empty: "Bibliothèque vide", emptyHint: "Ajoutez des articles depuis la recherche ou importez des PDF.",
    open: "Lire", del: "Supprimer", confirm: "Supprimer cet article (et son PDF) ?", copied: "BibTeX copié", bib: "BibTeX",
    project: "Projet", none: "—", tags: "Étiquettes (séparées par des virgules)", key: "Clé BibTeX", status: "Statut",
    extracted: "Extraction PDF", pages: "pages", chars: "caractères", doiCand: "DOI détecté (à confirmer)", arxivCand: "arXiv détecté",
    verify: "Vérifier via Crossref", verified: "Métadonnées vérifiées via Crossref", noDoi: "Aucun DOI détecté dans le PDF : métadonnées non vérifiées.",
    pdf: "PDF", annotations: "annotations", saved: "Enregistré", text: "texte intégral",
  },
  en: {
    filter: "Filter (title, abstract, full text…)", all: "All statuses", unread: "unread", reading: "reading", read: "read",
    upload: "Import a PDF", bibAll: "BibTeX (all)", empty: "Empty library", emptyHint: "Add papers from search or import PDFs.",
    open: "Read", del: "Delete", confirm: "Delete this paper (and its PDF)?", copied: "BibTeX copied", bib: "BibTeX",
    project: "Project", none: "—", tags: "Tags (comma-separated)", key: "BibTeX key", status: "Status",
    extracted: "PDF extraction", pages: "pages", chars: "characters", doiCand: "Detected DOI (to confirm)", arxivCand: "Detected arXiv",
    verify: "Verify via Crossref", verified: "Metadata verified via Crossref", noDoi: "No DOI detected in the PDF: metadata unverified.",
    pdf: "PDF", annotations: "annotations", saved: "Saved", text: "full text",
  },
};

interface Extraction {
  paper: Paper;
  n_pages: number;
  doi_candidate: string | null;
  arxiv_candidate: string | null;
  chars: number;
}

export function LibraryTab({ papers, reload, onRead }: { papers: Paper[]; reload: () => void; onRead: (p: Paper) => void }) {
  const s = useStrings(S);
  const { projects, toast, projectId } = useApp();
  const [filter, setFilter] = useState("");
  const [status, setStatus] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const [extraction, setExtraction] = useState<Extraction | null>(null);
  const [uploading, setUploading] = useState(false);
  const [copied, setCopied] = useState<number | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const f = filter.trim().toLowerCase();
  const shown = papers.filter(
    (p) =>
      (!status || p.read_status === status) &&
      (!f || [p.title, p.abstract, p.venue, p.bibkey, ...(p.authors || []), ...(p.tags || [])].join(" ").toLowerCase().includes(f)),
  );

  const patch = async (p: Paper, body: Record<string, unknown>) => {
    try {
      await api.patch(`/papers/${p.id}`, body);
      reload();
    } catch (e: any) {
      toast(String(e.message), "err");
    }
  };

  const upload = async (file: File) => {
    setUploading(true);
    try {
      const r = await api.upload<Paper & { extraction: Omit<Extraction, "paper"> }>("/papers/upload", file, projectId != null ? { project_id: String(projectId) } : undefined);
      setExtraction({ paper: r, ...r.extraction });
      reload();
    } catch (e: any) {
      toast(String(e.message), "err");
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const copyBib = async (p: Paper) => {
    const txt = await api.get<string>(`/papers/${p.id}/bibtex`);
    await navigator.clipboard?.writeText(txt).catch(() => {});
    setCopied(p.id);
    toast(s.copied, "ok");
    setTimeout(() => setCopied(null), 1500);
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap gap-2">
        <Input aria-label={s.filter} className="flex-1 min-w-[220px]" placeholder={s.filter} value={filter} onChange={(e) => setFilter(e.target.value)} />
        <div className="w-40"><Select aria-label={s.status} value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">{s.all}</option>
          <option value="unread">{s.unread}</option>
          <option value="reading">{s.reading}</option>
          <option value="read">{s.read}</option>
        </Select></div>
        <input ref={fileRef} type="file" accept="application/pdf,.pdf" className="hidden" data-testid="pdf-input" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
        <Button icon={<FileUp className="size-4" />} loading={uploading} onClick={() => fileRef.current?.click()}>
          {s.upload}
        </Button>
        <Button variant="ghost" icon={<Download className="size-4" />} onClick={() => api.download("/bibtex", "bibliotheque.bib")} disabled={!papers.length}>
          {s.bibAll}
        </Button>
      </div>

      {extraction && (
        <div className="qn-panel p-4 border-l-4 border-l-[var(--accent)]" role="status">
          <div className="flex items-center gap-2 text-sm font-medium">
            <FileUp className="size-4 text-accent" /> {s.extracted} — {extraction.paper.title}
            <button className="ml-auto text-xs text-faint hover:text-fg" onClick={() => setExtraction(null)} aria-label="close">✕</button>
          </div>
          <div className="text-xs text-muted mt-1">
            {extraction.n_pages} {s.pages} · {extraction.chars.toLocaleString()} {s.chars}
            {extraction.arxiv_candidate && <> · {s.arxivCand} : <span className="font-mono">{extraction.arxiv_candidate}</span></>}
          </div>
          {extraction.doi_candidate ? (
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
              {s.doiCand} : <span className="font-mono">{extraction.doi_candidate}</span>
              <Button
                size="sm"
                icon={<ShieldCheck className="size-3.5" />}
                onClick={async () => {
                  try {
                    await api.post(`/papers/${extraction.paper.id}/verify?doi=${encodeURIComponent(extraction.doi_candidate!)}`);
                    toast(s.verified, "ok");
                    setExtraction(null);
                    reload();
                  } catch (e: any) {
                    toast(String(e.message), "err");
                  }
                }}
              >
                {s.verify}
              </Button>
            </div>
          ) : (
            <div className="mt-2 text-xs text-warn">{s.noDoi}</div>
          )}
        </div>
      )}

      {papers.length === 0 ? (
        <Empty icon={<Library className="size-7" />} title={s.empty}>{s.emptyHint}</Empty>
      ) : (
        <ul className="flex flex-col gap-2" data-testid="library-list">
          {shown.map((p) => (
            <li key={p.id} className="qn-panel">
              <div className="p-4 flex gap-3">
                <div className="min-w-0 flex-1">
                  <button className="text-left text-sm font-semibold leading-snug hover:text-accent" onClick={() => setOpen(open === p.id ? null : p.id)}>
                    {p.title}
                  </button>
                  <div className="text-xs text-muted mt-1">
                    {authorsShort(p.authors)} {p.year && <>· {p.year}</>} {p.venue && <>· <i>{p.venue}</i></>}
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                    <VerifiedBadge ok={p.metadata_verified} />
                    <Badge>{p.source}</Badge>
                    <Badge tone={p.read_status === "read" ? "ok" : p.read_status === "reading" ? "accent" : "neutral"}>{s[p.read_status as "read"] ?? p.read_status}</Badge>
                    {p.has_pdf && <Badge tone="violet">{s.pdf}</Badge>}
                    {p.n_annotations > 0 && <Badge>{p.n_annotations} {s.annotations}</Badge>}
                    {p.tags.map((t) => (
                      <Badge key={t} tone="accent">#{t}</Badge>
                    ))}
                    <span className="font-mono text-[11px] text-faint">@{p.bibkey}</span>
                    <IdLinks doi={p.doi} arxiv={p.arxiv_id} url={p.url} />
                  </div>
                </div>
                <div className="flex items-start gap-1">
                  <Button size="sm" icon={<BookOpenText className="size-3.5" />} onClick={() => onRead(p)}>
                    {s.open}
                  </Button>
                  <IconButton label={s.bib} onClick={() => copyBib(p)}>
                    {copied === p.id ? <Check className="size-4 text-ok" /> : <Braces className="size-4" />}
                  </IconButton>
                  <IconButton label={`${s.bib} ↓`} onClick={() => api.download(`/papers/${p.id}/bibtex`, `${p.bibkey}.bib`)}>
                    <Copy className="size-4" />
                  </IconButton>
                  <IconButton
                    label={s.del}
                    className="hover:text-err"
                    onClick={async () => {
                      if (!confirm(s.confirm)) return;
                      await api.del(`/papers/${p.id}`);
                      reload();
                    }}
                  >
                    <Trash2 className="size-4" />
                  </IconButton>
                </div>
              </div>
              {open === p.id && (
                <div className={clsx("border-t border-line px-4 py-3 grid gap-3 md:grid-cols-4")}>
                  <label className="text-xs text-muted">
                    {s.status}
                    <Select className="mt-1" value={p.read_status} onChange={(e) => patch(p, { read_status: e.target.value })}>
                      <option value="unread">{s.unread}</option>
                      <option value="reading">{s.reading}</option>
                      <option value="read">{s.read}</option>
                    </Select>
                  </label>
                  <label className="text-xs text-muted">
                    {s.project}
                    <Select className="mt-1" value={p.project_id ?? ""} onChange={(e) => patch(p, { project_id: e.target.value ? Number(e.target.value) : null })}>
                      <option value="">{s.none}</option>
                      {projects.map((pr) => (
                        <option key={pr.id} value={pr.id}>{pr.name}</option>
                      ))}
                    </Select>
                  </label>
                  <label className="text-xs text-muted">
                    {s.key}
                    <Input className="mt-1 font-mono" defaultValue={p.bibkey} onBlur={(e) => e.target.value !== p.bibkey && patch(p, { bibkey: e.target.value })} />
                  </label>
                  <label className="text-xs text-muted">
                    {s.tags}
                    <Input
                      className="mt-1"
                      defaultValue={p.tags.join(", ")}
                      onBlur={(e) => patch(p, { tags: e.target.value.split(",").map((x) => x.trim()).filter(Boolean) })}
                    />
                  </label>
                  {p.abstract && <p className="md:col-span-4 text-[12.5px] text-muted leading-relaxed">{p.abstract}</p>}
                  {p.fulltext_chars > 0 && <p className="md:col-span-4 text-[11px] text-faint">{s.text} : {p.fulltext_chars.toLocaleString()} {s.chars}</p>}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
