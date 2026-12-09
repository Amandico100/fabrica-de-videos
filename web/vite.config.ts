import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// O painel é servido pela própria API (`fabrica servir`) a partir de web/dist.
// Em desenvolvimento (`npm run dev`), as chamadas /api vão para a API local.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: "./",
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8600",
    },
  },
});
