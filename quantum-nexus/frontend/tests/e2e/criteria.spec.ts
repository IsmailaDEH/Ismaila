/**
 * Critères de réussite de bout en bout (navigateur réel + serveur réel + base temporaire).
 * 1 projet → 2 Ising (T) → 3 Schrödinger → 4 état quantique → 5 Python isolé → 6 sauvegarde →
 * 7 redémarrage sans perte → 8 rapport.
 */
import { expect, test, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";
import { startServer, type Server } from "./server";

const SHOTS = process.env.QN_SHOTS ? resolve(process.env.QN_SHOTS) : "";
if (SHOTS) mkdirSync(SHOTS, { recursive: true });
async function shot(page: Page, name: string) {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}.png` });
}

let server: Server;
const PORT = 8765;
const errors: string[] = [];

test.describe.configure({ mode: "serial" });

test.beforeAll(async () => {
  server = await startServer(PORT);
});
test.afterAll(async () => {
  await server?.stop();
});

async function open(page: Page, path: string) {
  page.on("console", (m) => {
    if (m.type() === "error" && !/favicon|ResizeObserver/.test(m.text())) errors.push(`${path}: ${m.text()}`);
  });
  page.on("pageerror", (e) => errors.push(`${path}: ${e.message}`));
  await page.addInitScript(() => {
    localStorage.setItem("qn.lang", JSON.stringify("fr").replaceAll('"', ""));
  });
  await page.goto(server.url + path);
}

let projectId = 0;

test("1. créer un projet scientifique", async ({ page }) => {
  await open(page, "/projects");
  await page.getByRole("button", { name: /nouveau projet|new project/i }).first().click();
  await page.getByLabel(/nom|name/i).first().fill("Transition de phase Ising");
  await page.getByRole("button", { name: /^(créer|create)$/i }).click();
  await expect(page.locator("main").getByText("Transition de phase Ising").first()).toBeVisible();
  const ps = await (await fetch(`${server.url}/api/projects`)).json();
  projectId = ps.find((p: any) => p.name === "Transition de phase Ising").id;
  expect(projectId).toBeGreaterThan(0);
  await shot(page, "01-projets");
});

test("2. Ising : exécuter, changer T, observer, sauvegarder", async ({ page }) => {
  await open(page, "/simulations/ising-2d");
  await page.evaluate((id) => localStorage.setItem("qn.project", String(id)), projectId);
  await page.reload();
  const T = page.getByLabel(/^(Température|Temperature)/).first();
  await T.fill("1.5");
  await page.getByRole("button", { name: /^(exécuter|run)/i }).first().click();
  const m = page.getByTestId("scalar-m");
  await expect(m).toBeVisible();
  const mLow = parseFloat((await m.getAttribute("data-value")) || "NaN");
  await T.fill("3.5");
  await page.getByRole("button", { name: /^(exécuter|run)/i }).first().click();
  await expect.poll(async () => parseFloat((await m.getAttribute("data-value")) || "NaN")).toBeLessThan(0.5);
  expect(mLow).toBeGreaterThan(0.9);
  await shot(page, "02-ising");
});

test("3. Schrödinger : résolution numérique validée", async ({ page }) => {
  await open(page, "/simulations/schrodinger-1d");
  await page.getByRole("button", { name: /^(exécuter|run)/i }).first().click();
  await expect(page.getByTestId("plot-wavefunctions")).toBeVisible();
  await expect(page.getByTestId("validation-status")).toHaveAttribute("data-passed", "true");
  await shot(page, "03-schrodinger");
});

test("4. visualiser un état quantique (sphère de Bloch)", async ({ page }) => {
  await open(page, "/simulations/qubit-bloch");
  await page.getByRole("button", { name: /^(exécuter|run)/i }).first().click();
  await expect(page.locator("canvas").first()).toBeVisible();
  await shot(page, "04-bloch");
});

test("5. exécuter du Python dans le bac à sable", async ({ page }) => {
  await open(page, `/ide?project=${projectId}`);
  await page.evaluate((id) => localStorage.setItem("qn.project", String(id)), projectId);
  await page.reload();
  await page.getByRole("button", { name: /^(exécuter|run)/i }).first().click();
  await expect(page.getByRole("tab", { name: /^Figures/ })).toBeVisible();
  await expect(page.locator("main img").first()).toBeVisible(); // figure matplotlib produite
  await shot(page, "05-ide");
  await page.getByRole("tab", { name: /^Console/ }).click();
  await expect(page.getByText(/Intégrale de sin/)).toBeVisible();
});

test("6–7. sauvegarde puis redémarrage sans perte", async ({ page }) => {
  const r = await fetch(`${server.url}/api/simulations/ising-2d/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ params: { L: 16, T: 2.0, n_meas: 300 }, seed: 7, save: true, project_id: projectId, name: "T=2 sauvegardé" }),
  });
  const saved = await r.json();
  expect(saved.run_id).toBeGreaterThan(0);
  const dataDir = server.dataDir;
  await server.stop();
  server = await startServer(PORT, dataDir); // « fermer puis rouvrir l'application »
  const runs = await (await fetch(`${server.url}/api/runs?project_id=${projectId}`)).json();
  expect(runs.some((x: any) => x.id === saved.run_id && x.seed === 7)).toBeTruthy();
  await open(page, `/projects/${projectId}`);
  await expect(page.locator("main").getByText("Transition de phase Ising").first()).toBeVisible();
});

test("8. générer un rapport scientifique", async ({ page }) => {
  const runs = await (await fetch(`${server.url}/api/runs?project_id=${projectId}`)).json();
  const rep = await (
    await fetch(`${server.url}/api/reports`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "Ising 2D — rapport", template: "lab", project_id: projectId }),
    })
  ).json();
  await fetch(`${server.url}/api/reports/${rep.id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      content: `## Résultats\n\n{{figure:run=${runs[0].id}:plot=timeseries_m|caption=Aimantation|label=fig-m}}\n\n{{scalars:run=${runs[0].id}}}\n\nLa {{ref:fig-m}} montre $m(t)$.`,
    }),
  });
  await open(page, `/reports/${rep.id}`);
  await expect(page.getByTestId("plot-timeseries_m")).toBeVisible();
  await shot(page, "08-rapport");
  const pdf = await fetch(`${server.url}/api/reports/${rep.id}/render?format=pdf`, { method: "POST" });
  if (pdf.status === 200) expect(new Uint8Array(await pdf.arrayBuffer()).slice(0, 4)).toEqual(new Uint8Array([37, 80, 68, 70]));
  else expect(pdf.status).toBe(503);
  const html = await fetch(`${server.url}/api/reports/${rep.id}/render?format=html`, { method: "POST" });
  expect(html.status).toBe(200);
});

test("aucune erreur console", async () => {
  expect(errors).toEqual([]);
});
