import { defineConfig } from "@playwright/test";

/**
 * Tests de bout en bout : chaque spécification démarre son propre serveur FastAPI (qui sert le
 * frontend compilé) sur une base de données temporaire — voir tests/e2e/server.ts.
 * Prérequis : `npm run build`.
 */
export default defineConfig({
  testDir: "tests/e2e",
  timeout: 180_000,
  expect: { timeout: 30_000 },
  workers: 1,
  reporter: [["list"]],
  use: {
    viewport: { width: 1440, height: 900 },
    trace: "off",
    launchOptions: process.env.QN_CHROMIUM ? { executablePath: process.env.QN_CHROMIUM } : {},
  },
});
