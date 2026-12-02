/** Formulaire de paramètres généré depuis les `ParamSpec` du moteur (unités, bornes, échelle log). */
import { Dices } from "lucide-react";
import { useI18n } from "../../i18n";
import type { ParamSpec } from "../../lib/types";
import { IconButton, Input, Select } from "../ui";
import { coerce, fromLogPos, isRelevant, randomSeed, sliderStep, toLogPos, type ParamValues } from "./paramUtils";

function ParamRow({ p, value, onChange }: { p: ParamSpec; value: any; onChange: (v: any) => void }) {
  const { L } = useI18n();
  const id = `param-${p.name}`;
  const [, err] = coerce(p, value);
  const label = (
    <label htmlFor={id} className="flex items-baseline justify-between gap-2 text-xs mb-1" title={p.help ? L(p.help) : undefined}>
      <span className="font-medium text-muted truncate">{L(p.label)}</span>
      <span className="text-faint font-mono text-[10.5px] shrink-0">
        {p.name}
        {p.unit && ` [${p.unit}]`}
      </span>
    </label>
  );
  if (p.kind === "bool")
    return (
      <label className="flex items-center gap-2 text-xs text-muted py-1">
        <input id={id} type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} className="accent-[var(--accent)]" />
        {L(p.label)}
      </label>
    );
  if (p.kind === "choice")
    return (
      <div>
        {label}
        <Select id={id} value={String(value)} onChange={(e) => onChange(e.target.value)} className="h-8 text-xs">
          {(p.choices || []).map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </Select>
      </div>
    );
  if (p.kind === "str")
    return (
      <div>
        {label}
        <Input id={id} value={String(value)} onChange={(e) => onChange(e.target.value)} className="h-8 text-xs font-mono" spellCheck={false} />
        {err && <p className="text-[11px] text-err mt-0.5">{err}</p>}
      </div>
    );
  const hasRange = p.min != null && p.max != null;
  const num = typeof value === "number" ? value : Number(value);
  return (
    <div>
      {label}
      <div className="flex items-center gap-2">
        {hasRange && (
          <input
            type="range"
            aria-label={`↔ ${L(p.label)}`}
            className="flex-1 min-w-0"
            min={p.log ? 0 : p.min!}
            max={p.log ? 1000 : p.max!}
            step={p.log ? 1 : sliderStep(p)}
            value={Number.isFinite(num) ? (p.log ? toLogPos(p, num) : num) : (p.default as number)}
            onChange={(e) => {
              const v = Number(e.target.value);
              onChange(p.log ? fromLogPos(p, v) : p.kind === "int" ? Math.round(v) : v);
            }}
          />
        )}
        <div className={hasRange ? "w-24 shrink-0" : "w-full"}>
        <Input
          id={id}
          type="text"
          inputMode="decimal"
          value={String(value)}
          onChange={(e) => onChange(e.target.value)}
          onBlur={(e) => {
            const [v] = coerce(p, e.target.value);
            onChange(v);
          }}
          aria-invalid={!!err}
          className={`h-8 text-xs font-mono tabular-nums ${err ? "border-err" : ""}`}
        />
        </div>
      </div>
      {err && <p className="text-[11px] text-err mt-0.5">{err}</p>}
    </div>
  );
}

export function ParamForm({
  params,
  values,
  onChange,
  seed,
  onSeed,
  stochastic,
}: {
  params: ParamSpec[];
  values: ParamValues;
  onChange: (v: ParamValues) => void;
  seed: string;
  onSeed: (s: string) => void;
  stochastic: boolean;
}) {
  return (
    <div className="space-y-3">
      {params
        .filter((p) => isRelevant(p, values))
        .map((p) => (
          <ParamRow key={p.name} p={p} value={values[p.name]} onChange={(v) => onChange({ ...values, [p.name]: v })} />
        ))}
      <div>
        <label htmlFor="param-seed" className="flex justify-between text-xs mb-1">
          <span className="font-medium text-muted">Seed</span>
          <span className="text-faint text-[10.5px]">{stochastic ? "Monte-Carlo" : "—"}</span>
        </label>
        <div className="flex items-center gap-1">
          <Input id="param-seed" value={seed} onChange={(e) => onSeed(e.target.value.replace(/[^0-9]/g, ""))} placeholder="auto" className="h-8 text-xs font-mono" />
          <IconButton label="Random seed" onClick={() => onSeed(String(randomSeed()))}>
            <Dices className="size-4" />
          </IconButton>
        </div>
      </div>
    </div>
  );
}

/** Convertit les valeurs du formulaire en paramètres prêts à envoyer (renvoie aussi les erreurs). */
export function finalizeParams(params: ParamSpec[], values: ParamValues): [Record<string, any>, string[]] {
  const out: Record<string, any> = {};
  const errs: string[] = [];
  for (const p of params) {
    const [v, e] = coerce(p, values[p.name]);
    if (e) errs.push(`${p.name}: ${e}`);
    out[p.name] = v;
  }
  return [out, errs];
}
