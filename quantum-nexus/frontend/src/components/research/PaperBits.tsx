/** Éléments partagés du centre de recherche. */
import { ExternalLink, ShieldCheck, ShieldQuestion } from "lucide-react";
import { useStrings } from "../../i18n";
import { Badge } from "../ui";

const S = {
  fr: { verified: "métadonnées vérifiées", unverified: "métadonnées non vérifiées", etal: "et al." },
  en: { verified: "verified metadata", unverified: "unverified metadata", etal: "et al." },
};

export function authorsShort(a: string[], etal = "et al.") {
  if (!a?.length) return "";
  return a.length > 4 ? `${a.slice(0, 3).join(", ")} ${etal}` : a.join(", ");
}

export function VerifiedBadge({ ok }: { ok: boolean }) {
  const s = useStrings(S);
  return ok ? (
    <Badge tone="ok">
      <ShieldCheck className="size-3" /> {s.verified}
    </Badge>
  ) : (
    <Badge tone="warn">
      <ShieldQuestion className="size-3" /> {s.unverified}
    </Badge>
  );
}

export function IdLinks({ doi, arxiv, url }: { doi?: string | null; arxiv?: string | null; url?: string | null }) {
  return (
    <span className="inline-flex flex-wrap items-center gap-2 text-[11.5px]">
      {doi && (
        <a className="inline-flex items-center gap-1 text-accent hover:underline font-mono" href={`https://doi.org/${doi}`} target="_blank" rel="noreferrer noopener">
          doi:{doi} <ExternalLink className="size-3" />
        </a>
      )}
      {arxiv && (
        <a className="inline-flex items-center gap-1 text-accent2 hover:underline font-mono" href={`https://arxiv.org/abs/${arxiv}`} target="_blank" rel="noreferrer noopener">
          arXiv:{arxiv} <ExternalLink className="size-3" />
        </a>
      )}
      {!doi && !arxiv && url && (
        <a className="inline-flex items-center gap-1 text-accent hover:underline" href={url} target="_blank" rel="noreferrer noopener">
          {new URL(url).host} <ExternalLink className="size-3" />
        </a>
      )}
    </span>
  );
}
