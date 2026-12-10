/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The dev server proxies /api to the FastAPI service so the browser never needs
// to know the API origin, and no secrets ever reach frontend code.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    fs: { allow: ["../.."] }, // the example file lives in the repository's examples/ folder
    proxy: {
      "/api": process.env.CODESLOP_API_URL ?? "http://127.0.0.1:8000",
    },
  },
  build: {
    // Monaco is ~2.8 MB minified; it is lazy-loaded only on the analyzer page.
    chunkSizeWarningLimit: 3000,
  },
  preview: {
    proxy: {
      "/api": process.env.CODESLOP_API_URL ?? "http://127.0.0.1:8000",
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
  },
});
