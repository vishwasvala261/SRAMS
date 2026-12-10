/**
 * Frontend unit & integration tests for SRAMS Parent Road & Road Segment search.
 * Covers Part 10B (1-13) using Node.js 24 built-in test runner + TypeScript execution.
 */
import test from 'node:test';
import assert from 'node:assert/strict';

import { createGisClient, GisApiError } from '../srams-gis/core/gisClient.ts';
import {
  buildRoadFocusState,
  computeGeoJsonBounds,
  executeSequentialRoadSearch,
  formatRoadSearchEmptyMessage,
} from '../src/utils/roadSearchUtils.js';

test('GIS client constructs parent road and segment requests with cookies, CSRF, and signal', async () => {
  const calls = [];
  const mockFetch = async (url, init) => {
    calls.push({ url, init });
    return {
      ok: true,
      status: 200,
      json: async () => ({
        success: true,
        data: { items: [{ road_id: 'r-1', road_code: 'SRAMS-OSM-1', road_name: 'FC Road' }], total: 1 },
      }),
    };
  };

  const client = createGisClient({
    baseUrl: '/api/v1',
    credentials: 'include',
    getAuthToken: () => '',
    getCsrfToken: () => 'csrf-xyz',
    fetchFn: mockFetch,
  });

  const controller = new AbortController();
  const listRes = await client.fetchParentRoads(
    { q: 'बिबवेवाडी रोड', roadType: 'primary', limit: 15, offset: 0 },
    { signal: controller.signal }
  );
  assert.equal(listRes.total, 1);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].init.credentials, 'include');
  assert.equal(calls[0].init.signal, controller.signal);
  assert.match(calls[0].url, /^\/api\/v1\/roads\?/);
  assert.match(calls[0].url, /road_type=primary/);
  assert.match(calls[0].url, /limit=15/);

  await client.fetchParentRoadDetail('r-1');
  assert.equal(calls[1].url, '/api/v1/roads/r-1');

  await client.searchRoadSegments({ q: 'NH 48', groupBy: 'segment', limit: 12 });
  assert.match(calls[2].url, /^\/api\/v1\/road-segments\/search\?/);
  assert.match(calls[2].url, /group_by=segment/);

  await client.fetchRoadSegmentDetail('seg-1');
  assert.equal(calls[3].url, '/api/v1/road-segments/seg-1');
});

test('GIS client propagates backend error messages without swallowing failures', async () => {
  const mockFetch = async () => ({
    ok: false,
    status: 403,
    json: async () => ({
      success: false,
      error: { code: 'FORBIDDEN', message: "Requested road is outside your department's GIS jurisdiction." },
    }),
  });

  const client = createGisClient({ fetchFn: mockFetch, credentials: 'include' });
  await assert.rejects(
    () => client.fetchParentRoadDetail('foreign-road-id'),
    (err) => err instanceof GisApiError && err.status === 403 && err.code === 'FORBIDDEN'
  );
});

test('executeSequentialRoadSearch prevents stale slower responses from overwriting newer queries', async () => {
  const seqRef = { current: 0 };
  const abortRef = { current: null };
  const abortedSignals = [];

  let resolveSlow;
  const fetchParentRoadsFn = ({ q }, { signal } = {}) => {
    signal?.addEventListener('abort', () => abortedSignals.push(q));
    if (q === 'slow') {
      return new Promise((resolve) => {
        resolveSlow = resolve;
      });
    }
    return Promise.resolve({
      items: [{ road_id: 'fast-id', road_name: 'Fast Road', road_code: 'SRAMS-OSM-2' }],
      total: 1,
      search_status: 'matches_found',
      authorized_jurisdiction: 'Pune Municipal Corporation',
    });
  };

  // Start slow request first
  const pSlow = executeSequentialRoadSearch({
    mode: 'roads',
    query: '  slow  ',
    seqRef,
    abortRef,
    fetchParentRoadsFn,
    searchRoadSegmentsFn: async () => ({ items: [] }),
  });

  // Start fast newer request before slow finishes -> slow signal must be aborted
  const fastResult = await executeSequentialRoadSearch({
    mode: 'roads',
    query: 'fast',
    seqRef,
    abortRef,
    fetchParentRoadsFn,
    searchRoadSegmentsFn: async () => ({ items: [] }),
  });

  assert.equal(abortedSignals.includes('slow'), true);
  assert.equal(fastResult.stale, false);
  assert.equal(fastResult.items[0].road_id, 'fast-id');

  // Even if slow promise resolves afterwards (mock without fetch abort rejection), it MUST be flagged stale
  resolveSlow({
    items: [{ road_id: 'stale-id', road_name: 'Stale Road' }],
    total: 1,
  });
  const slowResult = await pSlow;
  assert.equal(slowResult.stale, true);
});

