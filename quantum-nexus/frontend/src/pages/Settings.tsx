/** Réglages : préférences, informations système, configuration IA (variables d'environnement), sauvegarde/restauration. */
import { Bot, Database, Download, HardDrive, Keyboard, Monitor, ShieldCheck, ShieldAlert, Upload } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Badge, Button, Input, KeyHint, Label, Panel, Select, Spinner } from "../components/ui";
import { useI18n, useStrings } from "../i18n";
import { api } from "../lib/api";
import { useApp } from "../lib/app-state";

interface Health {
  status: string;
  version: string;
  engine_version: string;
  simulations: number;
  capabilities: {
    reports: { pandoc: boolean; latex_engine: string | null; chromium: boolean; pdf: boolean };
    sandbox_network_isolated: boolean;
    assistant: string;
    research_offline: boolean;
  };
}
interface SandboxInfo {
  timeout_s: number;
  memory_mb: number;
  network_isolated: boolean;
  modules: string[];
}

const S = {
  fr: {
    prefs: "Préférences", language: "Langue", theme: "Thème", dark: "Sombre", light: "Clair", author: "Nom d'auteur (rapports)",
    motion: "Réduire les animations", fontSize: "Taille de police de l'éditeur", save: "Enregistrer", saved: "Réglages enregistrés",
    system: "Système", version: "Version", engine: "Moteurs de simulation", sims: "simulations", sandbox: "Bac à sable",
    isolated: "réseau isolé (espace de noms)", notIsolated: "réseau non isolé : hook d'audit uniquement — utilisez Docker", limits: "Limites",
    pdf: "Export PDF", latex: "LaTeX", chromium: "Chromium (HTML+MathML)", none: "indisponible", pandoc: "Pandoc",
    research: "API académiques", online: "en ligne (arXiv, Crossref, OpenAlex)", offline: "hors ligne (QN_RESEARCH_OFFLINE=1)",
    ai: "Assistant IA", aiNone: "Aucun modèle : mode référence déterministe (toujours disponible).",
    aiHint: "Le fournisseur se configure par variables d'environnement du serveur (fichier .env non versionné) — aucune clé n'est jamais saisie ni affichée dans l'interface. Redémarrez le serveur après modification.",
    data: "Données", dataHint: "Toutes les données (base SQLite, PDF, figures, rapports) restent sur cette machine, dans le répertoire QN_DATA_DIR (par défaut ~/.quantum-nexus).",
    backup: "Télécharger une sauvegarde complète", restore: "Restaurer depuis une sauvegarde", restored: "Restauration terminée",
    restoreHint: "La restauration est additive : les projets de l'archive sont ajoutés, rien n'est supprimé.",
    shortcuts: "Raccourcis clavier", nav: "Naviguer entre les modules", run: "Exécuter le code / la cellule", snap: "Instantané versionné du fichier",
    send: "Envoyer un message à l'assistant", tabs: "Changer d'onglet (focus sur les onglets)", rename: "Renommer un fichier (explorateur)",
  },
  en: {
    prefs: "Preferences", language: "Language", theme: "Theme", dark: "Dark", light: "Light", author: "Author name (reports)",
    motion: "Reduce motion", fontSize: "Editor font size", save: "Save", saved: "Settings saved",
    system: "System", version: "Version", engine: "Simulation engines", sims: "simulations", sandbox: "Sandbox",
    isolated: "network isolated (namespace)", notIsolated: "network not isolated: audit hook only — use Docker", limits: "Limits",
    pdf: "PDF export", latex: "LaTeX", chromium: "Chromium (HTML+MathML)", none: "unavailable", pandoc: "Pandoc",
    research: "Academic APIs", online: "online (arXiv, Crossref, OpenAlex)", offline: "offline (QN_RESEARCH_OFFLINE=1)",
    ai: "AI assistant", aiNone: "No model: deterministic reference mode (always available).",
    aiHint: "The provider is configured through server environment variables (unversioned .env file) — no key is ever typed or shown in the UI. Restart the server after changes.",
    data: "Data", dataHint: "All data (SQLite database, PDFs, figures, reports) stays on this machine, in the QN_DATA_DIR directory (default ~/.quantum-nexus).",
    backup: "Download a full backup", restore: "Restore from a backup", restored: "Restore complete",
    restoreHint: "Restore is additive: projects from the archive are added, nothing is deleted.",
    shortcuts: "Keyboard shortcuts", nav: "Navigate between modules", run: "Run code / cell", snap: "Versioned file snapshot",
    send: "Send a message to the assistant", tabs: "Switch tabs (tab list focused)", rename: "Rename a file (explorer)",
  },
};

