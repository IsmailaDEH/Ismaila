/** Assistant scientifique : conversation, tâches guidées, contexte explicite (simulation, run, document, code). */
import clsx from "clsx";
import { Bot, BrainCircuit, Bug, Code2, FileSearch, GraduationCap, Info, NotebookText, Send, Sparkles, Trash2, User } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import type { AssistantReply } from "../components/assistant/AssistantDrawer";
import { RichReply } from "../components/assistant/RichReply";
import { Badge, Button, Label, Select, Spinner, Textarea } from "../components/ui";
import { useI18n, useStrings } from "../i18n";
import { api } from "../lib/api";
import { useApp } from "../lib/app-state";
import type { Paper, ProjectFile, RunSummary, SimMeta } from "../lib/types";

type Task = "chat" | "explain_simulation" | "explain_result" | "debug" | "generate_code" | "exercises" | "summarize_document" | "report_help";

interface Msg {
  role: "user" | "assistant";
  content: string;
  mode?: "llm" | "reference";
  provider?: string;
  task?: string;
  context?: string[];
  error?: boolean;
}

interface Status {
  provider: string;
  model: string | null;
  available: boolean;
  detail: string;
  reference_mode: string;
}

const S = {
  fr: {
    title: "Assistant scientifique",
    refMode: "Mode référence (sans IA)",
    refHint: "Réponses déterministes et vérifiables : documentation des moteurs, résultats calculés, diagnostic d'erreurs, exemples validés, exercices calculés, résumé extractif. Pour un dialogue libre, configurez un modèle local gratuit : QN_LLM_PROVIDER=ollama et QN_LLM_MODEL=llama3.1 (variables d'environnement du serveur ; aucune clé n'est saisie ici).",
    llmMode: "Modèle de langage",
    sections: "Les réponses séparent : résultats calculés · hypothèses · extraits de documents · interprétation.",
    context: "Contexte", sim: "Simulation", run: "Résultat sauvegardé", paper: "Document", code: "Code", stderr: "Erreur (stderr)",
    none: "— aucun —", placeholder: "Posez une question… (Entrée pour envoyer, Maj+Entrée pour une nouvelle ligne)",
    send: "Envoyer", clear: "Effacer la conversation", ctxUsed: "contexte", ref: "référence", empty: "Choisissez une tâche ou posez une question.",
    t_chat: "Question libre", t_explain_simulation: "Expliquer une simulation", t_explain_result: "Expliquer un résultat",
    t_debug: "Analyser une erreur", t_generate_code: "Générer du code", t_exercises: "Exercices corrigés",
    t_summarize_document: "Résumer un document", t_report_help: "Aide à la rédaction",
    q_explain_simulation: "Explique les équations, les hypothèses et la méthode numérique de cette simulation.",
    q_explain_result: "Explique ce résultat et sa validation.",
    q_debug: "Pourquoi ce code échoue-t-il et comment le corriger ?",
    q_generate_code: "Écris un script Python pour ",
    q_exercises: "Propose des exercices corrigés.",
    q_summarize_document: "Résume ce document.",
    q_report_help: "Comment structurer mon rapport ?",
    openIde: "Code ouvert dans l'IDE", needProject: "Sélectionnez d'abord un projet pour y créer le fichier.",
  },
  en: {
    title: "Scientific assistant",
    refMode: "Reference mode (no AI)",
    refHint: "Deterministic, verifiable answers: engine documentation, computed results, error diagnosis, validated examples, computed exercises, extractive summaries. For free dialogue, configure a free local model: QN_LLM_PROVIDER=ollama and QN_LLM_MODEL=llama3.1 (server environment variables; no key is entered here).",
    llmMode: "Language model",
    sections: "Answers separate: computed results · assumptions · document excerpts · interpretation.",
    context: "Context", sim: "Simulation", run: "Saved result", paper: "Document", code: "Code", stderr: "Error (stderr)",
    none: "— none —", placeholder: "Ask a question… (Enter to send, Shift+Enter for a new line)",
    send: "Send", clear: "Clear conversation", ctxUsed: "context", ref: "reference", empty: "Pick a task or ask a question.",
    t_chat: "Free question", t_explain_simulation: "Explain a simulation", t_explain_result: "Explain a result",
    t_debug: "Analyse an error", t_generate_code: "Generate code", t_exercises: "Solved exercises",
    t_summarize_document: "Summarise a document", t_report_help: "Writing help",
    q_explain_simulation: "Explain the equations, assumptions and numerical method of this simulation.",
    q_explain_result: "Explain this result and its validation.",
    q_debug: "Why does this code fail and how do I fix it?",
    q_generate_code: "Write a Python script for ",
    q_exercises: "Suggest solved exercises.",
    q_summarize_document: "Summarise this document.",
    q_report_help: "How should I structure my report?",
    openIde: "Code opened in the IDE", needProject: "Select a project first to create the file in it.",
  },
};

