/** Tiroir latéral : interroge l'assistant (ex. « Expliquer cette erreur ») sans quitter la page. */
import { Bot, X } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useI18n, useStrings } from "../../i18n";
import { Badge, IconButton, Spinner } from "../ui";
import { RichReply } from "./RichReply";

export interface AssistantReply {
  mode: "llm" | "reference";
  provider: string;
  reply: string;
  task?: string;
  context_used: string[];
}

const S = {
  fr: { title: "Assistant scientifique", ref: "mode référence", llm: "modèle", ctx: "Contexte transmis" },
  en: { title: "Scientific assistant", ref: "reference mode", llm: "model", ctx: "Context sent" },
};

export function AssistantDrawer({
  open,
  onClose,
  payload,
}: {
  open: boolean;
  onClose: () => void;
  payload: Record<string, unknown> | null;
}) {
  const { lang } = useI18n();
  const s = useStrings(S);
  const [reply, setReply] = useState<AssistantReply | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open || !payload) return;
    setBusy(true);
    setErr(null);
    setReply(null);
    api
      .post<AssistantReply>("/assistant/chat", { lang, ...payload })
      .then(setReply)
      .catch((e) => setErr(String(e.message || e)))
      .finally(() => setBusy(false));
  }, [open, payload, lang]);

  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <aside
      role="dialog"
      aria-label={s.title}
      className="fixed right-0 top-0 bottom-0 z-[55] w-full max-w-[520px] bg-panel border-l border-line shadow-2xl flex flex-col qn-fade-in"
    >
      <header className="h-12 flex items-center gap-2 px-4 border-b border-line">
        <Bot className="size-4 text-accent" />
        <h2 className="text-sm font-semibold">{s.title}</h2>
        {reply && <Badge tone={reply.mode === "llm" ? "violet" : "accent"}>{reply.mode === "llm" ? `${s.llm} · ${reply.provider}` : s.ref}</Badge>}
        <IconButton label="Close" className="ml-auto" onClick={onClose}>
          <X className="size-4" />
        </IconButton>
      </header>
      <div className="flex-1 overflow-y-auto p-4">
        {busy && (
          <div className="flex items-center gap-2 text-sm text-muted">
            <Spinner /> …
          </div>
        )}
        {err && <div className="text-sm text-err">{err}</div>}
        {reply && (
          <>
            {reply.context_used.length > 0 && (
              <div className="flex flex-wrap items-center gap-1 mb-3 text-[11px] text-faint">
                {s.ctx} :{reply.context_used.map((c) => <Badge key={c}>{c}</Badge>)}
              </div>
            )}
            <RichReply text={reply.reply} />
          </>
        )}
      </div>
    </aside>
  );
}
