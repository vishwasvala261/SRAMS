import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { SRAMS_GIS_CONTRACT_VERSION } from '../../dist-lib/contracts.js';
import { createGisClient, INDIA_CENTER } from '../../dist-lib/core.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
assert.equal(SRAMS_GIS_CONTRACT_VERSION, '1.0.0');
assert.deepEqual(INDIA_CENTER, [22.3511, 78.6677]);

const customClient = createGisClient({
  baseUrl: 'https://thirdparty.example/api/v1',
  getAuthToken: () => 'custom-jwt',
});
assert.equal(
  customClient.buildVectorTileUrl({ condition: 'red', cacheBuster: 9 }),
  'https://thirdparty.example/api/v1/gis/tiles/{z}/{x}/{y}.mvt?network_layer=motorable&condition=red&v=9'
);

const hostJs = fs.readFileSync(path.join(__dirname, 'src/HostApp.jsx'), 'utf8');
assert.ok(!hostJs.includes('src/pages/') && !hostJs.includes('Navbar') && !hostJs.includes('AdminLogin'));

const distAssets = fs.readdirSync(path.join(__dirname, 'dist/assets'));
const jsAsset = distAssets.find((f) => f.endsWith('.js'));
assert.ok(jsAsset, 'Expected compiled host-consumer Vite JS bundle');
const bundleText = fs.readFileSync(path.join(__dirname, 'dist/assets', jsAsset), 'utf8');
assert.ok(bundleText.includes('Municipal Portal Host App'));
assert.ok(!bundleText.includes('HomePage'), 'Main website components must not leak into external host bundle');

console.log('External host-consumer portability verification PASSED:', jsAsset);
