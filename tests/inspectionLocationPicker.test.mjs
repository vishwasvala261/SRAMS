import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { searchAdminInspectionLocations } from '../src/services/assignmentService.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

test('area search is an explicit authenticated request and forwards cancellation', async () => {
  const originalFetch = globalThis.fetch;
  const controller = new AbortController();
  let requestedUrl = '';
  let requestedSignal = null;
  globalThis.fetch = async (url, options) => {
    requestedUrl = String(url);
    requestedSignal = options.signal;
    return {
      ok: true,
      json: async () => ({ success: true, data: { items: [{ name: 'Server result' }] } }),
    };
  };
  try {
    const result = await searchAdminInspectionLocations('Test Area', { signal: controller.signal });
    assert.deepEqual(result.items, [{ name: 'Server result' }]);
    assert.match(requestedUrl, /\/api\/v1\/inspection-locations\/search\?q=Test%20Area/);
    assert.equal(requestedSignal, controller.signal);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('map control stays beside the existing assignment road ID field', () => {
  const page = fs.readFileSync(path.join(root, 'src/pages/admin/AdminScheduleInspection.jsx'), 'utf8');
  const rowStart = page.indexOf('className="srams-asgn-lookup-row"');
  const field = page.indexOf('id="asgn-road-id"');
  const button = page.indexOf('data-testid="pick-inspection-location-btn"');
  const rowEnd = page.indexOf('</div>', button);
  assert.ok(rowStart >= 0 && field > rowStart && button > field && rowEnd > button);
  assert.ok(page.includes('createAdminAssignment('));
});

test('picker separates area search, exact pin jurisdiction validation and road matching', () => {
  const picker = fs.readFileSync(path.join(root, 'src/components/inspections/InspectionLocationPicker.jsx'), 'utf8');
  assert.match(picker, /onSubmit=\{searchPlaces\}/);
  assert.match(picker, /searchAdminInspectionLocations\(term/);
  assert.match(picker, /\/api\/v1\/osm\/roads\/search/);
  assert.doesNotMatch(picker, /\/api\/v1\/gis\/osm\/roads\/search/);
  assert.match(picker, /externalRoadFeatures=\{osmFeatures\}/);
  assert.match(picker, /OSM identifier:/);
  assert.match(picker, /SRAMS road ID: — · SRAMS segment ID: —/);
  assert.match(picker, /Find roads in current map view/);
  assert.match(picker, /validateAdminInspectionLocation\(/);
  assert.match(picker, /road-segments\/nearest/);
  assert.ok(picker.indexOf('await validateAdminInspectionLocation') < picker.indexOf('road-segments/nearest'));
  assert.match(picker, /manual_pin_confirmed/);
  assert.match(picker, /Use as pin location/);
  assert.match(picker, /boundary_status === 'provider_unverified'/);
  for (const locality of ['Swargate', 'Bibwewadi', 'Shivajinagar', 'Kothrud', 'Hadapsar']) {
    assert.equal(picker.includes(locality), false, `picker must not hardcode ${locality}`);
  }
});
