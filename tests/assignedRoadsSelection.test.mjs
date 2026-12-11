import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { fetchAssignedRoads } from '../src/services/assignmentService.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

test('fetchAssignedRoads requests /api/v1/assignments/assigned-roads with credentials and query encoding', async () => {
  const originalFetch = globalThis.fetch;
  let capturedUrl = '';
  let capturedCredentials = '';
  globalThis.fetch = async (url, options) => {
    capturedUrl = String(url);
    capturedCredentials = options?.credentials || '';
    return {
      ok: true,
      json: async () => ({
        success: true,
        data: {
          items: [
            {
              road_id: 'road-1',
              road_code: 'SRAMS-OSM-1001',
              road_name: 'FC Road',
              road_type: 'primary',
              default_segment_id: 'seg-1',
              road_segment_id: 'seg-1',
              latitude: 18.52,
              longitude: 73.84,
              location: 'Pune · 18.520000, 73.840000',
              segments: [{ segment_id: 'seg-1', road_segment_id: 'seg-1' }]
            }
          ],
          total: 1
        }
      })
    };
  };
  try {
    const res = await fetchAssignedRoads({ q: 'FC Road' });
    assert.equal(capturedUrl, '/api/v1/assignments/assigned-roads?q=FC%20Road');
    assert.equal(capturedCredentials, 'include');
    assert.equal(res.total, 1);
    assert.equal(res.items[0].road_id, 'road-1');
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('fetchAssignedRoads surfaces backend error message cleanly', async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => ({
    ok: false,
    status: 403,
    json: async () => ({
      success: false,
      error: { code: 'FORBIDDEN', message: 'Administrator access required.' }
    })
  });
  try {
    await assert.rejects(() => fetchAssignedRoads(), /Administrator access required\./);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('AdminScheduleInspection integrates searchable assigned-roads dropdown, multi-segment picker, and map-pin switching', () => {
  const page = fs.readFileSync(
    path.join(root, 'src/pages/admin/AdminScheduleInspection.jsx'),
    'utf8'
  );
  const selectComp = fs.readFileSync(
    path.join(root, 'src/components/admin/SearchableSelect.jsx'),
    'utf8'
  );

  // Dropdown integration in Parent Road ID field alongside Pick on Map
  assert.match(page, /fetchAssignedRoads\(/);
  assert.match(page, /<SearchableSelect[\s\S]*id="asgn-road-id"/);
  assert.match(page, /Search by Road Name, Road Code, or Parent Road ID/);
  assert.match(page, /No previously assigned roads available\./);
  assert.match(page, /Loading assigned roads\.\.\./);

  // Populates road, segment, road_type, coordinates, and clears stale state on switch
  assert.match(page, /handleSelectAssignedRoad/);
  assert.match(page, /handleSelectAssignedSegment/);
  assert.match(page, /schedule-road-segment-select/);
  assert.match(page, /location_source:\s*'road_segment'/);
  assert.match(page, /setSelectedAssignedRoad\(null\)/);
  assert.match(page, /selected-road-details/);

  // SearchableSelect supports searchText (for Name, Code, Parent Road ID), custom renderOption, and fallback selectedLabel
  assert.match(selectComp, /opt\.searchText \|\| opt\.name/);
  assert.match(selectComp, /renderOption/);
  assert.match(selectComp, /selectedLabel/);

  // Engineer dropdown opens ABOVE the field via React portal without clipping or inheriting bottom-popover top/right
  assert.match(page, /id="asgn-engineer-select"[\s\S]*placement="top"[\s\S]*usePortal/);
  assert.match(page, /Unable to load assigned roads\./);
  assert.match(selectComp, /createPortal\(/);
  assert.match(selectComp, /placement === 'top'/);
  assert.match(selectComp, /top:\s*'auto'/);
  assert.match(selectComp, /right:\s*'auto'/);
  assert.match(selectComp, /popoverRef\.current\.contains/);
});
