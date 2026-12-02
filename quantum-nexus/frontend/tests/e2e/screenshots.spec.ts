/** Captures d'écran réelles pour la documentation (QN_SHOTS=…). Données issues de calculs réels. */
import { expect, test } from "@playwright/test";
import { startServer, type Server } from "./server";

let server: Server;
test.beforeAll(async () => {
  server = await startServer(8766);
  const post = (u: string, b: unknown) =>
    fetch(server.url + u, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) }).then((r) => r.json());
  const p = await post("/api/projects", { name: "Transition de phase Ising", description: "Étude Monte-Carlo du modèle d'Ising 2D", objectives: "- Retrouver $T_c$ d'Onsager\n- Étudier la taille finie" });
  await post(`/api/projects/${p.id}/tasks`, { title: "Balayage en température L=32", due_date: "2026-12-10" });
  await post(`/api/projects/${p.id}/tasks`, { title: "Rédiger le compte rendu", kind: "milestone", due_date: "2026-12-18" });
  for (const T of [1.5, 2.0, 3.5]) await post("/api/simulations/ising-2d/run", { params: { L: 32, T }, seed: 1, save: true, project_id: p.id, name: `Ising T=${T}` });
  await post("/api/simulations/schrodinger-1d/run", { params: {}, seed: 1, save: true, project_id: p.id });
  await post("/api/sandbox/run", { code: "print('ok')", project_id: p.id });
});
test.afterAll(async () => server?.stop());

const SHOTS = process.env.QN_SHOTS || "/tmp/qn-shots";

test("captures", async ({ page }) => {
  test.skip(!process.env.QN_SHOTS, "QN_SHOTS non défini");
  await page.addInitScript(() => localStorage.setItem("qn.lang", "fr"));
  await page.goto(server.url + "/");
  await expect(page.locator("main")).toContainText(/Ising/);
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${SHOTS}/00-dashboard.png` });

  await page.goto(server.url + "/simulations/ising-2d");
  await page.getByLabel(/^Mode/).first().selectOption("scan");
  await page.getByRole("button", { name: /^Exécuter/ }).first().click();
  await expect(page.getByTestId("plot-heat_capacity")).toBeVisible({ timeout: 60_000 });
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${SHOTS}/02b-ising-scan.png` });

  await page.goto(server.url + "/lab3d");
  await page.getByTestId("run-lab3d").click();
  await page.waitForTimeout(2500);
  await page.screenshot({ path: `${SHOTS}/06-lab3d.png` });

  await page.goto(server.url + "/assistant?sim=ising-2d&task=explain_simulation");
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${SHOTS}/07-assistant.png` });

  await page.goto(server.url + "/simulations");
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${SHOTS}/09-catalogue.png` });
});
