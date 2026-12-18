import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Saat pengembangan, /api dan /kebun3d diteruskan ke FastAPI (port 8000).
const api = { target: "http://127.0.0.1:8000", changeOrigin: true };
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": api, "/kebun3d": api } },
});
