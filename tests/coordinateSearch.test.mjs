import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { parseGpsCoordinates } from '../src/utils/coordinateUtils.js';
import { validateAdminInspectionLocation } from '../src/services/assignmentService.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

test('parseGpsCoordinates accepts comma+space, space-only, and comma-no-space formats', () => {
  assert.deepEqual(parseGpsCoordinates('18.5204, 73.8567'), {
    valid: true,
    lat: 18.5204,
    lon: 73.8567,
    error: ''
  });
  assert.deepEqual(parseGpsCoordinates('18.5204 73.8567'), {
    valid: true,
    lat: 18.5204,
    lon: 73.8567,
    error: ''
  });
  assert.deepEqual(parseGpsCoordinates('18.5204,73.8567'), {
    valid: true,
    lat: 18.5204,
    lon: 73.8567,
    error: ''
  });
  assert.deepEqual(parseGpsCoordinates('  -18.5, +73.85  '), {
    valid: true,
    lat: -18.5,
    lon: 73.85,
    error: ''
  });
  assert.deepEqual(parseGpsCoordinates('90, -180'), {
    valid: true,
    lat: 90,
    lon: -180,
    error: ''
  });
});

test('parseGpsCoordinates rejects empty, incomplete, invalid characters, and out-of-range lat/lon', () => {
  for (const blank of ['', '   ', null, undefined]) {
    const res = parseGpsCoordinates(blank);
    assert.equal(res.valid, false);
    assert.match(res.error, /Enter GPS coordinates/i);
  }

  for (const incomplete of ['18.5204', '18.5204,', '18.5204, ', '18.5204, 73.8567, 10']) {
    const res = parseGpsCoordinates(incomplete);
    assert.equal(res.valid, false);
  }

  for (const badChars of ['18.5204, abc', '18.52N, 73.85E', '18.52.04, 73.8567']) {
    const res = parseGpsCoordinates(badChars);
    assert.equal(res.valid, false);
  }

  const highLat = parseGpsCoordinates('91, 73.8567');
  assert.equal(highLat.valid, false);
  assert.match(highLat.error, /Latitude must be between -90 and 90/i);

  const lowLat = parseGpsCoordinates('-90.1, 73.8567');
  assert.equal(lowLat.valid, false);
  assert.match(lowLat.error, /Latitude must be between -90 and 90/i);

  const highLon = parseGpsCoordinates('18.5204, 181');
  assert.equal(highLon.valid, false);
  assert.match(highLon.error, /Longitude must be between -180 and 180/i);

  const lowLon = parseGpsCoordinates('18.5204, -180.5');
  assert.equal(lowLon.valid, false);
  assert.match(lowLon.error, /Longitude must be between -180 and 180/i);
});

test('validateAdminInspectionLocation supports engineer CSRF flow when role is engineer', async () => {
  const originalFetch = globalThis.fetch;
  const calledUrls = [];
  globalThis.fetch = async (url) => {
    calledUrls.push(String(url));
    if (String(url).includes('/api/engineer/auth/me')) {
      return {
        ok: true,
        json: async () => ({
          authenticated: true,
          engineer: { engineer_id: 'ENG-1' },
          csrf_token: 'eng-csrf-123'
        })
      };
    }
    return {
      ok: true,
      json: async () => ({
        success: true,
        data: { valid: true, admin_region_name: 'Pune Municipal Corporation' }
      })
    };
  };
  try {
    const res = await validateAdminInspectionLocation(
      { latitude: 18.5204, longitude: 73.8567 },
      { role: 'engineer' }
    );
    assert.equal(res.valid, true);
    assert.ok(calledUrls.some((u) => u.includes('/api/engineer/auth/me')));
    assert.ok(calledUrls.some((u) => u.includes('/api/v1/inspection-locations/validate')));
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('InspectionLocationPicker integrates GPS coordinate search while preserving map-pin selection and exact coordinates', () => {
  const picker = fs.readFileSync(
    path.join(root, 'src/components/inspections/InspectionLocationPicker.jsx'),
    'utf8'
  );
  const gisMap = fs.readFileSync(path.join(root, 'srams-gis/react/GISMap.jsx'), 'utf8');
  const newInspection = fs.readFileSync(
    path.join(root, 'src/pages/engineer/NewInspection.jsx'),
    'utf8'
  );

  // Coordinate search UI + validation before backend calls
  assert.match(picker, /parseGpsCoordinates\(coordInput\)/);
  assert.match(picker, /Enter coordinates \(e\.g\. 18\.5204, 73\.8567\)/);
  assert.match(picker, /data-testid="coord-search-input"/);
  assert.match(picker, /data-testid="coord-search-btn"/);
  assert.match(picker, /disabled=\{busy\}/);

  // Unified location & nearest-road matching preserving exact coordinates
  assert.match(picker, /locateAndMatchPoint/);
  assert.match(picker, /setFlyToTarget\(\{\s*center:\s*\[lat,\s*lon\],\s*zoom:\s*17\s*\}\)/);
  assert.match(picker, /latitude:\s*lat,\s*longitude:\s*lon/);

  // Map marker popup in GISMap + Engineer staffRole in NewInspection
  assert.match(gisMap, /<Popup>/);
  assert.match(newInspection, /staffRole="engineer"/);

  // Schedule Inspection reuses Dashboard map config (Pune focus, boundaries, reports, tileState) without altering Engineer picker
  const schedulePage = fs.readFileSync(
    path.join(root, 'src/pages/admin/AdminScheduleInspection.jsx'),
    'utf8'
  );
  assert.match(schedulePage, /<InspectionLocationPicker[\s\S]*useDashboardMapConfig/);
  assert.doesNotMatch(newInspection, /useDashboardMapConfig/);
  assert.match(picker, /PUNE_DEFAULT_CENTER\s*=\s*\[18\.5204,\s*73\.8567\]/);
  assert.match(picker, /PUNE_DEFAULT_ZOOM\s*=\s*12/);
  assert.match(picker, /\/api\/v1\/gis\/principal/);
  assert.match(picker, /fetchGisCoverage\(/);
  assert.match(picker, /fetchJurisdictionReports\(/);
  assert.match(picker, /createTileRuntimeState/);
  assert.match(picker, /showBoundaries=\{useDashboardMapConfig\}/);
  assert.match(picker, /showReports=\{useDashboardMapConfig\}/);
});
