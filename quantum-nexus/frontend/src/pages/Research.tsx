/** Centre de recherche académique : recherche publique, bibliothèque, lecteur annoté, comparaison. */
import { BookOpenText, GitCompareArrows, Library, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CompareTab } from "../components/research/CompareTab";
import { LibraryTab } from "../components/research/LibraryTab";
import { ReaderTab } from "../components/research/ReaderTab";
import { SearchTab } from "../components/research/SearchTab";
import { Tabs } from "../components/ui";
import { useStrings } from "../i18n";
import { api } from "../lib/api";
import type { Paper } from "../lib/types";

type Tab = "search" | "library" | "reader" | "compare";
const S = {
  fr: { search: "Recherche", library: "Bibliothèque", reader: "Lecteur", compare: "Comparer", intro: "Sources publiques et gratuites, bibliothèque locale, aucune référence inventée." },
  en: { search: "Search", library: "Library", reader: "Reader", compare: "Compare", intro: "Free public sources, local library, no invented references." },
};

export default function ResearchPage() {
  const s = useStrings(S);
  const [params, setParams] = useSearchParams();
  const tab = (params.get("tab") as Tab) || "library";
  const setTab = (t: Tab) =>
    setParams((p) => {
      p.set("tab", t);
      return p;
    }, { replace: true });
  const [papers, setPapers] = useState<Paper[]>([]);
  const [paperId, setPaperId] = useState<number | null>(params.get("paper") ? Number(params.get("paper")) : null);
  const reload = useCallback(() => {
    api.get<Paper[]>("/papers").then(setPapers).catch(() => {});
  }, []);
  useEffect(reload, [reload]);

  return (
    <div className="p-6 max-w-[1400px] mx-auto flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <Tabs<Tab>
          value={tab}
          onChange={setTab}
          tabs={[
            { id: "search", label: s.search, icon: <Search className="size-3.5" /> },
            { id: "library", label: s.library, icon: <Library className="size-3.5" />, count: papers.length },
            { id: "reader", label: s.reader, icon: <BookOpenText className="size-3.5" /> },
            { id: "compare", label: s.compare, icon: <GitCompareArrows className="size-3.5" /> },
          ]}
        />
        <span className="text-xs text-faint">{s.intro}</span>
      </div>
      {tab === "search" && <SearchTab onAdded={reload} />}
      {tab === "library" && (
        <LibraryTab
          papers={papers}
          reload={reload}
          onRead={(p) => {
            setPaperId(p.id);
            setTab("reader");
          }}
        />
      )}
      {tab === "reader" && <ReaderTab papers={papers} paperId={paperId ?? papers[0]?.id ?? null} setPaperId={setPaperId} reload={reload} />}
      {tab === "compare" && <CompareTab papers={papers} />}
    </div>
  );
}
