import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: path.resolve(__dirname, 'dist-lib'),
    emptyOutDir: true,
    lib: {
      entry: {
        contracts: path.resolve(__dirname, 'contracts/index.ts'),
        core: path.resolve(__dirname, 'core/index.ts'),
        react: path.resolve(__dirname, 'react/index.js'),
      },
      formats: ['es'],
    },
    rollupOptions: {
      external: ['react', 'react-dom', 'leaflet', 'react-leaflet', 'leaflet.vectorgrid'],
    },
  },
});
