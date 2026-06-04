import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Proxy API + merchant calls to the FastAPI backend so the UI uses relative URLs.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/ucp": "http://127.0.0.1:8000",
      "/.well-known": "http://127.0.0.1:8000",
    },
  },
});
