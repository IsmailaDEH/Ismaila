/** Bibliothèque d'exemples scientifiques validés : aperçu et ouverture comme nouveau fichier. */
import clsx from "clsx";
import { BookOpen, FilePlus2 } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useI18n, useStrings } from "../../i18n";
import type { I18nText } from "../../lib/types";
import { Badge, Button, Modal, Spinner } from "../ui";

export interface Example {
  id: string;
  category: string;
  keywords: string[];
  title: I18nText;
  code: string;
}

const S = {
  fr: { title: "Bibliothèque d'exemples", open: "Ouvrir comme nouveau fichier", hint: "Exemples reproductibles (graines fixées) exécutés par la suite de tests dans le bac à sable." },
  en: { title: "Example library", open: "Open as new file", hint: "Reproducible examples (fixed seeds) run by the test suite in the sandbox." },
};

export function ExamplesModal({ open, onClose, onOpen }: { open: boolean; onClose: () => void; onOpen: (ex: Example) => void }) {
  const s = useStrings(S);
  const { L } = useI18n();
  const [items, setItems] = useState<Example[] | null>(null);
  const [sel, setSel] = useState<Example | null>(null);
  useEffect(() => {
    if (open && !items)
      api.get<Example[]>("/examples").then((x) => {
        setItems(x);
        setSel(x[0] ?? null);
      });
  }, [open, items]);
  return (
    <Modal
      open={open}
      onClose={onClose}
      wide
      title={
        <span className="flex items-center gap-2">
          <BookOpen className="size-4 text-accent" />
          {s.title}
        </span>
      }
      footer={
        <Button variant="primary" disabled={!sel} icon={<FilePlus2 className="size-4" />} onClick={() => sel && onOpen(sel)}>
          {s.open}
        </Button>
      }
    >
      <p className="text-xs text-muted mb-3">{s.hint}</p>
      {!items ? (
        <Spinner />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-[230px_1fr] gap-3 min-h-[360px]">
          <ul className="flex flex-col gap-0.5 max-h-[52vh] overflow-y-auto">
            {items.map((ex) => (
              <li key={ex.id}>
                <button
                  onClick={() => setSel(ex)}
                  className={clsx(
                    "w-full text-left rounded-lg px-2.5 py-2 text-[13px]",
                    sel?.id === ex.id ? "bg-[var(--accent-soft)] text-fg" : "text-muted hover:bg-sunken hover:text-fg",
                  )}
                >
                  <div className="font-medium leading-snug">{L(ex.title)}</div>
                  <Badge className="mt-1">{ex.category}</Badge>
                </button>
              </li>
            ))}
          </ul>
          <pre className="rounded-lg border border-line bg-sunken p-3 font-mono text-[12px] leading-relaxed overflow-auto max-h-[52vh]">{sel?.code}</pre>
        </div>
      )}
    </Modal>
  );
}
