/** Théorie d'un modèle : équations (KaTeX), hypothèses, explication, références, statut pédagogique. */
import { GraduationCap } from "lucide-react";
import { useI18n, useStrings } from "../../i18n";
import type { SimMeta } from "../../lib/types";
import { Markdown, Tex } from "../Markdown";

const S = {
  fr: { eq: "Équations", hyp: "Hypothèses du modèle", expl: "Explication scientifique", refs: "Références", ped: "Modèle pédagogique : résultats illustratifs, non certifiés pour un usage industriel ou réglementaire.", engine: "Moteur" },
  en: { eq: "Equations", hyp: "Model assumptions", expl: "Scientific explanation", refs: "References", ped: "Pedagogical model: illustrative results, not certified for industrial or regulatory use.", engine: "Engine" },
};

export function PedagogicalBanner() {
  const s = useStrings(S);
  return (
    <div className="flex items-center gap-2 rounded-lg border border-line bg-[var(--violet-soft)] px-3 py-2 text-xs text-fg" role="note">
      <GraduationCap className="size-4 text-accent2 shrink-0" /> {s.ped}
    </div>
  );
}

export function TheoryView({ meta }: { meta: SimMeta }) {
  const s = useStrings(S);
  const { L } = useI18n();
  return (
    <div className="space-y-6 max-w-3xl">
      {meta.pedagogical && <PedagogicalBanner />}
      <section>
        <h3 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint mb-2">{s.eq}</h3>
        <div className="space-y-1 rounded-lg border border-line bg-sunken px-4 py-2" data-testid="equations">
          {meta.equations.map((e, i) => (
            <Tex key={i}>{e}</Tex>
          ))}
        </div>
      </section>
      <section>
        <h3 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint mb-2">{s.hyp}</h3>
        <ul className="list-disc pl-5 space-y-1 text-sm">
          {meta.assumptions.map((a, i) => (
            <li key={i}>
              <Markdown className="inline-block">{L(a)}</Markdown>
            </li>
          ))}
        </ul>
      </section>
      <section>
        <h3 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint mb-2">{s.expl}</h3>
        <Markdown>{L(meta.explanation)}</Markdown>
      </section>
      {meta.references.length > 0 && (
        <section>
          <h3 className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint mb-2">{s.refs}</h3>
          <ul className="space-y-1 text-sm text-muted">
            {meta.references.map((r, i) => (
              <li key={i}>[{i + 1}] {r}</li>
            ))}
          </ul>
        </section>
      )}
      <p className="text-[11px] text-faint font-mono">
        {s.engine}: {meta.id} v{meta.engine_version}
      </p>
    </div>
  );
}
