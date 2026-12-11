import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  searchAdminInspectionLocations,
  validateAdminInspectionLocation,
} from '../src/services/assignmentService.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

test('area search service helper remains an explicit authenticated request for dashboard callers', async () => {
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

test('validateAdminInspectionLocation forwards cancellation signal', async () => {
  const originalFetch = globalThis.fetch;
  const controller = new AbortController();
  let requestedUrl = '';
  let requestedSignal = null;
  globalThis.fetch = async (url, options) => {
    requestedUrl = String(url);
    requestedSignal = options?.signal ?? null;
    if (requestedUrl.includes('/csrf')) {
      return { ok: true, json: async () => ({ success: true, csrf_token: 'csrf-test' }) };
    }
    return {
      ok: true,
      json: async () => ({ success: true, data: { valid: true, admin_region_name: 'Test City' } }),
    };
  };
  try {
    const result = await validateAdminInspectionLocation(
      { latitude: 18.52, longitude: 73.85 },
      { signal: controller.signal }
    );
    assert.equal(result.valid, true);
    assert.match(requestedUrl, /\/api\/v1\/inspection-locations\/validate/);
    assert.equal(requestedSignal, controller.signal);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('map control stays beside the existing assignment road ID field and uses read-only map-populated fields', () => {
  const page = fs.readFileSync(path.join(root, 'src/pages/admin/AdminScheduleInspection.jsx'), 'utf8');
  const rowStart = page.indexOf('className="srams-asgn-lookup-row"');
  const field = page.indexOf('id="asgn-road-id"');
  const button = page.indexOf('data-testid="pick-inspection-location-btn"');
  const rowEnd = page.indexOf('</div>', button);
  assert.ok(rowStart >= 0 && field > rowStart && button > field && rowEnd > button);
  assert.ok(page.includes('createAdminAssignment('));
  assert.match(page, /location_match_status === 'matched'/);
  assert.doesNotMatch(page, /lookupRoadById/);
  assert.doesNotMatch(page, /Unmatched manual pin/);
});

test('picker uses direct map-pin validation and nearest SRAMS road matching without search or manual-pin override', () => {
  const picker = fs.readFileSync(path.join(root, 'src/components/inspections/InspectionLocationPicker.jsx'), 'utf8');
  assert.match(picker, /<GISMap[\s\S]*onMapClick=\{readOnly \? null : handleMapClick\}/);
  assert.match(picker, /validateAdminInspectionLocation\(/);
  assert.match(picker, /\/api\/v1\/road-segments\/nearest\?lat=/);
  assert.ok(picker.indexOf('await validateAdminInspectionLocation') < picker.indexOf('/api/v1/road-segments/nearest'));
  assert.match(picker, /pinSequence/);
  assert.match(picker, /AbortController/);
  assert.match(picker, /selection\?\.location_match_status === 'matched' &&[\s\S]*selection\?\.road_segment_id &&[\s\S]*selection\?\.road_id/);
  assert.match(picker, /Parent Road ID/);
  assert.match(picker, /Road Type/);
  assert.match(picker, /Match Distance/);
  assert.match(picker, /Match Status/);

  // Removed search & unmatched manual-pin controls
  assert.doesNotMatch(picker, /searchPlaces/);
  assert.doesNotMatch(picker, /searchAdminInspectionLocations/);
  assert.doesNotMatch(picker, /\/api\/v1\/osm\/roads\/search/);
  assert.doesNotMatch(picker, /Find roads in current map view/);
  assert.doesNotMatch(picker, /manual_pin_confirmed/);
  assert.doesNotMatch(picker, /Use as pin location/);
});
