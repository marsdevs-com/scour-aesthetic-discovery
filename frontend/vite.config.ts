import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, proxy API + images to the backend so the frontend speaks same-origin.
// Override target with VITE_API_PROXY (used by docker-compose).
const target = process.env.VITE_API_PROXY || "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/api": { target, changeOrigin: true },
      "/images": { target, changeOrigin: true },
    },
  },
});
