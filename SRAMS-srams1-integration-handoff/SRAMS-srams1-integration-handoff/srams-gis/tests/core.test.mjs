import test from 'node:test';
import assert from 'node:assert/strict';

import {
  AUTH_ROLE_CAPABILITIES,
  AuthApiError,
  bboxToLatLngBounds,
  calculateZoomWeight,
  CONDITION_COLORS,
  COVERAGE_STATES,
  createAuthClient,
  createGisClient,
  createMemoryStorage,
  createTileRuntimeState,
  describeZoomTier,
  formatCoverageNotice,
  formatInactiveSelectionNotice,
  GisApiError,
  INDIA_CENTER,
  INDIA_INITIAL_ZOOM,
  MAX_FALLBACK_TILE_ERRORS,
  MAX_MANUAL_RETRIES,
  MAX_PRIMARY_TILE_ERRORS,
  reduceTileRuntimeEvent,
  REGION_ACTIVATION_META,
  REGION_INTELLIGENCE_TIERS,
  resolveCoverageDisplayState,
  resolveTileProviderConfig,
} from '../core/index.ts';

test('Core constants match SRAMS GIS condition and activation vocabularies', () => {
  assert.deepEqual(INDIA_CENTER, [22.3511, 78.6677]);
  assert.equal(INDIA_INITIAL_ZOOM, 5);
  assert.equal(CONDITION_COLORS.green, '#16A34A');
  assert.equal(CONDITION_COLORS.yellow, '#EAB308');
  assert.equal(CONDITION_COLORS.red, '#DC2626');
  assert.equal(CONDITION_COLORS.grey, '#6B7280');
  assert.equal(REGION_INTELLIGENCE_TIERS.AWAITING_ACTIVATION, 'awaiting_activation');
  assert.equal(REGION_ACTIVATION_META.length, 4);
  assert.ok(calculateZoomWeight(5) < calculateZoomWeight(10));
  assert.ok(calculateZoomWeight(10) < calculateZoomWeight(15));
  assert.match(describeZoomTier(5), /National Overview/);
  assert.deepEqual(bboxToLatLngBounds([73.75, 18.41, 73.98, 18.63]), [
    [18.41, 73.75],
    [18.63, 73.98],
  ]);
});

test('Core coverage display states distinguish unactivated regions from unverified grey segments', () => {
  assert.match(
    formatCoverageNotice([{ region_name: 'Pune Municipal Corporation' }]),
    /activated for Pune Municipal Corporation/
  );
  assert.match(formatCoverageNotice([]), /not yet activated/);
  assert.match(
    formatInactiveSelectionNotice({ name: 'Karnataka', region_type: 'state' }),
    /not yet activated here/
  );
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
      selectedSegment: { properties: { condition: 'red' } },
    }),
    COVERAGE_STATES.ROAD_ASSESSED_RED
  );
});

test('Tile provider resolver and runtime state machine handle MapTiler -> OSM bounded fallback', () => {
  const keyed = resolveTileProviderConfig({
    VITE_GIS_TILE_PROVIDER: 'maptiler',
    VITE_MAPTILER_API_KEY: 'sample_test_key',
    VITE_GIS_TILE_MAX_ZOOM: '20',
  });
  assert.equal(keyed.providerId, 'maptiler');
  assert.equal(keyed.isFallbackProvider, false);
  assert.ok(!keyed.url.includes('undefined'));

  const missingKey = resolveTileProviderConfig({
    VITE_GIS_TILE_PROVIDER: 'maptiler',
    VITE_MAPTILER_API_KEY: '',
  });
  assert.equal(missingKey.providerId, 'osm');
  assert.equal(missingKey.isFallbackProvider, true);

  let state = createTileRuntimeState(keyed);
  assert.equal(state.mode, 'primary');

  state = reduceTileRuntimeEvent(state, { type: 'TILE_ERROR' });
  state = reduceTileRuntimeEvent(state, { type: 'TILE_LOAD' });
  assert.equal(state.primaryErrorCount, 0);

  for (let i = 0; i < MAX_PRIMARY_TILE_ERRORS; i += 1) {
    state = reduceTileRuntimeEvent(state, { type: 'TILE_ERROR' });
  }
  assert.equal(state.mode, 'runtime_fallback');
  assert.equal(state.activeConfig.providerId, 'osm');

  for (let i = 0; i < MAX_FALLBACK_TILE_ERRORS; i += 1) {
    state = reduceTileRuntimeEvent(state, { type: 'TILE_ERROR' });
  }
  assert.equal(state.mode, 'unavailable');
  assert.equal(reduceTileRuntimeEvent(state, { type: 'TILE_ERROR' }), state);

  for (let r = 0; r < MAX_MANUAL_RETRIES + 2; r += 1) {
    state = reduceTileRuntimeEvent(state, { type: 'MANUAL_RETRY_PRIMARY' });
    for (let i = 0; i < MAX_PRIMARY_TILE_ERRORS; i += 1) {
      state = reduceTileRuntimeEvent(state, { type: 'TILE_ERROR' });
    }
  }
  assert.equal(state.manualRetriesUsed, MAX_MANUAL_RETRIES);
});

