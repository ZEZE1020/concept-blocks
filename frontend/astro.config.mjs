import { defineConfig } from "astro/config";

export default defineConfig({
  output: "static",
  build: {
    format: "directory"
  },
  server: {
    host: "127.0.0.1",
    port: 4321
  },
  vite: {
    server: {
      proxy: {
        "/api": "http://127.0.0.1:8000"
      }
    }
  }
});
