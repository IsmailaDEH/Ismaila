/** Réponse de l'assistant : Markdown + KaTeX, avec boutons « Copier » / « Ouvrir dans l'IDE » sur les blocs de code. */
import { Check, Copy, ExternalLink } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Markdown } from "../Markdown";
import { useStrings } from "../../i18n";

const S = {
  fr: { copy: "Copier", copied: "Copié", open: "Ouvrir dans l'IDE" },
  en: { copy: "Copy", copied: "Copied", open: "Open in IDE" },
};

function textOf(node: ReactNode): string {
  if (node == null || typeof node === "boolean") return "";
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(textOf).join("");
  if (typeof node === "object" && "props" in (node as any)) return textOf((node as any).props.children);
  return "";
}

/** Extrait les blocs ```python``` d'un texte Markdown (utilisé par « Ouvrir dans l'IDE »). */
export function extractCodeBlocks(md: string): { lang: string; code: string }[] {
  const out: { lang: string; code: string }[] = [];
  const re = /```(\w*)\n([\s\S]*?)```/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(md))) out.push({ lang: m[1] || "", code: m[2] });
  return out;
}

function CodeBlock({ children, onOpen }: { children: ReactNode; onOpen?: (code: string) => void }) {
  const s = useStrings(S);
  const [done, setDone] = useState(false);
  const code = textOf(children).replace(/\n$/, "");
  const isPy = /language-python/.test(JSON.stringify((children as any)?.props?.className ?? ""));
  return (
    <div className="relative group">
      <pre>{children}</pre>
      <div className="absolute top-1.5 right-1.5 flex gap-1 opacity-70 group-hover:opacity-100 transition-opacity">
        <button
          type="button"
          className="inline-flex items-center gap-1 rounded-md border border-line bg-panel px-1.5 py-0.5 text-[11px] text-muted hover:text-fg"
          onClick={() => {
            navigator.clipboard?.writeText(code).catch(() => {});
            setDone(true);
            setTimeout(() => setDone(false), 1500);
          }}
        >
          {done ? <Check className="size-3" /> : <Copy className="size-3" />} {done ? s.copied : s.copy}
        </button>
        {onOpen && isPy && (
          <button
            type="button"
            className="inline-flex items-center gap-1 rounded-md border border-line bg-panel px-1.5 py-0.5 text-[11px] text-accent hover:brightness-125"
            onClick={() => onOpen(code)}
          >
            <ExternalLink className="size-3" /> {s.open}
          </button>
        )}
      </div>
    </div>
  );
}

export function RichReply({ text, onOpenCode, className }: { text: string; onOpenCode?: (code: string) => void; className?: string }) {
  return (
    <Markdown className={className} components={{ pre: ({ children }) => <CodeBlock onOpen={onOpenCode}>{children}</CodeBlock> }}>
      {text}
    </Markdown>
  );
}
