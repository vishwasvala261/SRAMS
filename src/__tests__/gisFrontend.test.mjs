import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  CONDITION_COLORS,
  COVERAGE_STATES,
  INDIA_CENTER,
  INDIA_INITIAL_ZOOM,
  REGION_ACTIVATION_META,
  REGION_INTELLIGENCE_TIERS,
  calculateZoomWeight,
  describeZoomTier,
  formatCoverageNotice,
  formatInactiveSelectionNotice,
  resolveCoverageDisplayState
} from '../components/gis/constants.js';
import {
  MAX_FALLBACK_TILE_ERRORS,
  MAX_MANUAL_RETRIES,
  MAX_PRIMARY_TILE_ERRORS,
  createTileRuntimeState,
  reduceTileRuntimeEvent,
  resolveTileProviderConfig
} from '../components/gis/ExternalTileProviderConfig.js';
import {
  buildVectorTileUrl,
  fetchGisCoverage,
  fetchNationalOverview,
  fetchRoadSegmentsBbox,
  fetchRoadSegmentsByIds,
  GisApiError,
  searchRoadSegments,
  submitCitizenReport,
  submitRoadInspection,
  updateRoadMaintenance
} from '../services/gisService.js';
import { AUTH_ROLE_CAPABILITIES } from '../services/authService.js';
import { normalizeDashboardPriority } from '../components/admin/dashboard/priorityConfig.js';

test('GIS condition palette matches agreed 4-state colors', () => {
  assert.equal(CONDITION_COLORS.green, '#16A34A');
  assert.equal(CONDITION_COLORS.yellow, '#EAB308');
  assert.equal(CONDITION_COLORS.red, '#DC2626');
  assert.equal(CONDITION_COLORS.grey, '#6B7280');
});

test('Dashboard keeps missing and unassessed priorities neutral instead of calling them low', () => {
  assert.equal(normalizeDashboardPriority(null), 'Unassessed');
  assert.equal(normalizeDashboardPriority('unassessed'), 'Unassessed');
  assert.equal(normalizeDashboardPriority('critical'), 'immediate');
  assert.equal(normalizeDashboardPriority('medium'), 'moderate');
  assert.equal(normalizeDashboardPriority('low'), 'low');
  assert.equal(normalizeDashboardPriority('pending_review'), 'pending_review');
});

test('India initial view and zoom-dependent weights/tiers are valid', () => {
  assert.deepEqual(INDIA_CENTER, [22.3511, 78.6677]);
  assert.equal(INDIA_INITIAL_ZOOM, 5);
  assert.ok(calculateZoomWeight(5) < calculateZoomWeight(10));
  assert.ok(calculateZoomWeight(10) < calculateZoomWeight(15));
  assert.match(describeZoomTier(5), /National Overview/);
  assert.match(describeZoomTier(9), /State & Regional/);
  assert.match(describeZoomTier(13), /District & City/);
  assert.match(describeZoomTier(16), /Segment Inspection/);
});

test('buildVectorTileUrl constructs MVT endpoint URL with filters', () => {
  const url = buildVectorTileUrl({ condition: 'red', highway: 'primary', priority: 'high', cacheBuster: 3 });
  assert.ok(url.startsWith('/api/v1/gis/tiles/{z}/{x}/{y}.mvt?'));
  assert.ok(url.includes('condition=red'));
  assert.ok(url.includes('highway=primary'));
  assert.ok(url.includes('priority=high'));
  assert.ok(url.includes('v=3'));
  assert.ok(url.includes('network_layer=motorable'));
});

test('fetchRoadSegmentsBbox throws GisApiError when API returns HTTP error', async () => {
  const origFetch = globalThis.fetch;
  globalThis.fetch = async () => ({
    ok: false,
    status: 400,
    json: async () => ({ success: false, error: { code: 'BBOX_REQUIRED', message: 'bbox required' } })
  });
  try {
    await assert.rejects(
      () => fetchRoadSegmentsBbox('68,6,97,37'),
      (err) => err instanceof GisApiError && err.status === 400 && err.code === 'BBOX_REQUIRED'
    );
  } finally {
    globalThis.fetch = origFetch;
  }
});

