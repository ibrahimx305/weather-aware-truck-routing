import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In local dev the API runs on Django's port 8000; the proxy keeps the
// frontend code same-origin in both dev and production.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
});
