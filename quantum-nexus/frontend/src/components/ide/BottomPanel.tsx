/** Panneau inférieur de l'IDE : console, figures, historique d'exécution, versions du fichier. */
import clsx from "clsx";
import { Bot, Download, History, Image as ImageIcon, RotateCcw, ShieldCheck, ShieldAlert, Terminal, X, ZoomIn } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useI18n, useStrings } from "../../i18n";
import type { ExecResult } from "../../lib/types";
import { Badge, Button, Empty, Spinner, Tabs } from "../ui";

export type PanelTab = "console" | "figures" | "history" | "versions";

const S = {
  fr: {
    console: "Console", figures: "Figures", history: "Historique", versions: "Versions",
    noRun: "Exécutez le code (Ctrl+Entrée) : la sortie apparaît ici.", explain: "Expliquer l'erreur",
    netIso: "réseau isolé", netNo: "réseau non isolé (hook d'audit seul)", limits: "limites",
    noFig: "Aucune figure : appelez plt.show() ou laissez des figures ouvertes.", noHist: "Aucune exécution enregistrée.",
    load: "Charger ce code", noVer: "Pas encore de version archivée (les versions sont créées à l'enregistrement Ctrl+S ou toutes les 2 min).",
    restore: "Restaurer", running: "Exécution dans le bac à sable…", download: "Télécharger", noOut: "(aucune sortie)",
  },
  en: {
    console: "Console", figures: "Figures", history: "History", versions: "Versions",
    noRun: "Run the code (Ctrl+Enter): output appears here.", explain: "Explain the error",
    netIso: "network isolated", netNo: "network not isolated (audit hook only)", limits: "limits",
    noFig: "No figures: call plt.show() or leave figures open.", noHist: "No recorded executions.",
    load: "Load this code", noVer: "No archived version yet (versions are created on Ctrl+S or every 2 min).",
    restore: "Restore", running: "Running in the sandbox…", download: "Download", noOut: "(no output)",
  },
};

const STATUS: Record<"fr" | "en", Record<string, string>> = {
  fr: { ok: "succès", error: "erreur", timeout: "délai dépassé", memory: "mémoire", killed: "interrompu" },
  en: { ok: "success", error: "error", timeout: "timeout", memory: "memory", killed: "killed" },
};
function useStatus() {
  const { lang } = useI18n();
  return (st: string) => STATUS[lang][st] ?? st;
}

export interface ExecRecord {
  id: number;
  code: string;
  status: string;
  stdout: string;
  stderr: string;
  figures: string[];
  duration_s: number;
  created_at: string;
  file_id: number | null;
}

export function statusTone(st: string): "ok" | "err" | "warn" {
  return st === "ok" ? "ok" : st === "timeout" || st === "memory" ? "warn" : "err";
}

export function ConsoleView({ result, running, onExplain }: { result: ExecResult | null; running: boolean; onExplain?: () => void }) {
  const s = useStrings(S);
  const st = useStatus();
  if (running)
    return (
      <div className="flex items-center gap-2 p-4 text-sm text-muted">
        <Spinner /> {s.running}
      </div>
    );
  if (!result) return <div className="p-4 text-xs text-faint">{s.noRun}</div>;
  return (
    <div className="p-3 font-mono text-[12.5px] leading-relaxed" data-testid="console">
      <div className="flex flex-wrap items-center gap-2 mb-2 font-sans">
        <Badge tone={statusTone(result.status)}>{st(result.status)}</Badge>
        <span className="text-[11px] text-faint">{result.duration_s.toFixed(2)} s</span>
        <span className="text-[11px] text-faint">
          {s.limits} : {result.limits.timeout_s} s · {result.limits.memory_mb} Mo
        </span>
        <span className={clsx("inline-flex items-center gap-1 text-[11px]", result.network_isolated ? "text-ok" : "text-warn")}>
          {result.network_isolated ? <ShieldCheck className="size-3.5" /> : <ShieldAlert className="size-3.5" />}
          {result.network_isolated ? s.netIso : s.netNo}
        </span>
        {result.status !== "ok" && onExplain && (
          <Button size="sm" variant="secondary" className="ml-auto" icon={<Bot className="size-3.5" />} onClick={onExplain}>
            {s.explain}
          </Button>
        )}
      </div>
      {result.stdout && <pre className="whitespace-pre-wrap text-fg">{result.stdout}</pre>}
      {result.stderr && <pre className="whitespace-pre-wrap text-err mt-1">{result.stderr}</pre>}
      {!result.stdout && !result.stderr && <div className="text-faint">{s.noOut}</div>}
    </div>
  );
}

