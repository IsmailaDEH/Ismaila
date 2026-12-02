import { spawn, type ChildProcess } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const BACKEND = resolve(fileURLToPath(new URL(".", import.meta.url)), "../../../backend");

export interface Server {
  url: string;
  dataDir: string;
  stop: () => Promise<void>;
}

/** Démarre uvicorn sur un port libre avec un répertoire de données donné (ou neuf). */
export async function startServer(port: number, dataDir?: string): Promise<Server> {
  const dir = dataDir ?? mkdtempSync(join(tmpdir(), "qn-e2e-"));
  const py = process.env.PYTHON || "python3";
  const proc: ChildProcess = spawn(py, ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", String(port)], {
    cwd: BACKEND,
    env: { ...process.env, QN_DATA_DIR: dir, QN_RESEARCH_OFFLINE: "1" },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let log = "";
  proc.stdout?.on("data", (d) => (log += d));
  proc.stderr?.on("data", (d) => (log += d));
  const url = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 120; i++) {
    try {
      const r = await fetch(`${url}/api/health`);
      if (r.ok) break;
    } catch {
      /* pas encore prêt */
    }
    if (proc.exitCode != null) throw new Error(`serveur arrêté :\n${log}`);
    await new Promise((r) => setTimeout(r, 250));
    if (i === 119) throw new Error(`serveur non prêt :\n${log}`);
  }
  return {
    url,
    dataDir: dir,
    stop: () =>
      new Promise<void>((res) => {
        proc.once("exit", () => res());
        proc.kill("SIGTERM");
        setTimeout(() => proc.kill("SIGKILL"), 5000);
      }),
  };
}
