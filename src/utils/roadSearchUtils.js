/**
 * Utilities for SRAMS Parent Road & Road Segment search state, bounds computation,
 * map focus fallbacks, and stale-request protection.
 */

function collectCoordinates(coords, acc) {
  if (!Array.isArray(coords) || coords.length === 0) return;
  if (typeof coords[0] === 'number' && typeof coords[1] === 'number') {
    const lon = Number(coords[0]);
    const lat = Number(coords[1]);
    if (Number.isFinite(lon) && Number.isFinite(lat)) {
      if (lon < acc.minLon) acc.minLon = lon;
      if (lon > acc.maxLon) acc.maxLon = lon;
      if (lat < acc.minLat) acc.minLat = lat;
      if (lat > acc.maxLat) acc.maxLat = lat;
      acc.count += 1;
    }
    return;
  }
  for (let i = 0; i < coords.length; i += 1) {
    collectCoordinates(coords[i], acc);
  }
}

function collectGeometryBounds(geom, acc) {
  if (!geom || typeof geom !== 'object') return;
  if (geom.type === 'Feature') {
    collectGeometryBounds(geom.geometry, acc);
    return;
  }
  if (geom.type === 'FeatureCollection' && Array.isArray(geom.features)) {
    for (let i = 0; i < geom.features.length; i += 1) {
      collectGeometryBounds(geom.features[i], acc);
    }
    return;
  }
  if (geom.type === 'GeometryCollection' && Array.isArray(geom.geometries)) {
    for (let i = 0; i < geom.geometries.length; i += 1) {
      collectGeometryBounds(geom.geometries[i], acc);
    }
    return;
  }
  if (Array.isArray(geom.coordinates)) {
    collectCoordinates(geom.coordinates, acc);
  }
}

/**
 * Compute `[minLon, minLat, maxLon, maxLat]` from any GeoJSON object, or `null` if none.
 */
export function computeGeoJsonBounds(geojson) {
  const acc = {
    minLon: Infinity,
    minLat: Infinity,
    maxLon: -Infinity,
    maxLat: -Infinity,
    count: 0,
  };
  collectGeometryBounds(geojson, acc);
  if (acc.count === 0) return null;
  return [acc.minLon, acc.minLat, acc.maxLon, acc.maxLat];
}

/**
 * Derive map highlight FeatureCollection and Leaflet viewport target for a parent road detail payload.
 * Falls back to child segment geometries if parent road geometry/bbox are absent.
 */
export function buildRoadFocusState(detailData) {
  const road = detailData?.road || null;
  const segments = detailData?.segments || null;
  const segFeatures = Array.isArray(segments?.features) ? segments.features : [];

  let highlightFeatureCollection = null;
  if (segFeatures.length > 0 && segFeatures.some((f) => f?.geometry)) {
    highlightFeatureCollection = {
      type: 'FeatureCollection',
      features: segFeatures.filter((f) => Boolean(f?.geometry)),
    };
  } else if (road?.geometry) {
    highlightFeatureCollection = {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          id: road.road_id,
          geometry: road.geometry,
          properties: {
            entity_type: 'parent_road',
            road_id: road.road_id,
            road_code: road.road_code,
            road_name: road.road_name,
          },
        },
      ],
    };
  }

  let bbox = null;
  if (
    Array.isArray(road?.bbox) &&
    road.bbox.length === 4 &&
    road.bbox.every((n) => typeof n === 'number' && Number.isFinite(n))
  ) {
    bbox = road.bbox;
  } else if (highlightFeatureCollection) {
    bbox = computeGeoJsonBounds(highlightFeatureCollection);
  }

  let flyToTarget = null;
  if (bbox) {
    const [minLon, minLat, maxLon, maxLat] = bbox;
    if (minLon === maxLon && minLat === maxLat) {
      flyToTarget = { center: [minLat, minLon], zoom: 16 };
    } else {
      flyToTarget = {
        bounds: [
          [minLat, minLon],
          [maxLat, maxLon],
        ],
        maxZoom: 17,
      };
    }
  }

  const hasGeometry = Boolean(highlightFeatureCollection || flyToTarget);
  return {
    highlightFeatureCollection,
    flyToTarget,
    hasGeometry,
    geometryWarning: hasGeometry
      ? ''
      : 'No map geometry is available for this road or its segments yet.',
  };
}

