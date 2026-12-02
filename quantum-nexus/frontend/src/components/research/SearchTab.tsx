/** Recherche dans les API publiques (arXiv, Crossref, OpenAlex). Aucun résultat n'est inventé. */
import { CloudOff, Plus, Search } from "lucide-react";
import { useState } from "react";
import { api, ApiError } from "../../lib/api";
import { useApp } from "../../lib/app-state";
import { useStrings } from "../../i18n";
import { Badge, Button, Empty, Input, Select, Spinner } from "../ui";
import { authorsShort, IdLinks } from "./PaperBits";

export interface SearchItem {
  source: string;
  title: string;
  authors: string[];
  year: number | null;
  venue: string;
  doi: string | null;
  arxiv_id: string | null;
  url: string | null;
  pdf_url: string | null;
  abstract: string;
  cited_by_count?: number;
}

const S = {
  fr: {
    placeholder: "ex. Ising Monte Carlo critical exponents", search: "Rechercher", source: "Source",
    notice: "Les résultats sont ceux renvoyés tels quels par l'API publique choisie ; aucune donnée n'est ajoutée ou inventée.",
    unreachable: "Source injoignable", unreachableHint: "L'API publique ne répond pas (pas de connexion Internet, pare-feu, ou mode hors ligne QN_RESEARCH_OFFLINE=1). Aucun résultat de substitution n'est affiché.",
    noResult: "Aucun résultat", add: "Ajouter à la bibliothèque", added: "Ajouté à la bibliothèque", abstract: "Résumé", hide: "Masquer",
    cited: "citations", start: "Recherchez des publications", startHint: "arXiv (prépublications), Crossref (DOI, revues), OpenAlex (graphe bibliographique ouvert).",
  },
  en: {
    placeholder: "e.g. Ising Monte Carlo critical exponents", search: "Search", source: "Source",
    notice: "Results are returned as-is by the selected public API; no data is added or invented.",
    unreachable: "Source unreachable", unreachableHint: "The public API is not responding (no Internet connection, firewall, or offline mode QN_RESEARCH_OFFLINE=1). No substitute results are shown.",
    noResult: "No results", add: "Add to library", added: "Added to library", abstract: "Abstract", hide: "Hide",
    cited: "citations", start: "Search publications", startHint: "arXiv (preprints), Crossref (DOIs, journals), OpenAlex (open bibliographic graph).",
  },
};

export function SearchTab({ onAdded }: { onAdded: () => void }) {
  const s = useStrings(S);
  const { toast, projectId } = useApp();
  const [q, setQ] = useState("");
  const [source, setSource] = useState("arxiv");
  const [busy, setBusy] = useState(false);
  const [items, setItems] = useState<SearchItem[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [added, setAdded] = useState<Set<number>>(new Set());

  const run = async () => {
    if (q.trim().length < 2) return;
    setBusy(true);
    setErr(null);
    setItems(null);
    try {
      const r = await api.get<{ results: SearchItem[] }>(`/research/search?q=${encodeURIComponent(q.trim())}&source=${source}&n=20`);
      setItems(r.results);
      setAdded(new Set());
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const add = async (it: SearchItem, i: number) => {
    try {
      await api.post("/papers", {
        title: it.title, authors: it.authors, year: it.year, venue: it.venue, doi: it.doi, arxiv_id: it.arxiv_id,
        url: it.url, abstract: it.abstract, source: it.source, project_id: projectId,
      });
      setAdded((a) => new Set(a).add(i));
      toast(s.added, "ok");
      onAdded();
    } catch (e: any) {
      toast(String(e.message), "err");
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <form
        className="flex flex-wrap gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          run();
        }}
      >
        <Input aria-label={s.search} className="flex-1 min-w-[240px]" value={q} placeholder={s.placeholder} onChange={(e) => setQ(e.target.value)} />
        <div className="w-40"><Select aria-label={s.source} value={source} onChange={(e) => setSource(e.target.value)}>
          <option value="arxiv">arXiv</option>
          <option value="crossref">Crossref</option>
          <option value="openalex">OpenAlex</option>
        </Select></div>
        <Button type="submit" variant="primary" icon={<Search className="size-4" />} loading={busy}>
          {s.search}
        </Button>
      </form>
      <p className="text-[11.5px] text-faint">{s.notice}</p>

      {busy && <Spinner />}
      {err && (
        <div role="alert" className="qn-panel p-4 flex gap-3 border-l-4 border-l-[var(--warn)]">
          <CloudOff className="size-5 text-warn shrink-0" />
          <div>
            <div className="text-sm font-medium">{s.unreachable}</div>
            <div className="text-xs text-muted mt-1">{s.unreachableHint}</div>
            <div className="text-[11px] text-faint mt-1 font-mono break-all">{err}</div>
          </div>
        </div>
      )}
      {items && items.length === 0 && <Empty title={s.noResult} />}
      {!items && !err && !busy && <Empty icon={<Search className="size-7" />} title={s.start}>{s.startHint}</Empty>}
      {items && items.length > 0 && (
        <ul className="flex flex-col gap-2">
          {items.map((it, i) => (
            <li key={i} className="qn-panel p-4">
              <div className="flex gap-3">
                <div className="min-w-0 flex-1">
                  <div className="text-sm font-semibold leading-snug">{it.title}</div>
                  <div className="text-xs text-muted mt-1">
                    {authorsShort(it.authors)} {it.year && <>· {it.year}</>} {it.venue && <>· <i>{it.venue}</i></>}
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2">
                    <Badge tone="accent">{it.source}</Badge>
                    <IdLinks doi={it.doi} arxiv={it.arxiv_id} url={it.url} />
                    {it.cited_by_count != null && <span className="text-[11px] text-faint">{it.cited_by_count} {s.cited}</span>}
                    {it.abstract && (
                      <button className="text-[11.5px] text-muted hover:text-fg underline underline-offset-2" onClick={() => setOpen(open === i ? null : i)}>
                        {open === i ? s.hide : s.abstract}
                      </button>
                    )}
                  </div>
                  {open === i && <p className="mt-2 text-[12.5px] text-muted leading-relaxed">{it.abstract}</p>}
                </div>
                <Button size="sm" variant={added.has(i) ? "ghost" : "secondary"} disabled={added.has(i)} icon={<Plus className="size-3.5" />} onClick={() => add(it, i)}>
                  {added.has(i) ? s.added : s.add}
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
