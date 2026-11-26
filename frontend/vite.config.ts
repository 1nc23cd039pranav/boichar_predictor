import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5180,
    strictPort: false,
    host: true,
  },
  build: {
    chunkSizeWarningLimit: 550,
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            {
              name: 'react-vendor',
              test: /node_modules[\\/](react|react-dom|react-router|react-router-dom|scheduler)[\\/]/,
              priority: 30,
            },
            {
              // Keep recharts together with reselect / @reduxjs/toolkit / immer to preserve circular module initialization order
              name: 'recharts-vendor',
              test: /node_modules[\\/](recharts|@reduxjs[\\/]toolkit|reselect|react-redux|immer|es-toolkit|victory-vendor|d3-[^\\/]+|use-sync-external-store|decimal\.js-light|tiny-invariant|eventemitter3)[\\/]/,
              priority: 25,
            },
            {
              name: 'leaflet-vendor',
              test: /node_modules[\\/]leaflet[\\/]/,
              priority: 20,
            },
            {
              name: 'ui-vendor',
              test: /node_modules[\\/](lucide-react|react-hot-toast)[\\/]/,
              priority: 15,
            },
          ],
        },
      },
    },
  },
});