const TASKS: { id: Task; icon: ReactNode }[] = [
  { id: "chat", icon: <Sparkles className="size-3.5" /> },
  { id: "explain_simulation", icon: <BrainCircuit className="size-3.5" /> },
  { id: "explain_result", icon: <Info className="size-3.5" /> },
  { id: "debug", icon: <Bug className="size-3.5" /> },
  { id: "generate_code", icon: <Code2 className="size-3.5" /> },
  { id: "exercises", icon: <GraduationCap className="size-3.5" /> },
  { id: "summarize_document", icon: <FileSearch className="size-3.5" /> },
  { id: "report_help", icon: <NotebookText className="size-3.5" /> },
];

const STORE = "qn.assistant.conversation";

export default function AssistantPage() {
  const s = useStrings(S) as Record<string, string>;
  const { lang, L } = useI18n();
  const { projectId, toast } = useApp();
  const nav = useNavigate();
  const [params] = useSearchParams();
  const [status, setStatus] = useState<Status | null>(null);
  const [sims, setSims] = useState<SimMeta[]>([]);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [papers, setPapers] = useState<Paper[]>([]);
  const [task, setTask] = useState<Task>((params.get("task") as Task) || "chat");
  const [simId, setSimId] = useState(params.get("sim") || "");
  const [runId, setRunId] = useState(params.get("run") || "");
  const [paperId, setPaperId] = useState(params.get("paper") || "");
  const [code, setCode] = useState("");
  const [stderr, setStderr] = useState("");
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [msgs, setMsgs] = useState<Msg[]>(() => {
    try {
      return JSON.parse(localStorage.getItem(STORE) || "[]");
    } catch {
      return [];
    }
  });
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.get<Status>("/assistant/status").then(setStatus).catch(() => {});
    api.get<SimMeta[]>("/simulations").then(setSims).catch(() => {});
    api.get<RunSummary[]>("/runs?limit=200").then(setRuns).catch(() => {});
    api.get<Paper[]>("/papers").then(setPapers).catch(() => {});
  }, []);

  useEffect(() => {
    const ex = params.get("exec");
    if (ex)
      api.get<{ code: string; stderr: string }>(`/executions/${ex}`).then((e) => {
        setCode(e.code);
        setStderr(e.stderr);
        setTask("debug");
      }).catch(() => {});
  }, [params]);

  useEffect(() => {
    try {
      localStorage.setItem(STORE, JSON.stringify(msgs.slice(-60)));
    } catch {
      /* ignore */
    }
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [msgs]);

  const needs = useMemo(
    () => ({
      sim: ["explain_simulation", "chat"].includes(task),
      run: ["explain_result", "chat"].includes(task),
      paper: ["summarize_document", "chat"].includes(task),
      code: ["debug", "chat"].includes(task),
    }),
    [task],
  );

  const selectTask = (t: Task) => {
    setTask(t);
    const q = s[`q_${t}`];
    if (q && !input.trim()) setInput(q);
  };

  const send = async () => {
    const text = input.trim() || s[`q_${task}`] || "";
    if (!text || busy) return;
    const history = [...msgs, { role: "user" as const, content: text }];
    setMsgs(history);
    setInput("");
    setBusy(true);
    try {
      const body: Record<string, unknown> = {
        task,
        lang,
        messages: history.filter((m) => !m.error).slice(-12).map((m) => ({ role: m.role, content: m.content.slice(0, 40000) })),
      };
      if (simId && needs.sim) body.simulation_id = simId;
      if (runId && needs.run) body.run_id = Number(runId);
      if (paperId && needs.paper) body.paper_id = Number(paperId);
      if (needs.code && code.trim()) body.code = code;
      if (needs.code && stderr.trim()) body.stderr = stderr;
      const r = await api.post<AssistantReply>("/assistant/chat", body);
      setMsgs((m) => [...m, { role: "assistant", content: r.reply, mode: r.mode, provider: r.provider, task: r.task, context: r.context_used }]);
    } catch (e: any) {
      setMsgs((m) => [...m, { role: "assistant", content: String(e.message || e), error: true }]);
    } finally {
      setBusy(false);
    }
  };

  const openInIde = async (src: string) => {
    if (projectId == null) {
      toast(s.needProject, "err");
      return;
    }
    try {
      const f = await api.post<ProjectFile>(`/projects/${projectId}/files`, { path: `assistant_${Date.now().toString(36)}.py`, content: src, language: "python" });
      toast(s.openIde, "ok");
      nav(`/ide?project=${projectId}&file=${f.id}`);
    } catch (e: any) {
      toast(String(e.message), "err");
    }
  };

  const llm = status && status.provider !== "none";

  return (
    <div className="h-full flex min-h-0">
      {/* conversation */}
      <div className="flex-1 min-w-0 flex flex-col">
        <div className="px-6 pt-4 pb-3 border-b border-line">
          <div className="flex flex-wrap items-center gap-2">
            {status ? (
              <Badge tone={llm ? (status.available ? "violet" : "warn") : "accent"}>
                {llm ? `${s.llmMode} · ${status.provider}${status.model ? ` · ${status.model}` : ""}` : s.refMode}
              </Badge>
            ) : (
              <Spinner className="size-3" />
            )}
            <span className="text-[11.5px] text-muted">{s.sections}</span>
            {msgs.length > 0 && (
              <Button size="sm" variant="ghost" className="ml-auto" icon={<Trash2 className="size-3.5" />} onClick={() => setMsgs([])}>
                {s.clear}
              </Button>
            )}
          </div>
          {status && (!llm || !status.available) && <p className="mt-2 text-[11.5px] text-faint leading-relaxed max-w-3xl">{llm ? status.detail : s.refHint}</p>}
          <div className="mt-3 flex flex-wrap gap-1.5" role="radiogroup" aria-label="tasks">
            {TASKS.map((t) => (
              <button
                key={t.id}
                role="radio"
                aria-checked={task === t.id}
                onClick={() => selectTask(t.id)}
                className={clsx(
                  "inline-flex items-center gap-1.5 h-7 px-2.5 rounded-full border text-xs transition-colors",
                  task === t.id ? "border-accent text-fg bg-[var(--accent-soft)]" : "border-line text-muted hover:text-fg hover:border-line-strong",
                )}
              >
                {t.icon}
                {s[`t_${t.id}`]}
              </button>
            ))}
          </div>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5" data-testid="chat-log">
          {msgs.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center gap-3 text-muted">
              <div className="size-14 rounded-2xl flex items-center justify-center bg-[linear-gradient(135deg,var(--accent-soft),var(--violet-soft))] border border-line">
                <Bot className="size-7 text-accent" />
              </div>
              <div className="text-sm">{s.empty}</div>
            </div>
          )}
          <div className="max-w-3xl mx-auto flex flex-col gap-5">
            {msgs.map((m, i) => (
              <div key={i} className={clsx("flex gap-3 qn-fade-in", m.role === "user" && "flex-row-reverse")}>
                <div
                  className={clsx(
                    "size-8 shrink-0 rounded-lg flex items-center justify-center border border-line",
                    m.role === "user" ? "bg-sunken text-muted" : "bg-[var(--accent-soft)] text-accent",
                  )}
                >
                  {m.role === "user" ? <User className="size-4" /> : <Bot className="size-4" />}
                </div>
                <div
                  className={clsx(
                    "min-w-0 rounded-xl px-4 py-3",
                    m.role === "user" ? "bg-[var(--accent-soft)] max-w-[80%] whitespace-pre-wrap text-sm" : "qn-panel flex-1",
                    m.error && "border-err text-err",
                  )}
                >
                  {m.role === "assistant" && !m.error && (
                    <div className="flex flex-wrap items-center gap-1 mb-2 text-[11px] text-faint">
                      <Badge tone={m.mode === "llm" ? "violet" : "accent"}>{m.mode === "llm" ? m.provider : s.ref}</Badge>
                      {m.task && m.task !== "chat" && <Badge>{s[`t_${m.task}`] ?? m.task}</Badge>}
                      {m.context?.map((c) => (
                        <Badge key={c}>
                          {s.ctxUsed}: {c}
                        </Badge>
                      ))}
                    </div>
                  )}
                  {m.role === "assistant" && !m.error ? <RichReply text={m.content} onOpenCode={openInIde} /> : m.content}
                </div>
              </div>
            ))}
            {busy && (
              <div className="flex items-center gap-2 text-sm text-muted pl-11">
                <Spinner /> …
              </div>
            )}
            <div ref={endRef} />
          </div>
        </div>

        <form
          className="border-t border-line p-4"
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
        >
          <div className="max-w-3xl mx-auto flex gap-2 items-end">
            <Textarea
              aria-label={s.placeholder}
              rows={2}
              className="resize-none"
              value={input}
              placeholder={s.placeholder}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send();
                }
              }}
            />
            <Button type="submit" variant="primary" icon={<Send className="size-4" />} loading={busy} data-testid="assistant-send">
              {s.send}
            </Button>
          </div>
        </form>
      </div>

      {/* panneau de contexte */}
      <aside className="hidden lg:flex w-[320px] shrink-0 border-l border-line flex-col overflow-y-auto bg-elev/40" aria-label={s.context}>
        <div className="h-10 flex items-center px-4 border-b border-line text-[11px] font-semibold uppercase tracking-wider text-faint">{s.context}</div>
        <div className="p-4 flex flex-col gap-4">
          <div className={clsx(!needs.sim && "opacity-50")}>
            <Label htmlFor="ctx-sim">{s.sim}</Label>
            <Select id="ctx-sim" value={simId} onChange={(e) => setSimId(e.target.value)}>
              <option value="">{s.none}</option>
              {sims.map((m) => (
                <option key={m.id} value={m.id}>
                  {L(m.title)}
                </option>
              ))}
            </Select>
          </div>
          <div className={clsx(!needs.run && "opacity-50")}>
            <Label htmlFor="ctx-run">{s.run}</Label>
            <Select id="ctx-run" value={runId} onChange={(e) => setRunId(e.target.value)}>
              <option value="">{s.none}</option>
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  #{r.id} · {r.name || r.simulation}
                </option>
              ))}
            </Select>
          </div>
          <div className={clsx(!needs.paper && "opacity-50")}>
            <Label htmlFor="ctx-paper">{s.paper}</Label>
            <Select id="ctx-paper" value={paperId} onChange={(e) => setPaperId(e.target.value)}>
              <option value="">{s.none}</option>
              {papers.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title.slice(0, 70)}
                </option>
              ))}
            </Select>
          </div>
          <div className={clsx(!needs.code && "opacity-50")}>
            <Label htmlFor="ctx-code">{s.code}</Label>
            <Textarea id="ctx-code" rows={6} className="font-mono text-[12px]" value={code} onChange={(e) => setCode(e.target.value)} />
          </div>
          <div className={clsx(!needs.code && "opacity-50")}>
            <Label htmlFor="ctx-err">{s.stderr}</Label>
            <Textarea id="ctx-err" rows={5} className="font-mono text-[12px] text-err" value={stderr} onChange={(e) => setStderr(e.target.value)} />
          </div>
        </div>
      </aside>
    </div>
  );
}
