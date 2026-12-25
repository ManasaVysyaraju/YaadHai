import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The browser only talks to our own backend. Sarvam is called from the backend.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
});