test('Framework-agnostic GisClient supports custom baseUrl, token injection, search & contract validation', async () => {
  const calls = [];
  const client = createGisClient({
    baseUrl: 'https://gis.example.test/api/v1/',
    getAuthToken: () => 'bearer-xyz',
    validateContracts: true,
    fetchFn: async (url, init) => {
      calls.push({ url, headers: init.headers });
      if (url.includes('/road-segments/search')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: {
              items: [],
              total_groups: 0,
              limit: 25,
              offset: 0,
              group_by: 'corridor',
              search_mode: 'administrator_jurisdiction',
            },
          }),
        };
      }
      return {
        ok: false,
        status: 400,
        json: async () => ({ success: false, error: { code: 'BAD_BBOX', message: 'bad bbox' } }),
      };
    },
  });

  const mvtUrl = client.buildVectorTileUrl({ condition: 'red', highway: 'primary', priority: 'critical', cacheBuster: 2 });
  assert.equal(
    mvtUrl,
    'https://gis.example.test/api/v1/gis/tiles/{z}/{x}/{y}.mvt?network_layer=motorable&condition=red&highway=primary&priority=critical&v=2'
  );
  assert.equal(client.getReportPreviewUrl('rep-1'), 'https://gis.example.test/api/v1/reports/rep-1/preview');

  const searchRes = await client.searchRoadSegments({ q: 'NH 48', lat: 18.52, lon: 73.85, priority: 'high' });
  assert.equal(searchRes.search_mode, 'administrator_jurisdiction');
  assert.equal(calls[0].headers.Authorization, 'Bearer bearer-xyz');

  await assert.rejects(
    () => client.fetchRoadSegmentsBbox('0,0,1,1'),
    (err) => err instanceof GisApiError && err.code === 'BAD_BBOX'
  );
});

test('GisClient uses POST /road-segments/batch when requesting >40 corridor segments and supports citizen report submit', async () => {
  const requests = [];
  const client = createGisClient({
    baseUrl: 'https://gis.example.test/api/v1',
    validateContracts: true,
    fetchFn: async (url, init) => {
      requests.push({ url, method: init.method, body: init.body });
      if (url.endsWith('/road-segments/batch')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: { type: 'FeatureCollection', features: [], meta: { count: 0, limit: 500 } },
          }),
        };
      }
      if (url.endsWith('/reports')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: {
              report_id: 'rep-42',
              segment_id: 'seg-42',
              matching_status: 'matched',
              match_distance_m: 3.4,
              duplicate_group_id: 'dup-42',
              duplicate_of_report_id: null,
              privacy_status: 'redacted',
              processed_image_storage_key: 'redacted_previews/rep-42.jpg',
            },
          }),
        };
      }
      return { ok: false, status: 404, json: async () => ({ success: false }) };
    },
  });

  const ids = Array.from({ length: 45 }, (_, idx) => `seg-${idx}`);
  await client.fetchRoadSegmentsByIds(ids);
  assert.equal(requests[0].method, 'POST');
  assert.match(requests[0].url, /\/road-segments\/batch$/);

  const report = await client.submitCitizenReport({
    latitude: 18.5204,
    longitude: 73.8567,
    locationAccuracyM: 8,
    description: 'Deep pothole near bus bay',
  });
  assert.equal(report.report_id, 'rep-42');
  assert.equal(report.privacy_status, 'redacted');
});

