import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const moduleRoot = path.resolve(__dirname, '..');
const repoRoot = path.resolve(moduleRoot, '..');

// Prefer standalone srams-gis/.env.local if configured, else read repo root env without copying secrets
const resolvedEnvDir = fs.existsSync(path.join(moduleRoot, '.env.local')) ? moduleRoot : repoRoot;
const proxyTarget = process.env.VITE_SRAMS_API_PROXY_TARGET || 'http://127.0.0.1:5000';

export default defineConfig({
  root: __dirname,
  envDir: resolvedEnvDir,
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5174,
    strictPort: true,
    open: false,
    proxy: {
      '/api': {
        target: proxyTarget,
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: path.resolve(moduleRoot, 'dist-demo'),
    emptyOutDir: true,
  },
});
