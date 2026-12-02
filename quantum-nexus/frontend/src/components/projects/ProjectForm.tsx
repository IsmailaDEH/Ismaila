/** Création / modification d'un projet. */
import { useEffect, useState } from "react";
import { useI18n, useStrings } from "../../i18n";
import type { Project } from "../../lib/types";
import { Button, Input, Label, Modal, Select, Textarea } from "../ui";

const S = {
  fr: { newT: "Nouveau projet", editT: "Modifier le projet", name: "Nom", desc: "Description", obj: "Objectifs (Markdown + LaTeX)", status: "Statut", tags: "Étiquettes (séparées par des virgules)", color: "Couleur", active: "actif", paused: "en pause", done: "terminé", archived: "archivé" },
  en: { newT: "New project", editT: "Edit project", name: "Name", desc: "Description", obj: "Objectives (Markdown + LaTeX)", status: "Status", tags: "Tags (comma-separated)", color: "Colour", active: "active", paused: "paused", done: "done", archived: "archived" },
};
const COLORS = ["#4f8cff", "#a855f7", "#22d3ee", "#f472b6", "#34d399", "#fbbf24", "#fb7185"];

export type ProjectDraft = Pick<Project, "name" | "description" | "objectives" | "status" | "tags" | "color">;

export function ProjectForm({
  open,
  initial,
  onClose,
  onSubmit,
}: {
  open: boolean;
  initial?: Project | null;
  onClose: () => void;
  onSubmit: (d: ProjectDraft) => Promise<void>;
}) {
  const s = useStrings(S);
  const { t } = useI18n();
  const [d, setD] = useState<ProjectDraft>({ name: "", description: "", objectives: "", status: "active", tags: [], color: COLORS[0] });
  const [tags, setTags] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!open) return;
    const base = initial ?? { name: "", description: "", objectives: "", status: "active" as const, tags: [], color: COLORS[0] };
    setD({ name: base.name, description: base.description, objectives: base.objectives, status: base.status, tags: base.tags, color: base.color });
    setTags(base.tags.join(", "));
  }, [open, initial]);
  const submit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!d.name.trim()) return;
    setBusy(true);
    try {
      await onSubmit({ ...d, name: d.name.trim(), tags: tags.split(",").map((x) => x.trim()).filter(Boolean) });
      onClose();
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={initial ? s.editT : s.newT}
      wide
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>{t("common.cancel")}</Button>
          <Button variant="primary" onClick={() => submit()} loading={busy} disabled={!d.name.trim()} data-testid="project-submit">
            {initial ? t("common.save") : t("common.create")}
          </Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-3">
        <div>
          <Label htmlFor="pf-name">{s.name}</Label>
          <Input id="pf-name" value={d.name} onChange={(e) => setD({ ...d, name: e.target.value })} maxLength={200} required />
        </div>
        <div>
          <Label htmlFor="pf-desc">{s.desc}</Label>
          <Textarea id="pf-desc" rows={2} value={d.description} onChange={(e) => setD({ ...d, description: e.target.value })} />
        </div>
        <div>
          <Label htmlFor="pf-obj">{s.obj}</Label>
          <Textarea id="pf-obj" rows={5} className="font-mono text-xs" value={d.objectives} onChange={(e) => setD({ ...d, objectives: e.target.value })} />
        </div>
        <div className="grid sm:grid-cols-3 gap-3">
          <div>
            <Label htmlFor="pf-status">{s.status}</Label>
            <Select id="pf-status" value={d.status} onChange={(e) => setD({ ...d, status: e.target.value as Project["status"] })}>
              {(["active", "paused", "done", "archived"] as const).map((x) => (
                <option key={x} value={x}>{s[x]}</option>
              ))}
            </Select>
          </div>
          <div>
            <Label htmlFor="pf-tags">{s.tags}</Label>
            <Input id="pf-tags" value={tags} onChange={(e) => setTags(e.target.value)} />
          </div>
          <div>
            <Label>{s.color}</Label>
            <div className="flex gap-1.5 h-9 items-center">
              {COLORS.map((c) => (
                <button
                  type="button"
                  key={c}
                  aria-label={c}
                  aria-pressed={d.color === c}
                  onClick={() => setD({ ...d, color: c })}
                  className={`size-6 rounded-full border-2 ${d.color === c ? "border-fg" : "border-transparent"}`}
                  style={{ background: c }}
                />
              ))}
            </div>
          </div>
        </div>
        <button type="submit" hidden />
      </form>
    </Modal>
  );
}
