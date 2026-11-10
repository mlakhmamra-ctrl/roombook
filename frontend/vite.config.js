import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Local stand-in for the API gateway: /api/<service>/... → that service's /api/...
// 127.0.0.1 rather than localhost: other local tools (Docker, WSL) may hold the IPv6 ports.
const services = {
  identity: "http://127.0.0.1:8101",
  rooms: "http://127.0.0.1:8102",
  reservations: "http://127.0.0.1:8103",
};

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5180,
    strictPort: true,
    proxy: Object.fromEntries(
      Object.entries(services).map(([name, target]) => [
        `/api/${name}`,
        { target, rewrite: (path) => path.replace(`/api/${name}`, "/api") },
      ]),
    ),
  },
});