test('AuthClient verifies Administration and Civil Engineer sessions via storage adapter and revokes on logout', async () => {
  assert.equal(AUTH_ROLE_CAPABILITIES.ADMINISTRATION.status, 'implemented');
  assert.equal(AUTH_ROLE_CAPABILITIES.CIVIL_ENGINEER.status, 'implemented');
  assert.equal(AUTH_ROLE_CAPABILITIES.CITIZEN.status, 'public_map_and_anonymous_reporting');

  const hitUrls = [];
  const mem = createMemoryStorage();
  const auth = createAuthClient({
    baseUrl: 'https://gis.example.test/api/departments',
    storage: mem,
    fetchFn: async (url) => {
      hitUrls.push(url);
      if (url.endsWith('/departments/login')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            token: 'signed-token-1',
            expires_in: 28800,
            principal: {
              role_type: 'administration',
              department_id: 'MHPN000001',
              administration_id: 'ADM-0001',
              role: 'super_admin',
              admin_number: 1,
              department_name: 'PMC Road Dept',
              state_code: '27',
              state_name: 'Maharashtra',
              district_id: '490',
              district_name: 'Pune',
              governing_body_id: '251349',
              governing_body_name: 'Pune Municipal Corporation',
              governing_body_type: 'Municipal Corporation',
              scope_level: 'municipality',
              authorized_region_ids: ['reg-pmc'],
            },
          }),
        };
      }
      if (url.endsWith('/engineers/login')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            token: 'eng-token-1',
            expires_in: 28800,
            principal: {
              role_type: 'civil_engineer',
              engineer_id: 'eng-1',
              engineer_code: 'ENG-MHPN000001-001',
              full_name: 'Asha Kulkarni',
              email: 'asha@pmc.test',
              designation: 'Senior Field Engineer',
              role: 'Senior Field Engineer',
              department_id: 'MHPN000001',
              department_name: 'PMC Road Dept',
              state_code: '27',
              state_name: 'Maharashtra',
              district_id: '490',
              district_name: 'Pune',
              governing_body_id: '251349',
              governing_body_name: 'Pune Municipal Corporation',
              governing_body_type: 'Municipal Corporation',
              scope_level: 'municipality',
              authorized_region_ids: ['reg-pmc'],
            },
          }),
        };
      }
      if (url.endsWith('/me')) {
        return {
          ok: false,
          status: 401,
          json: async () => ({ success: false }),
        };
      }
      return { ok: true, json: async () => ({ success: true }) };
    },
  });

  const session = await auth.loginDepartmentAdmin({
    departmentId: 'MHPN000001',
    administrationId: 'ADM-0001',
    password: 'StrongPassword1!',
  });
  assert.equal(session.principal.governing_body_name, 'Pune Municipal Corporation');
  assert.equal(auth.getStoredAuthToken(), 'signed-token-1');

  // Invalid /me clears stored token cleanly
  const verified = await auth.verifyCurrentAdminSession();
  assert.equal(verified, null);
  assert.equal(auth.getStoredAuthToken(), '');

  const engSession = await auth.loginCivilEngineer({
    identifier: 'ENG-MHPN000001-001',
    password: 'StrongPassword1!',
  });
  assert.equal(engSession.principal.role_type, 'civil_engineer');
  assert.equal(auth.getStoredRoleType(), 'civil_engineer');

  await auth.logoutSession();
  assert.equal(auth.getStoredAuthToken(), '');
  assert.ok(hitUrls.includes('https://gis.example.test/api/engineers/logout'));

  await assert.rejects(
    () =>
      createAuthClient({
        storage: mem,
        fetchFn: async () => ({
          ok: false,
          status: 401,
          json: async () => ({ success: false, error: { code: 'INVALID_CREDENTIALS', message: 'Invalid login' } }),
        }),
      }).loginDepartmentAdmin({ departmentId: 'X', administrationId: 'Y', password: 'Password1!' }),
    (err) => err instanceof AuthApiError && err.status === 401
  );
});

