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
    chunkSizeWarningLimit: 500,
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            {
              name: 'react-vendor',
              test: /node_modules[\\/](react|react-dom|react-router|react-router-dom|scheduler)[\\/]/,
              priority: 30,
              maxSize: 380 * 1024,
            },
            {
              name: 'recharts-vendor',
              test: /node_modules[\\/](recharts|d3-|victory-vendor)[\\/]/,
              priority: 20,
              maxSize: 380 * 1024,
            },
            {
              name: 'leaflet-vendor',
              test: /node_modules[\\/]leaflet[\\/]/,
              priority: 20,
              maxSize: 380 * 1024,
            },
            {
              name: 'ui-vendor',
              test: /node_modules[\\/](lucide-react|react-hot-toast)[\\/]/,
              priority: 15,
              maxSize: 380 * 1024,
            },
            {
              name: 'vendor',
              test: /node_modules/,
              priority: 5,
              maxSize: 380 * 1024,
            },
          ],
        },
      },
    },
  },
});
