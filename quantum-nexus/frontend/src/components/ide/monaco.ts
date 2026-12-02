/**
 * Configuration de Monaco en mode 100 % local (aucun CDN) : le paquet `monaco-editor` est
 * empaqueté par Vite, le web worker de l'éditeur aussi. Thèmes accordés à la charte.
 */
import { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor";
import EditorWorker from "monaco-editor/editor/editor.worker?worker";

declare global {
  interface Window {
    MonacoEnvironment?: { getWorker: (id: string, label: string) => Worker };
  }
}

let configured = false;

export function setupMonaco() {
  if (configured) return;
  configured = true;
  self.MonacoEnvironment = { getWorker: () => new EditorWorker() };
  loader.config({ monaco });
  monaco.editor.defineTheme("qn-dark", {
    base: "vs-dark",
    inherit: true,
    rules: [
      { token: "comment", foreground: "5f6a86", fontStyle: "italic" },
      { token: "keyword", foreground: "a78bfa" },
      { token: "string", foreground: "7dd3fc" },
      { token: "number", foreground: "f9a8d4" },
      { token: "type", foreground: "4f8cff" },
      { token: "identifier", foreground: "e6eaf5" },
      { token: "delimiter", foreground: "94a0bd" },
    ],
    colors: {
      "editor.background": "#0b101c",
      "editor.foreground": "#e6eaf5",
      "editorLineNumber.foreground": "#3a4560",
      "editorLineNumber.activeForeground": "#94a0bd",
      "editor.lineHighlightBackground": "#121a2b",
      "editor.selectionBackground": "#4f8cff40",
      "editorCursor.foreground": "#4f8cff",
      "editorIndentGuide.background1": "#1b2335",
      "editorWidget.background": "#0e1422",
      "editorWidget.border": "#2a3550",
      "scrollbarSlider.background": "#2a355066",
    },
  });
  monaco.editor.defineTheme("qn-light", {
    base: "vs",
    inherit: true,
    rules: [
      { token: "comment", foreground: "8a92ab", fontStyle: "italic" },
      { token: "keyword", foreground: "7c3aed" },
      { token: "string", foreground: "0369a1" },
      { token: "number", foreground: "be185d" },
      { token: "type", foreground: "2f6bff" },
    ],
    colors: {
      "editor.background": "#ffffff",
      "editor.lineHighlightBackground": "#f3f5fb",
      "editorLineNumber.foreground": "#c7cddd",
      "editorCursor.foreground": "#2f6bff",
      "editor.selectionBackground": "#2f6bff30",
    },
  });
}

export function languageOf(path: string): string {
  const ext = path.split(".").pop()?.toLowerCase();
  return (
    { py: "python", md: "markdown", json: "json", csv: "plaintext", tex: "latex", txt: "plaintext" } as Record<string, string>
  )[ext || ""] || "plaintext";
}

export function backendLanguage(path: string): string {
  const ext = path.split(".").pop()?.toLowerCase();
  return ({ py: "python", md: "markdown", json: "json", csv: "csv", tex: "latex" } as Record<string, string>)[ext || ""] || "text";
}

export function editorFontSize(): number {
  try {
    const v = Number(localStorage.getItem("qn.editor.fontSize"));
    if (v >= 10 && v <= 24) return v;
  } catch {
    /* ignore */
  }
  return 13;
}

export { monaco };