const ENV = `# Ollama (local, gratuit / free)
QN_LLM_PROVIDER=ollama
QN_LLM_MODEL=llama3.1
QN_OLLAMA_URL=http://127.0.0.1:11434

# API compatible OpenAI / OpenAI-compatible API
# QN_LLM_PROVIDER=openai
# QN_OPENAI_BASE_URL=https://…/v1
# QN_OPENAI_API_KEY=…

# Anthropic
# QN_LLM_PROVIDER=anthropic
# QN_ANTHROPIC_API_KEY=…`;

function Row({ k, children }: { k: ReactNode; children: ReactNode }) {
  return (
    <div className="flex items-start gap-3 py-2 border-b border-line last:border-0 text-[13px]">
      <div className="w-40 shrink-0 text-muted">{k}</div>
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}

export default function SettingsPage() {
  const s = useStrings(S);
  const { lang, setLang } = useI18n();
  const { theme, setTheme, toast, reloadProjects } = useApp();
  const [health, setHealth] = useState<Health | null>(null);
  const [sbx, setSbx] = useState<SandboxInfo | null>(null);
  const [ai, setAi] = useState<{ provider: string; model: string | null; available: boolean; detail: string } | null>(null);
  const [author, setAuthor] = useState("");
  const [motion, setMotion] = useState(false);
  const [font, setFont] = useState(() => {
    try {
      return Number(localStorage.getItem("qn.editor.fontSize")) || 13;
    } catch {
      return 13;
    }
  });
  const [restoring, setRestoring] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.get<Health>("/health").then(setHealth).catch(() => {});
    api.get<SandboxInfo>("/sandbox/info").then(setSbx).catch(() => {});
    api.get<typeof ai>("/assistant/status").then(setAi).catch(() => {});
    api
      .get<Record<string, unknown>>("/settings")
      .then((st) => {
        if (typeof st.author_name === "string") setAuthor(st.author_name);
        if (typeof st.reduced_motion === "boolean") setMotion(st.reduced_motion);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("reduce-motion", motion);
  }, [motion]);

  const save = async () => {
    try {
      await api.put("/settings", { language: lang, theme, author_name: author, reduced_motion: motion, editor_font_size: font });
      try {
        localStorage.setItem("qn.editor.fontSize", String(font));
      } catch {
        /* ignore */
      }
      toast(s.saved, "ok");
    } catch (e: any) {
      toast(String(e.message), "err");
    }
  };

  const restore = async (f: File) => {
    setRestoring(true);
    try {
      await api.upload("/restore", f);
      toast(s.restored, "ok");
      reloadProjects();
    } catch (e: any) {
      toast(String(e.message), "err");
    } finally {
      setRestoring(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const c = health?.capabilities;
  return (
    <div className="p-6 max-w-5xl mx-auto grid gap-5 lg:grid-cols-2">
      <Panel title={s.prefs} icon={<Monitor className="size-4" />}>
        <div className="grid gap-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label htmlFor="st-lang">{s.language}</Label>
              <Select id="st-lang" value={lang} onChange={(e) => setLang(e.target.value as "fr" | "en")}>
                <option value="fr">Français</option>
                <option value="en">English</option>
              </Select>
            </div>
            <div>
              <Label htmlFor="st-theme">{s.theme}</Label>
              <Select id="st-theme" value={theme} onChange={(e) => setTheme(e.target.value as "dark" | "light")}>
                <option value="dark">{s.dark}</option>
                <option value="light">{s.light}</option>
              </Select>
            </div>
          </div>
          <div>
            <Label htmlFor="st-author">{s.author}</Label>
            <Input id="st-author" value={author} maxLength={200} onChange={(e) => setAuthor(e.target.value)} />
          </div>
          <div>
            <Label htmlFor="st-font" hint={`${font}px`}>{s.fontSize}</Label>
            <input id="st-font" type="range" min={10} max={20} value={font} onChange={(e) => setFont(Number(e.target.value))} className="w-full" />
          </div>
          <label className="flex items-center gap-2 text-[13px]">
            <input type="checkbox" checked={motion} onChange={(e) => setMotion(e.target.checked)} className="accent-[var(--accent)] size-4" />
            {s.motion}
          </label>
          <Button variant="primary" className="w-fit" onClick={save}>
            {s.save}
          </Button>
        </div>
      </Panel>

      <Panel title={s.system} icon={<HardDrive className="size-4" />}>
        {!health ? (
          <Spinner />
        ) : (
          <div>
            <Row k={s.version}>QUANTUM NEXUS {health.version}</Row>
            <Row k={s.engine}>
              v{health.engine_version} · {health.simulations} {s.sims}
            </Row>
            <Row k={s.sandbox}>
              <span className={`inline-flex items-center gap-1 ${c?.sandbox_network_isolated ? "text-ok" : "text-warn"}`}>
                {c?.sandbox_network_isolated ? <ShieldCheck className="size-4" /> : <ShieldAlert className="size-4" />}
                {c?.sandbox_network_isolated ? s.isolated : s.notIsolated}
              </span>
              {sbx && (
                <div className="text-xs text-muted mt-1">
                  {s.limits} : {sbx.timeout_s} s · {sbx.memory_mb} Mo · {sbx.modules.join(", ")}
                </div>
              )}
            </Row>
            <Row k={s.pdf}>
              {c?.reports.latex_engine ? (
                <Badge tone="ok">{s.latex} · {c.reports.latex_engine}</Badge>
              ) : c?.reports.chromium ? (
                <Badge tone="accent">{s.chromium}</Badge>
              ) : (
                <Badge tone="warn">{s.none}</Badge>
              )}{" "}
              <Badge tone={c?.reports.pandoc ? "ok" : "warn"}>{s.pandoc} {c?.reports.pandoc ? "✓" : "✗"}</Badge>
            </Row>
            <Row k={s.research}>{c?.research_offline ? s.offline : s.online}</Row>
          </div>
        )}
      </Panel>

      <Panel title={s.ai} icon={<Bot className="size-4" />}>
        {ai && (
          <div className="flex flex-wrap items-center gap-2 mb-3">
            <Badge tone={ai.provider === "none" ? "accent" : ai.available ? "ok" : "warn"}>
              {ai.provider}
              {ai.model ? ` · ${ai.model}` : ""}
            </Badge>
            <span className="text-xs text-muted">{ai.provider === "none" ? s.aiNone : ai.detail}</span>
          </div>
        )}
        <p className="text-xs text-muted mb-2 leading-relaxed">{s.aiHint}</p>
        <pre className="rounded-lg border border-line bg-sunken p-3 font-mono text-[11.5px] leading-relaxed overflow-x-auto">{ENV}</pre>
      </Panel>

      <Panel title={s.data} icon={<Database className="size-4" />}>
        <p className="text-xs text-muted mb-4 leading-relaxed">{s.dataHint}</p>
        <div className="flex flex-col gap-2">
          <Button icon={<Download className="size-4" />} className="w-fit" onClick={() => api.download("/backup", `quantum-nexus-backup-${new Date().toISOString().slice(0, 10)}.zip`)}>
            {s.backup}
          </Button>
          <input ref={fileRef} type="file" accept=".zip,.json" className="hidden" onChange={(e) => e.target.files?.[0] && restore(e.target.files[0])} />
          <Button icon={<Upload className="size-4" />} className="w-fit" loading={restoring} onClick={() => fileRef.current?.click()}>
            {s.restore}
          </Button>
          <p className="text-[11px] text-faint">{s.restoreHint}</p>
        </div>
      </Panel>

      <Panel title={s.shortcuts} icon={<Keyboard className="size-4" />} className="lg:col-span-2">
        <div className="grid gap-x-8 md:grid-cols-2">
          <Row k={<><KeyHint>Alt</KeyHint> + <KeyHint>1…8</KeyHint></>}>{s.nav}</Row>
          <Row k={<><KeyHint>Ctrl</KeyHint> + <KeyHint>↵</KeyHint> / <KeyHint>⇧</KeyHint> + <KeyHint>↵</KeyHint></>}>{s.run}</Row>
          <Row k={<><KeyHint>Ctrl</KeyHint> + <KeyHint>S</KeyHint></>}>{s.snap}</Row>
          <Row k={<KeyHint>↵</KeyHint>}>{s.send}</Row>
          <Row k={<><KeyHint>←</KeyHint> <KeyHint>→</KeyHint></>}>{s.tabs}</Row>
          <Row k={<KeyHint>F2</KeyHint>}>{s.rename}</Row>
        </div>
      </Panel>
    </div>
  );
}
