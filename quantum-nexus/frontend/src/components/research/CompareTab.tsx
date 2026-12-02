/** Comparaison factuelle de publications (champs côte à côte, mots-clés partagés par fréquence). */
import { GitCompareArrows } from "lucide-react";
import { useState } from "react";
import { api } from "../../lib/api";
import { useApp } from "../../lib/app-state";
import { useStrings } from "../../i18n";
import type { Paper } from "../../lib/types";
import { Badge, Button, Empty } from "../ui";

interface CompareResult {
  fields: Record<string, any>[];
  shared_keywords: string[];
  top_keywords: string[][];
  method: string;
}

const S = {
  fr: {
    pick: "Sélectionnez 2 à 8 articles", compare: "Comparer", field: "Champ", shared: "Mots-clés partagés", top: "Mots-clés dominants",
    method: "Méthode", noShared: "Aucun mot-clé commun.", need: "Au moins deux articles sont nécessaires dans la bibliothèque.",
    title: "Titre", authors: "Auteurs", year: "Année", venue: "Revue", doi: "DOI", arxiv_id: "arXiv", source: "Source",
  },
  en: {
    pick: "Select 2 to 8 papers", compare: "Compare", field: "Field", shared: "Shared keywords", top: "Dominant keywords",
    method: "Method", noShared: "No shared keyword.", need: "At least two papers are needed in the library.",
    title: "Title", authors: "Authors", year: "Year", venue: "Venue", doi: "DOI", arxiv_id: "arXiv", source: "Source",
  },
};

export function CompareTab({ papers }: { papers: Paper[] }) {
  const s = useStrings(S);
  const { toast } = useApp();
  const [sel, setSel] = useState<number[]>([]);
  const [res, setRes] = useState<CompareResult | null>(null);
  const [busy, setBusy] = useState(false);
  if (papers.length < 2) return <Empty icon={<GitCompareArrows className="size-7" />} title={s.need} />;

  const toggle = (id: number) => setSel((x) => (x.includes(id) ? x.filter((y) => y !== id) : x.length < 8 ? [...x, id] : x));
  const run = async () => {
    setBusy(true);
    try {
      setRes(await api.post<CompareResult>("/papers/compare", { ids: sel }));
    } catch (e: any) {
      toast(String(e.message), "err");
    } finally {
      setBusy(false);
    }
  };
  const rows = ["title", "authors", "year", "venue", "doi", "arxiv_id", "source"];
  return (
    <div className="flex flex-col gap-4">
      <div className="qn-panel p-3">
        <div className="text-xs text-muted mb-2">{s.pick} ({sel.length}/8)</div>
        <div className="flex flex-col gap-1 max-h-56 overflow-y-auto">
          {papers.map((p) => (
            <label key={p.id} className="flex items-center gap-2 text-[13px] cursor-pointer hover:bg-sunken rounded px-1.5 py-1">
              <input type="checkbox" checked={sel.includes(p.id)} onChange={() => toggle(p.id)} className="accent-[var(--accent)]" />
              <span className="truncate">{p.title}</span>
              {p.year && <span className="text-faint text-xs">{p.year}</span>}
            </label>
          ))}
        </div>
        <Button className="mt-3" variant="primary" icon={<GitCompareArrows className="size-4" />} disabled={sel.length < 2} loading={busy} onClick={run}>
          {s.compare}
        </Button>
      </div>
      {res && (
        <>
          <div className="qn-panel overflow-x-auto">
            <table className="w-full text-[12.5px]">
              <thead>
                <tr className="border-b border-line">
                  <th className="text-left p-2 text-faint font-medium w-24">{s.field}</th>
                  {res.fields.map((f) => (
                    <th key={f.id} className="text-left p-2 font-medium">#{f.id}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r} className="border-b border-line align-top">
                    <td className="p-2 text-faint">{s[r as keyof typeof s]}</td>
                    {res.fields.map((f) => (
                      <td key={f.id} className="p-2">{Array.isArray(f[r]) ? f[r].slice(0, 6).join(", ") + (f[r].length > 6 ? "…" : "") : f[r] ?? "—"}</td>
                    ))}
                  </tr>
                ))}
                <tr className="align-top">
                  <td className="p-2 text-faint">{s.top}</td>
                  {res.top_keywords.map((k, i) => (
                    <td key={i} className="p-2">
                      <div className="flex flex-wrap gap-1">{k.map((w) => <Badge key={w}>{w}</Badge>)}</div>
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
          <div className="qn-panel p-4">
            <div className="text-xs font-semibold text-muted mb-2">{s.shared}</div>
            <div className="flex flex-wrap gap-1">
              {res.shared_keywords.length ? res.shared_keywords.map((w) => <Badge key={w} tone="accent">{w}</Badge>) : <span className="text-xs text-faint">{s.noShared}</span>}
            </div>
            <p className="text-[11px] text-faint mt-3">{s.method} : {res.method}</p>
          </div>
        </>
      )}
    </div>
  );
}
