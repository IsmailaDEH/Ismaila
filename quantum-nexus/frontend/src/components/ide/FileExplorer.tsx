/** Explorateur de fichiers du projet (création, renommage, suppression, clavier). */
import clsx from "clsx";
import { FileCode2, FileText, FilePlus2, Pencil, Trash2 } from "lucide-react";
import { useState } from "react";
import { useStrings } from "../../i18n";
import type { ProjectFile } from "../../lib/types";
import { IconButton, Input } from "../ui";

const S = {
  fr: { files: "Fichiers", newFile: "Nouveau fichier", rename: "Renommer", del: "Supprimer", confirm: "Supprimer ce fichier ?", empty: "Aucun fichier" },
  en: { files: "Files", newFile: "New file", rename: "Rename", del: "Delete", confirm: "Delete this file?", empty: "No files" },
};

export function FileExplorer({
  files,
  activeId,
  onOpen,
  onCreate,
  onRename,
  onDelete,
}: {
  files: ProjectFile[];
  activeId: number | null;
  onOpen: (f: ProjectFile) => void;
  onCreate: (path: string) => Promise<void> | void;
  onRename: (f: ProjectFile, path: string) => Promise<void> | void;
  onDelete: (f: ProjectFile) => Promise<void> | void;
}) {
  const s = useStrings(S);
  const [creating, setCreating] = useState(false);
  const [renaming, setRenaming] = useState<number | null>(null);
  const [name, setName] = useState("");

  const submitNew = async () => {
    const p = name.trim();
    if (p) await onCreate(p.includes(".") ? p : `${p}.py`);
    setCreating(false);
    setName("");
  };

  return (
    <div className="flex flex-col h-full min-h-0">
      <div className="h-9 flex items-center px-3 border-b border-line text-[11px] font-semibold uppercase tracking-wider text-faint">
        {s.files}
        <IconButton
          label={s.newFile}
          className="ml-auto size-7"
          onClick={() => {
            setCreating(true);
            setName("");
          }}
        >
          <FilePlus2 className="size-4" />
        </IconButton>
      </div>
      <ul className="flex-1 overflow-y-auto py-1" role="listbox" aria-label={s.files}>
        {creating && (
          <li className="px-2 py-1">
            <Input
              autoFocus
              aria-label={s.newFile}
              className="h-7 text-xs"
              placeholder="analyse.py"
              value={name}
              onChange={(e) => setName(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") submitNew();
                if (e.key === "Escape") setCreating(false);
              }}
              onBlur={submitNew}
            />
          </li>
        )}
        {files.length === 0 && !creating && <li className="px-3 py-2 text-xs text-faint">{s.empty}</li>}
        {files.map((f) => (
          <li key={f.id} role="option" aria-selected={f.id === activeId}>
            {renaming === f.id ? (
              <div className="px-2 py-1">
                <Input
                  autoFocus
                  aria-label={s.rename}
                  className="h-7 text-xs"
                  defaultValue={f.path}
                  onKeyDown={async (e) => {
                    if (e.key === "Enter") {
                      await onRename(f, (e.target as HTMLInputElement).value.trim());
                      setRenaming(null);
                    }
                    if (e.key === "Escape") setRenaming(null);
                  }}
                  onBlur={() => setRenaming(null)}
                />
              </div>
            ) : (
              <div
                className={clsx(
                  "group flex items-center gap-2 h-8 pl-3 pr-1 text-[13px] cursor-pointer",
                  f.id === activeId ? "bg-[var(--accent-soft)] text-fg" : "text-muted hover:bg-sunken hover:text-fg",
                )}
                tabIndex={0}
                onClick={() => onOpen(f)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") onOpen(f);
                  if (e.key === "F2") setRenaming(f.id);
                  if (e.key === "Delete" && confirm(s.confirm)) onDelete(f);
                }}
              >
                {f.path.endsWith(".py") ? <FileCode2 className="size-4 text-accent shrink-0" /> : <FileText className="size-4 text-accent2 shrink-0" />}
                <span className="truncate font-mono text-[12px]">{f.path}</span>
                <span className="ml-auto hidden group-hover:flex group-focus-within:flex">
                  <IconButton
                    label={s.rename}
                    className="size-6"
                    onClick={(e) => {
                      e.stopPropagation();
                      setRenaming(f.id);
                    }}
                  >
                    <Pencil className="size-3.5" />
                  </IconButton>
                  <IconButton
                    label={s.del}
                    className="size-6 hover:text-err"
                    onClick={(e) => {
                      e.stopPropagation();
                      if (confirm(s.confirm)) onDelete(f);
                    }}
                  >
                    <Trash2 className="size-3.5" />
                  </IconButton>
                </span>
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