test('executeSequentialRoadSearch handles clearing query and segment mode empty guard', async () => {
  const seqRef = { current: 0 };
  const abortRef = { current: null };
  let segCalled = false;

  const emptySeg = await executeSequentialRoadSearch({
    mode: 'segments',
    query: '   ',
    seqRef,
    abortRef,
    fetchParentRoadsFn: async () => ({ items: [] }),
    searchRoadSegmentsFn: async () => {
      segCalled = true;
      return { items: [] };
    },
  });
  assert.equal(segCalled, false);
  assert.equal(emptySeg.searchStatus, 'prompt_required');

  const clearedRoads = await executeSequentialRoadSearch({
    mode: 'roads',
    query: '',
    seqRef,
    abortRef,
    fetchParentRoadsFn: async ({ q }) => ({
      items: [],
      total: 0,
      search_status: 'no_imported_roads',
      authorized_jurisdiction: 'Pune Municipal Corporation',
    }),
    searchRoadSegmentsFn: async () => ({ items: [] }),
  });
  assert.equal(clearedRoads.searchStatus, 'no_imported_roads');
  assert.match(
    formatRoadSearchEmptyMessage({
      mode: 'roads',
      query: '',
      searchStatus: clearedRoads.searchStatus,
      authorizedJurisdiction: clearedRoads.authorizedJurisdiction,
    }),
    /Pune Municipal Corporation/
  );
});

test('buildRoadFocusState highlights segments, falls back to segment bounds, and reports missing geometry', () => {
  // 1. Road with missing road.bbox/geometry but valid child segment geometry -> falls back cleanly
  const segmentFallback = buildRoadFocusState({
    road: {
      road_id: 'road-1',
      road_code: 'SRAMS-OSM-90303',
      road_name: 'FC Road',
      bbox: null,
      geometry: null,
    },
    segments: {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          id: 'seg-1',
          geometry: { type: 'LineString', coordinates: [[73.841, 18.52], [73.843, 18.522]] },
          properties: { segment_id: 'seg-1' },
        },
        {
          type: 'Feature',
          id: 'seg-2',
          geometry: { type: 'LineString', coordinates: [[73.843, 18.522], [73.845, 18.525]] },
          properties: { segment_id: 'seg-2' },
        },
      ],
    },
  });
  assert.equal(segmentFallback.hasGeometry, true);
  assert.equal(segmentFallback.geometryWarning, '');
  assert.equal(segmentFallback.highlightFeatureCollection.features.length, 2);
  assert.deepEqual(segmentFallback.flyToTarget.bounds, [
    [18.52, 73.841],
    [18.525, 73.845],
  ]);

  // 2. Road with neither parent geometry nor segment geometry -> reports honest warning
  const missingGeom = buildRoadFocusState({
    road: {
      road_id: 'road-empty',
      road_code: 'SRAMS-MANUAL-1',
      road_name: 'Unmapped Road',
      bbox: null,
      geometry: null,
    },
    segments: { type: 'FeatureCollection', features: [] },
  });
  assert.equal(missingGeom.hasGeometry, false);
  assert.equal(missingGeom.highlightFeatureCollection, null);
  assert.equal(missingGeom.flyToTarget, null);
  assert.match(missingGeom.geometryWarning, /No map geometry/i);

  // 3. Individual segment bounds calculation
  const segBounds = computeGeoJsonBounds({
    type: 'Feature',
    geometry: { type: 'LineString', coordinates: [[73.85, 18.48], [73.86, 18.49]] },
  });
  assert.deepEqual(segBounds, [73.85, 18.48, 73.86, 18.49]);
});
