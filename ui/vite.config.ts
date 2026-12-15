import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The built UI goes inside the Python package, where the local server serves it.
// For development, run `matreus-server --port 8765` and `npm run dev`, then open
// http://localhost:5173/#token=<the token matreus-server printed>.
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "../matreus/app/static",
    emptyOutDir: true,
  },
  server: {
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8765",
        changeOrigin: true, // the server only accepts its own Host
        // The server refuses other origins, and the dev server is one: present the server's own. Dev only.
        headers: { origin: "http://127.0.0.1:8765" },
      },
    },
  },
});