/**
 * Format an informative empty/no-results message for the search UI.
 */
export function formatRoadSearchEmptyMessage({
  mode = 'roads',
  query = '',
  searchStatus = '',
  authorizedJurisdiction = '',
} = {}) {
  const trimmed = String(query || '').trim();
  const jurisLabel = authorizedJurisdiction || 'your department';

  if (searchStatus === 'jurisdiction_unmapped_in_gis') {
    return `${jurisLabel} does not yet have an active GIS boundary mapping.`;
  }

  if (mode === 'segments') {
    if (searchStatus === 'no_imported_roads') {
      return `No road segments have been imported yet for ${jurisLabel}.`;
    }
    if (trimmed) {
      return `No road segments matched "${trimmed}".`;
    }
    return 'Enter a road name, highway reference (e.g. NH 48), or segment UUID to search segments.';
  }

  if (searchStatus === 'no_imported_roads') {
    return `No parent road records have been imported yet for ${jurisLabel}.`;
  }
  if (trimmed) {
    return `No parent roads matched "${trimmed}". Try a partial road name, Marathi/Gujarati name, or road code.`;
  }
  return `No parent roads found in ${jurisLabel}.`;
}

/**
 * Execute parent-road or road-segment search with AbortController cancellation and stale-response guarding.
 */
export async function executeSequentialRoadSearch({
  mode = 'roads',
  query = '',
  limit = 15,
  seqRef,
  abortRef,
  fetchParentRoadsFn,
  searchRoadSegmentsFn,
}) {
  const trimmed = String(query || '').trim();
  const nextSeq = (seqRef.current || 0) + 1;
  seqRef.current = nextSeq;

  if (abortRef.current && typeof abortRef.current.abort === 'function') {
    abortRef.current.abort();
  }

  if (mode === 'segments' && !trimmed) {
    abortRef.current = null;
    return {
      stale: false,
      aborted: false,
      items: [],
      total: 0,
      searchStatus: 'prompt_required',
      authorizedJurisdiction: '',
    };
  }

  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
  abortRef.current = controller;

  try {
    if (mode === 'segments') {
      const data = await searchRoadSegmentsFn(
        { q: trimmed, groupBy: 'segment', limit },
        controller ? { signal: controller.signal } : {}
      );
      if (seqRef.current !== nextSeq) {
        return { stale: true, aborted: false };
      }
      return {
        stale: false,
        aborted: false,
        items: Array.isArray(data?.items) ? data.items : [],
        total: Number(data?.total_groups ?? data?.items?.length ?? 0),
        searchStatus: data?.search_status || (data?.items?.length ? 'matches_found' : 'no_matches'),
        authorizedJurisdiction: data?.authorized_jurisdiction || '',
      };
    }

    const data = await fetchParentRoadsFn(
      { q: trimmed, limit },
      controller ? { signal: controller.signal } : {}
    );
    if (seqRef.current !== nextSeq) {
      return { stale: true, aborted: false };
    }
    const items = Array.isArray(data?.items) ? data.items : [];
    return {
      stale: false,
      aborted: false,
      items,
      total: Number(data?.total ?? items.length),
      searchStatus: data?.search_status || (items.length ? 'matches_found' : 'no_matches'),
      authorizedJurisdiction: data?.authorized_jurisdiction || '',
    };
  } catch (err) {
    if (err?.name === 'AbortError' || controller?.signal?.aborted) {
      return { stale: seqRef.current !== nextSeq, aborted: true };
    }
    if (seqRef.current !== nextSeq) {
      return { stale: true, aborted: false };
    }
    throw err;
  }
}
