/** Types partagés — miroir du contrat backend (voir ARCHITECTURE.md). */
export type Lang = "fr" | "en";
export type I18nText = { fr: string; en: string };

export interface ParamSpec {
  name: string;
  label: I18nText;
  default: number | string | boolean;
  unit: string;
  kind: "float" | "int" | "choice" | "bool" | "str";
  min: number | null;
  max: number | null;
  step: number | null;
  choices: string[] | null;
  help: I18nText | null;
  log: boolean;
}

export interface SimMeta {
  id: string;
  domain: "quantum" | "statistical" | "classical" | "engineering";
  title: I18nText;
  summary: I18nText;
  equations: string[];
  assumptions: I18nText[];
  explanation: I18nText;
  params: ParamSpec[];
  references: string[];
  pedagogical: boolean;
  stochastic: boolean;
  streamable: boolean;
  tags: string[];
  engine_version: string;
}

export interface Trace {
  name?: string;
  x?: (number | string | null)[];
  y?: (number | null)[] | (number | null)[][];
  z?: (number | null)[][];
  mode?: string;
  type?: string;
  error_y?: (number | null)[];
  dash?: boolean | string;
  color?: string;
  width?: number;
}

export interface PlotSpec {
  id: string;
  title: I18nText | string;
  x_label: string;
  y_label: string;
  traces: Trace[];
  kind: string;
  log_x: boolean;
  log_y: boolean;
  [k: string]: unknown;
}

export interface FieldSpec {
  id: string;
  kind: string;
  title: I18nText | string;
  data: Record<string, any>;
}

export interface Check {
  name: I18nText | string;
  value: number;
  reference: number;
  error: number;
  mode: "rel" | "abs";
  tol: number;
  passed: boolean;
  unit: string;
  reference_label: string;
}

export interface Scalar {
  value: number | null;
  unit: string;
  label: I18nText | string;
  uncertainty: number | null;
}

export interface SimResult {
  simulation: string;
  engine_version: string;
  params: Record<string, any>;
  seed: number;
  runtime_s: number;
  scalars: Record<string, Scalar>;
  plots: PlotSpec[];
  fields: FieldSpec[];
  animation: { kind: string; dt?: number; frames: any[]; [k: string]: any } | null;
  validation: Check[];
  error_estimate: { name: I18nText | string; value: number; method: I18nText | string }[];
  tables: { id: string; title: I18nText | string; columns: string[]; rows: any[][] }[];
  notes: (I18nText | string)[];
  pedagogical: boolean;
  all_checks_passed: boolean | null;
  run_id?: number;
}

export interface Project {
  id: number;
  name: string;
  description: string;
  objectives: string;
  status: "active" | "paused" | "done" | "archived";
  tags: string[];
  color: string;
  created_at: string;
  updated_at: string;
  counts: { runs: number; tasks: number; tasks_done: number; files: number; reports: number; notes: number };
}

export interface Task {
  id: number;
  project_id: number;
  title: string;
  kind: "task" | "goal" | "milestone" | "event";
  status: "todo" | "doing" | "done";
  priority: number;
  due_date: string | null;
  description: string;
  project_name?: string;
  project_color?: string;
  overdue?: boolean;
}

export interface RunSummary {
  id: number;
  project_id: number | null;
  simulation: string;
  name: string;
  params: Record<string, any>;
  seed: number;
  engine_version: string;
  runtime_s: number;
  all_checks_passed: boolean | null;
  starred: boolean;
  created_at: string;
  scalars: Record<string, { value: number | null; unit: string; label: I18nText | string }>;
}

export interface ProjectFile {
  id: number;
  project_id: number;
  path: string;
  content: string;
  language: string;
  version: number;
  updated_at: string;
}

export interface ExecResult {
  id: number;
  status: "ok" | "error" | "timeout" | "memory" | "killed";
  stdout: string;
  stderr: string;
  figures: string[];
  figure_urls: string[];
  duration_s: number;
  exit_code: number | null;
  network_isolated: boolean;
  limits: { timeout_s: number; memory_mb: number };
}

export interface Paper {
  id: number;
  title: string;
  authors: string[];
  year: number | null;
  venue: string;
  doi: string | null;
  arxiv_id: string | null;
  url: string | null;
  abstract: string;
  source: string;
  metadata_verified: boolean;
  has_pdf: boolean;
  tags: string[];
  read_status: string;
  bibkey: string;
  project_id: number | null;
  n_annotations: number;
  fulltext_chars: number;
}

export interface Report {
  id: number;
  project_id: number | null;
  title: string;
  author: string;
  template: string;
  language: Lang;
  content: string;
  version: number;
  updated_at: string;
}
