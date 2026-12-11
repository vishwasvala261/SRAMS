import { defineConfig } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { randomUUID } from 'node:crypto';

const runId = `srams-phase3c1-${new Date().toISOString().replaceAll(':', '-')}-${randomUUID().slice(0, 8)}`;
const tempRoot = path.join('D:', 'SRAMS_TEST_TMP', 'phase3c1', runId);
await mkdir(tempRoot, { recursive: true });
process.env.SRAMS_E2E_DB_PATH = path.join(tempRoot, 'srams-e2e.sqlite');
process.env.SRAMS_AUTO_SCHEMA_BOOTSTRAP = '0';
process.env.DB_MIGRATION_ENABLED = 'false';

export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: false,
  workers: 1,
  timeout: 60000,
  expect: { timeout: 10000 },
  reporter: [['list'], ['json', { outputFile: path.join(tempRoot, 'playwright-results.json') }]],
  outputDir: path.join(tempRoot, 'test-results'),
  use: {
    baseURL: 'http://127.0.0.1:5173',
    browserName: 'chromium',
    channel: 'msedge',
    headless: true,
    trace: 'retain-on-failure',
    screenshot: 'off',
    video: 'off',
  },
  webServer: [
    {
      command: 'D:\\Siddhant_SY_VIT\\EDI_1\\tmp_yolo_venv\\Scripts\\python.exe scripts\\run_e2e_backend.py',
      url: 'http://127.0.0.1:5000/api/locations/health',
      reuseExistingServer: false,
      timeout: 60000,
      env: { SRAMS_E2E_DB_PATH: process.env.SRAMS_E2E_DB_PATH, SRAMS_AUTO_SCHEMA_BOOTSTRAP: '0', DB_MIGRATION_ENABLED: 'false' },
    },
    {
      command: 'npm run dev -- --host 127.0.0.1',
      url: 'http://127.0.0.1:5173',
      reuseExistingServer: false,
      timeout: 60000,
      env: { SRAMS_AUTO_SCHEMA_BOOTSTRAP: '0', DB_MIGRATION_ENABLED: 'false' },
    },
  ],
});
