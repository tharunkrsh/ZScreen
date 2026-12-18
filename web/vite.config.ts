import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    // The Python app serves the built frontend from zscreen/static.
    outDir: '../zscreen/static',
    emptyOutDir: true,
    // The company page (with Recharts) is lazy-loaded into its own chunk.
    chunkSizeWarningLimit: 700,
  },
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
  test: {
    include: ['src/**/*.test.{ts,tsx}'],
  },
});
