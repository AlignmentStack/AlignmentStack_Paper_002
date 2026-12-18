import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// /api/* is forwarded to the FastAPI backend. API_TARGET is set by docker-compose
// (http://backend:8000, inside the Paper 002 network); when running locally it defaults to
// Paper 002's backend on localhost:8001. Local dev serves on 5174 (Paper 001 uses 5173).
const apiTarget = process.env.API_TARGET ?? "http://localhost:8001";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: { "/api": { target: apiTarget, rewrite: (p) => p.replace(/^\/api/, "") } },
  },
});