test('External tile provider adapter configures MapTiler, handles missing key safely, and supports switching', () => {
  const keyed = resolveTileProviderConfig({
    VITE_GIS_TILE_PROVIDER: 'maptiler',
    VITE_MAPTILER_API_KEY: 'sample_test_key',
    VITE_GIS_TILE_MAX_ZOOM: '20'
  });
  assert.equal(keyed.providerId, 'maptiler');
  assert.equal(keyed.isFallbackProvider, false);
  assert.equal(keyed.maxZoom, 20);
  assert.ok(keyed.url.startsWith('https://api.maptiler.com/maps/streets-v2/256/{z}/{x}/{y}.png?key='));
  assert.ok(!keyed.url.includes('undefined'));
  assert.match(keyed.attribution, /MapTiler/);
  assert.match(keyed.attribution, /OpenStreetMap.*contributors/);

  const missingKey = resolveTileProviderConfig({
    VITE_GIS_TILE_PROVIDER: 'maptiler',
    VITE_MAPTILER_API_KEY: ''
  });
  assert.equal(missingKey.providerId, 'osm');
  assert.equal(missingKey.isFallbackProvider, true);
  assert.ok(missingKey.url.includes('tile.openstreetmap.org'));
  assert.ok(!missingKey.url.includes('undefined'));
  assert.match(missingKey.configWarning, /VITE_MAPTILER_API_KEY/);

  const customSwitched = resolveTileProviderConfig({
    VITE_GIS_TILE_PROVIDER: 'custom',
    VITE_GIS_TILE_URL_TEMPLATE: 'https://tiles.example.org/{z}/{x}/{y}.png',
    VITE_GIS_TILE_ATTRIBUTION: '© Example Maps © OpenStreetMap contributors',
    VITE_GIS_TILE_MAX_ZOOM: '18'
  });
  assert.equal(customSwitched.providerId, 'custom');
  assert.equal(customSwitched.isFallbackProvider, false);
  assert.equal(customSwitched.maxZoom, 18);
  assert.equal(customSwitched.url, 'https://tiles.example.org/{z}/{x}/{y}.png');
});

test('Coverage states and notice strictly distinguish unactivated regions from unverified grey segments', () => {
  assert.match(
    formatCoverageNotice([{ region_name: 'Pune Municipal Corporation' }]),
    /activated for Pune Municipal Corporation/
  );
  assert.match(formatCoverageNotice([]), /not yet activated/);
  assert.equal(
    resolveCoverageDisplayState({ viewportInCoverage: false, selectedSegment: null }),
    COVERAGE_STATES.MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE
  );
  assert.equal(
    resolveCoverageDisplayState({ viewportInCoverage: true, selectedSegment: null }),
    COVERAGE_STATES.ROAD_IMPORTED_UNVERIFIED
  );
  assert.equal(
    resolveCoverageDisplayState({
      viewportInCoverage: true,
      selectedSegment: { properties: { condition: 'red' } }
    }),
    COVERAGE_STATES.ROAD_ASSESSED_RED
  );
  assert.equal(
    resolveCoverageDisplayState({
      viewportInCoverage: true,
      selectedSegment: { properties: { condition: 'yellow' } }
    }),
    COVERAGE_STATES.ROAD_ASSESSED_YELLOW
  );
  assert.equal(
    resolveCoverageDisplayState({
      viewportInCoverage: true,
      selectedSegment: { properties: { condition: 'green' } }
    }),
    COVERAGE_STATES.ROAD_ASSESSED_GREEN
  );
});

