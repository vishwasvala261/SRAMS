import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const sramsGisRoot = path.resolve(__dirname, '../..');
const nmRoot = fs.existsSync(path.join(sramsGisRoot, 'node_modules/react'))
  ? path.join(sramsGisRoot, 'node_modules')
  : path.resolve(sramsGisRoot, '../node_modules');

export default defineConfig({
  root: __dirname,
  plugins: [react()],
  resolve: {
    alias: {
      react: path.join(nmRoot, 'react'),
      'react-dom': path.join(nmRoot, 'react-dom'),
      leaflet: path.join(nmRoot, 'leaflet'),
      'react-leaflet': path.join(nmRoot, 'react-leaflet'),
      'leaflet.vectorgrid': path.join(nmRoot, 'leaflet.vectorgrid'),
    },
  },
  build: {
    outDir: path.resolve(__dirname, 'dist'),
    emptyOutDir: true,
  },
});
