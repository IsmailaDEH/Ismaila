/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      // QN_API_PORT permet de lancer plusieurs backends en parallèle (tests, agents)
      "/api": { target: `http://127.0.0.1:${process.env.QN_API_PORT || 8000}`, ws: true, changeOrigin: false },
    },
  },
  build: {
    chunkSizeWarningLimit: 6000,
    rollupOptions: {
      output: {
        manualChunks(id: string) {
          if (id.includes("plotly")) return "plotly";
          if (id.includes("monaco-editor")) return "monaco";
          if (id.includes("/three/")) return "three";
          if (id.includes("katex")) return "katex";
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: [],
  },
});