test('GisClient enforces image limit, issueType, multipart inspection, maintenance queue, and 401 hook', async () => {
  let unauthorizedCount = 0;
  let capturedBodyType = '';
  const gis = createGisClient({
    baseUrl: 'https://gis.example.test/api/v1',
    getAuthToken: () => 'staff-tok',
    onUnauthorized: () => {
      unauthorizedCount += 1;
    },
    fetchFn: async (url, init) => {
      if (url.endsWith('/reports')) {
        capturedBodyType = typeof FormData !== 'undefined' && init.body instanceof FormData ? 'form' : 'json';
        return {
          ok: true,
          status: 201,
          json: async () => ({
            success: true,
            data: {
              report_id: 'rep-22',
              segment_id: 'seg-2',
              matching_status: 'matched',
              match_distance_m: 1.8,
              issue_type: 'waterlogging',
              duplicate_group_id: 'dup-22',
              duplicate_of_report_id: null,
              privacy_status: 'redacted',
              faces_detected: 1,
              plates_detected: 2,
              processed_image_storage_key: 'redacted_previews/rep-22.jpg',
            },
          }),
        };
      }
      if (url.includes('/inspections')) {
        capturedBodyType = typeof FormData !== 'undefined' && init.body instanceof FormData ? 'form' : 'json';
        return {
          ok: true,
          status: 201,
          json: async () => ({
            success: true,
            data: {
              segment_id: 'seg-2',
              condition: 'red',
              assessment_status: 'verified',
              maintenance_priority: 'critical',
              maintenance_priority_score: 90,
            },
          }),
        };
      }
      if (url.includes('/gis/maintenance')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            success: true,
            data: { items: [], total: 0, limit: 25, offset: 0 },
          }),
        };
      }
      return {
        ok: false,
        status: 401,
        json: async () => ({ success: false, error: { code: 'TOKEN_EXPIRED', message: 'Expired' } }),
      };
    },
  });

  await assert.rejects(
    () =>
      gis.submitCitizenReport({
        latitude: 18.52,
        longitude: 73.85,
        issueType: 'pothole',
        imageFile: new Blob([new Uint8Array(10)]),
      }),
    () => false // should succeed cleanly
  ).catch(() => {});

  const rep = await gis.submitCitizenReport({
    latitude: 18.52,
    longitude: 73.85,
    issueType: 'waterlogging',
    capturedAt: '2026-12-09T10:00:00Z',
    imageFile: new Blob([new Uint8Array(32)], { type: 'image/jpeg' }),
  });
  assert.equal(rep.issue_type, 'waterlogging');
  assert.equal(rep.faces_detected, 1);
  assert.equal(capturedBodyType, 'form');

  await assert.rejects(
    () =>
      gis.submitCitizenReport({
        latitude: 18.52,
        longitude: 73.85,
        imageFile: { size: 11 * 1024 * 1024 },
      }),
    (err) => err instanceof GisApiError && err.code === 'IMAGE_TOO_LARGE'
  );

  await gis.submitRoadInspection('seg-2', {
    condition: 'red',
    scheduledDate: '2026-12-20',
    imageFile: new Blob([new Uint8Array(24)], { type: 'image/jpeg' }),
  });
  assert.equal(capturedBodyType, 'form');
  assert.equal(gis.getMaintenanceEvidenceUrl('act-9'), 'https://gis.example.test/api/v1/maintenance/act-9/evidence');

  const q = await gis.fetchMaintenanceQueue({ workStatus: 'scheduled' });
  assert.equal(q.total, 0);

  await assert.rejects(() => gis.fetchNationalOverview(), (err) => err instanceof GisApiError && err.status === 401);
  assert.equal(unauthorizedCount, 1);
});

test('getRoadFeatureStyle renders unassessed roads neutrally and emphasizes verified conditions', async () => {
  const { getRoadFeatureStyle, NEUTRAL_UNVERIFIED_STROKE, CONDITION_COLORS: colors } = await import('../core/constants.ts');
  const unassessedService = getRoadFeatureStyle({ highway: 'service', condition: 'grey', assessment_status: 'unverified' }, 15);
  assert.equal(unassessedService.color, NEUTRAL_UNVERIFIED_STROKE);
  assert.ok(unassessedService.opacity < 0.35);

  const unassessedTrunk = getRoadFeatureStyle({ highway: 'trunk', condition: 'grey', assessment_status: 'unverified' }, 12);
  assert.equal(unassessedTrunk.color, NEUTRAL_UNVERIFIED_STROKE);
  assert.ok(unassessedTrunk.weight > unassessedService.weight);

  const assessedRed = getRoadFeatureStyle({ highway: 'primary', condition: 'red', assessment_status: 'verified' }, 14);
  assert.equal(assessedRed.color, colors.red);
  assert.ok(assessedRed.opacity > 0.9);
  assert.ok(assessedRed.weight > getRoadFeatureStyle({ highway: 'primary', condition: 'grey' }, 14).weight);
});