test('fetchGisCoverage calls /api/v1/gis/coverage with bbox & include_geometry params', async () => {
  const calls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url) => {
    calls.push(url);
    return {
      ok: true,
      json: async () => ({ success: true, data: { active_regions: [], viewport_in_coverage: false } })
    };
  };
  try {
    const res = await fetchGisCoverage({ bbox: '72.8,18.9,72.9,19.1', includeGeometry: true });
    assert.equal(res.viewport_in_coverage, false);
    assert.ok(calls[0].includes('/api/v1/gis/coverage?'));
    assert.ok(calls[0].includes('include_geometry=1'));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test('searchRoadSegments and fetchRoadSegmentsByIds serialize normalization & corridor params', async () => {
  const calls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url) => {
    calls.push(url);
    return {
      ok: true,
      json: async () => ({ success: true, data: { items: [], features: [] } })
    };
  };
  try {
    await searchRoadSegments({ q: 'NH 48', stateId: 'state-mh', lat: 18.52, lon: 73.85 });
    await fetchRoadSegmentsByIds(['seg-1', 'seg-2']);
    assert.ok(calls[0].includes('q=NH+48'));
    assert.ok(calls[0].includes('group_by=corridor'));
    assert.ok(calls[0].includes('lat=18.52'));
    assert.ok(calls[0].includes('lon=73.85'));
    assert.ok(calls[1].includes('segment_ids=seg-1%2Cseg-2'));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test('MapTiler-to-OSM runtime fallback trips after bounded errors without infinite retry loops', () => {
  const initialCfg = resolveTileProviderConfig({
    VITE_GIS_TILE_PROVIDER: 'maptiler',
    VITE_MAPTILER_API_KEY: 'sample_test_key'
  });
  let state = createTileRuntimeState(initialCfg);
  assert.equal(state.mode, 'primary');
  assert.equal(state.activeConfig.providerId, 'maptiler');

  // Transient error reset on successful TILE_LOAD
  state = reduceTileRuntimeEvent(state, { type: 'TILE_ERROR' });
  assert.equal(state.primaryErrorCount, 1);
  state = reduceTileRuntimeEvent(state, { type: 'TILE_LOAD' });
  assert.equal(state.primaryErrorCount, 0);
  assert.equal(state.mode, 'primary');

  // Consecutive MAX_PRIMARY_TILE_ERRORS switches cleanly ONCE to OSM fallback
  for (let i = 0; i < MAX_PRIMARY_TILE_ERRORS; i += 1) {
    state = reduceTileRuntimeEvent(state, { type: 'TILE_ERROR' });
  }
  assert.equal(state.mode, 'runtime_fallback');
  assert.equal(state.activeConfig.providerId, 'osm');
  assert.match(state.fallbackReason, /OpenStreetMap fallback/);

  // Fallback errors also bounded -> transitions cleanly to terminal 'unavailable'
  for (let i = 0; i < MAX_FALLBACK_TILE_ERRORS; i += 1) {
    state = reduceTileRuntimeEvent(state, { type: 'TILE_ERROR' });
  }
  assert.equal(state.mode, 'unavailable');
  const frozenRef = state;
  assert.equal(reduceTileRuntimeEvent(state, { type: 'TILE_ERROR' }), frozenRef);

  // Manual retry is strictly bounded by MAX_MANUAL_RETRIES
  for (let r = 0; r < MAX_MANUAL_RETRIES + 2; r += 1) {
    state = reduceTileRuntimeEvent(state, { type: 'MANUAL_RETRY_PRIMARY' });
    for (let i = 0; i < MAX_PRIMARY_TILE_ERRORS; i += 1) {
      state = reduceTileRuntimeEvent(state, { type: 'TILE_ERROR' });
    }
  }
  assert.equal(state.manualRetriesUsed, MAX_MANUAL_RETRIES);
});

test('National region activation tiers and inactive selection notices stay distinct from road conditions', async () => {
  assert.equal(REGION_INTELLIGENCE_TIERS.AWAITING_ACTIVATION, 'awaiting_activation');
  assert.equal(REGION_ACTIVATION_META.length, 4);
  const notice = formatInactiveSelectionNotice({ name: 'Karnataka', region_type: 'state' });
  assert.match(notice, /Karnataka \(state\)/);
  assert.match(notice, /not yet activated/);

  const calls = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url) => {
    calls.push(url);
    return {
      ok: true,
      json: async () => ({ success: true, data: { hierarchy: { states: 28, union_territories: 8 } } })
    };
  };
  try {
    const ov = await fetchNationalOverview();
    assert.equal(ov.hierarchy.states, 28);
    assert.ok(calls[0].endsWith('/api/v1/gis/national-overview'));
  } finally {
    globalThis.fetch = origFetch;
  }
});

test('RoleSection links Civil Engineer portal cleanly and staff/citizen GIS client methods match contracts', () => {
  assert.equal(AUTH_ROLE_CAPABILITIES.ADMINISTRATION.status, 'implemented');
  assert.equal(AUTH_ROLE_CAPABILITIES.CIVIL_ENGINEER.status, 'implemented');
  assert.equal(typeof submitCitizenReport, 'function');
  assert.equal(typeof submitRoadInspection, 'function');
  assert.equal(typeof updateRoadMaintenance, 'function');

  const testDir = path.dirname(fileURLToPath(import.meta.url));
  const roleSection = fs.readFileSync(path.resolve(testDir, '../components/RoleSection.jsx'), 'utf8');
  assert.ok(!roleSection.includes('Placeholder:'));
  assert.ok(roleSection.includes('to="/engineer/login"'));
  assert.ok(fs.existsSync(path.resolve(testDir, '../pages/admin/EngineerLogin.jsx')));

  const natPage = fs.readFileSync(path.resolve(testDir, '../pages/gis/NationalGISPage.jsx'), 'utf8');
  assert.ok(natPage.includes('useCallback'), 'NationalGISPage must memoize callbacks to prevent GIS client churn');
});

test('Inspection Location Picker uses the authenticated OSM preview route and labels candidate quality', () => {
  const testDir = path.dirname(fileURLToPath(import.meta.url));
  const picker = fs.readFileSync(path.resolve(testDir, '../components/inspections/InspectionLocationPicker.jsx'), 'utf8');
  assert.equal((picker.match(/\/api\/v1\/osm\/roads\/search/g) || []).length, 2);
  assert.ok(!picker.includes('/api/v1/gis/osm/roads/search'));
  assert.ok(picker.includes('Preview validation:'));
  assert.ok(picker.includes('External roads are previews, not SRAMS assets.'));
});
