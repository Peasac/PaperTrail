/// <reference types="vitest" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";

// The dev server proxies /api to the backend so the browser sees one origin
// (same as the hosted setup, where Caddy routes /api; PLAN.md section 11).
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  // Pre-bundle lazily used deps so the dev server never force-reloads open tabs the
  // first time a screen pulls them in (that reload once wiped a scan in progress).
  optimizeDeps: {
    include: [
      "leaflet",
      "react-leaflet",
      "html5-qrcode",
      "three",
      "@react-three/fiber",
      "@react-three/drei",
      "recharts",
      "cytoscape",
      "react-cytoscapejs",
    ],
  },
  server: {
    host: true, // reachable from a phone on the LAN / through the HTTPS tunnel
    port: 5173,
    // Phone browsers need HTTPS for camera and GPS, so phones reach the dev server
    // through a tunnel. Vite refuses unknown Host headers, so allow the tunnel domains.
    allowedHosts: [".trycloudflare.com", ".ngrok-free.app", ".ngrok.app", ".ngrok.io", ".loca.lt"],
    proxy: {
      "/api": { target: process.env.API_PROXY ?? "http://localhost:8000", changeOrigin: true },
    },
  },
  build: {
    chunkSizeWarningLimit: 1000, // the lazy three.js chunk; never loaded on /scan
    rollupOptions: {
      output: {
        // three.js and its React bindings load only when a 3D scene is shown
        // (function form: only the modules actually imported go in, so drei stays tree-shaken)
        manualChunks(id) {
          if (
            /node_modules[\\/](three|three-stdlib|@react-three|troika-|camera-controls|maath|meshline|stats-gl|suspend-react|its-fine|zustand)/.test(
              id,
            )
          ) {
            return "three";
          }
          return undefined;
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