export function FigureGallery({ urls }: { urls: string[] }) {
  const s = useStrings(S);
  const [zoom, setZoom] = useState<string | null>(null);
  if (!urls.length) return <Empty icon={<ImageIcon className="size-6" />} title={s.figures}>{s.noFig}</Empty>;
  return (
    <>
      <div className="p-3 grid gap-3 grid-cols-[repeat(auto-fill,minmax(220px,1fr))]">
        {urls.map((u) => (
          <figure key={u} className="group relative rounded-lg border border-line bg-white overflow-hidden">
            <img src={u} alt="figure" className="w-full h-44 object-contain" loading="lazy" />
            <div className="absolute top-1 right-1 flex gap-1 opacity-0 group-hover:opacity-100 focus-within:opacity-100">
              <button className="rounded bg-black/60 p-1 text-white" aria-label="zoom" onClick={() => setZoom(u)}>
                <ZoomIn className="size-4" />
              </button>
              <a className="rounded bg-black/60 p-1 text-white" href={u} download aria-label={s.download}>
                <Download className="size-4" />
              </a>
            </div>
          </figure>
        ))}
      </div>
      {zoom && (
        <div className="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-6" onClick={() => setZoom(null)} role="dialog" aria-label="figure">
          <button className="absolute top-4 right-4 text-white" aria-label="close" onClick={() => setZoom(null)}>
            <X className="size-6" />
          </button>
          <img src={zoom} alt="figure" className="max-w-full max-h-full bg-white rounded-lg" />
        </div>
      )}
    </>
  );
}

export function HistoryList({ projectId, refreshKey, onLoad }: { projectId: number | null; refreshKey: number; onLoad: (e: ExecRecord) => void }) {
  const s = useStrings(S);
  const st = useStatus();
  const [items, setItems] = useState<ExecRecord[] | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  useEffect(() => {
    api.get<ExecRecord[]>(`/executions?limit=60${projectId != null ? `&project_id=${projectId}` : ""}`).then(setItems).catch(() => setItems([]));
  }, [projectId, refreshKey]);
  if (!items) return <div className="p-4"><Spinner /></div>;
  if (!items.length) return <Empty icon={<History className="size-6" />} title={s.history}>{s.noHist}</Empty>;
  return (
    <ul className="divide-y divide-line">
      {items.map((e) => (
        <li key={e.id} className="px-3 py-2">
          <div className="flex items-center gap-2 text-xs">
            <button className="font-mono text-accent hover:underline" onClick={() => setOpen(open === e.id ? null : e.id)}>
              #{e.id}
            </button>
            <Badge tone={statusTone(e.status)}>{st(e.status)}</Badge>
            <span className="text-faint">{new Date(e.created_at).toLocaleString()}</span>
            <span className="text-faint">{e.duration_s.toFixed(2)} s</span>
            {e.figures.length > 0 && <span className="text-faint">· {e.figures.length} fig.</span>}
            <span className="truncate text-muted font-mono">{e.code.split("\n").find((l) => l.trim() && !l.startsWith('"""') && !l.startsWith("#"))?.slice(0, 60)}</span>
            <Button size="sm" variant="ghost" className="ml-auto" onClick={() => onLoad(e)}>
              {s.load}
            </Button>
          </div>
          {open === e.id && (
            <div className="mt-2 rounded-lg border border-line bg-sunken font-mono text-[12px]">
              <pre className="p-2 whitespace-pre-wrap max-h-48 overflow-auto">{e.stdout}</pre>
              {e.stderr && <pre className="p-2 whitespace-pre-wrap text-err max-h-48 overflow-auto">{e.stderr}</pre>}
              {e.figures.length > 0 && <FigureGallery urls={e.figures.map((f) => `/api/figures/${f}`)} />}
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}

interface Version {
  id: number;
  version: number;
  content: string;
  created_at: string;
}

export function VersionsList({ fileId, refreshKey, onRestored }: { fileId: number | null; refreshKey: number; onRestored: () => void }) {
  const s = useStrings(S);
  const [items, setItems] = useState<Version[]>([]);
  const [open, setOpen] = useState<number | null>(null);
  useEffect(() => {
    if (fileId == null) return setItems([]);
    api.get<Version[]>(`/files/${fileId}/versions`).then(setItems).catch(() => setItems([]));
  }, [fileId, refreshKey]);
  if (!items.length) return <div className="p-4 text-xs text-faint">{s.noVer}</div>;
  return (
    <ul className="divide-y divide-line">
      {items.map((v) => (
        <li key={v.id} className="px-3 py-2 text-xs">
          <div className="flex items-center gap-2">
            <button className="font-mono text-accent hover:underline" onClick={() => setOpen(open === v.id ? null : v.id)}>
              v{v.version}
            </button>
            <span className="text-faint">{new Date(v.created_at).toLocaleString()}</span>
            <span className="text-faint">{v.content.length} car.</span>
            <Button
              size="sm"
              variant="ghost"
              className="ml-auto"
              icon={<RotateCcw className="size-3.5" />}
              onClick={async () => {
                await api.post(`/files/${fileId}/restore/${v.version}`);
                onRestored();
              }}
            >
              {s.restore}
            </Button>
          </div>
          {open === v.id && <pre className="mt-2 p-2 rounded-lg bg-sunken border border-line font-mono text-[12px] max-h-56 overflow-auto">{v.content}</pre>}
        </li>
      ))}
    </ul>
  );
}

export function BottomTabs({ value, onChange, figCount }: { value: PanelTab; onChange: (t: PanelTab) => void; figCount: number }) {
  const s = useStrings(S);
  return (
    <Tabs<PanelTab>
      value={value}
      onChange={onChange}
      tabs={[
        { id: "console", label: s.console, icon: <Terminal className="size-3.5" /> },
        { id: "figures", label: s.figures, icon: <ImageIcon className="size-3.5" />, count: figCount || undefined },
        { id: "history", label: s.history, icon: <History className="size-3.5" /> },
        { id: "versions", label: s.versions, icon: <RotateCcw className="size-3.5" /> },
      ]}
    />
  );
}
