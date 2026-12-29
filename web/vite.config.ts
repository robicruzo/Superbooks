import { svelte } from "@sveltejs/vite-plugin-svelte";
import { cpSync } from "node:fs";
import { join } from "node:path";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [svelte(), {
    // What PDF.js fetches for some PDFs: fonts, character maps and decoders.
    name: "pdf-extras",
    closeBundle() { for (const d of ["cmaps", "standard_fonts", "wasm", "iccs"]) cpSync(join(import.meta.dirname, "../node_modules/pdfjs-dist", d), join(import.meta.dirname, "../dist/pdf", d), { recursive: true }); },
  }],
  build: { outDir: "../dist", emptyOutDir: true },
  server: { proxy: { "/api": "http://127.0.0.1:4400" } },
});
