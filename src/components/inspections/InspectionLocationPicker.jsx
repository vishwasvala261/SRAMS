import React, { useEffect, useMemo, useReducer, useRef, useState } from 'react';
import { createGisClient } from '../../../srams-gis/core/gisClient.ts';
import { INDIA_CENTER } from '../../../srams-gis/core/constants.ts';
import {
  createTileRuntimeState,
  reduceTileRuntimeEvent,
  resolveTileProviderConfig,
} from '../../../srams-gis/core/tileProvider.ts';
import '../../../srams-gis/react/styles.css';
import GISMap from '../../../srams-gis/react/GISMap.jsx';
import {
  fetchGisCoverage,
  fetchJurisdictionReports,
  sramsGisClient,
} from '../../services/gisService.js';
import { validateAdminInspectionLocation } from '../../services/assignmentService.js';
import { getStoredAuthToken } from '../../services/authService.js';
import { parseGpsCoordinates } from '../../utils/coordinateUtils.js';
import { AdminUiIcon } from '../Icons.jsx';

const PUNE_DEFAULT_CENTER = [18.5204, 73.8567];
const PUNE_DEFAULT_ZOOM = 12;
const DEFAULT_MESSAGE = 'Click on the map or enter GPS coordinates to locate an active SRAMS road.';
const READONLY_MESSAGE = 'Assigned inspection location.';

function noMatchMessage(status) {
  if (status === 'unmatched_out_of_scope') {
    return 'No authorized road segment was found in your jurisdiction here. Choose another point.';
  }
  if (status === 'unmatched_ambiguous') {
    return 'Multiple road segments are equidistant here. Click closer to the intended road.';
  }
  if (status === 'unmatched_missing_parent_road') {
    return 'This road segment does not have a verified parent Road ID yet. Please choose another road.';
  }
  if (status === 'unmatched_too_far' || status === 'unmatched_no_road') {
    return 'No active SRAMS road segment was found within 35 m. Choose a point on an active road.';
  }
  return 'No valid SRAMS road segment matched this point. Choose another point.';
}

export default function InspectionLocationPicker({
  open,
  initialSelection = null,
  onConfirm,
  onClose,
  readOnly = false,
  staffRole = 'admin',
  useDashboardMapConfig = false,
}) {
  const fallbackClient = useMemo(
    () => createGisClient({ baseUrl: '/api/v1', credentials: 'include' }),
    []
  );
  const client = useDashboardMapConfig ? sramsGisClient : fallbackClient;
  const [selection, setSelection] = useState(initialSelection);
  const [feature, setFeature] = useState(null);
  const [busy, setBusy] = useState(false);
  const [pinState, setPinState] = useState('idle');
  const [coordInput, setCoordInput] = useState('');
  const [coordError, setCoordError] = useState('');
  const [message, setMessage] = useState(readOnly ? READONLY_MESSAGE : DEFAULT_MESSAGE);
  const [gisContext, setGisContext] = useState(null);
  const [activeCoverageRegions, setActiveCoverageRegions] = useState([]);
  const [jurisdictionReports, setJurisdictionReports] = useState([]);
  const [tileState, dispatchTile] = useReducer(
    reduceTileRuntimeEvent,
    null,
    () => createTileRuntimeState(resolveTileProviderConfig())
  );
  const [tileConfig] = useState(() => resolveTileProviderConfig());

  const defaultViewport = useMemo(() => {
    if (!useDashboardMapConfig) {
      return { center: INDIA_CENTER, zoom: 4 };
    }
    const vp = gisContext?.gis_configured ? gisContext?.initial_viewport : null;
    if (vp && Number.isFinite(Number(vp.lat)) && Number.isFinite(Number(vp.lon))) {
      return { center: [Number(vp.lat), Number(vp.lon)], zoom: Number(vp.zoom) || PUNE_DEFAULT_ZOOM };
    }
    return { center: PUNE_DEFAULT_CENTER, zoom: PUNE_DEFAULT_ZOOM };
  }, [useDashboardMapConfig, gisContext]);
  const defaultViewportRef = useRef(defaultViewport);
  defaultViewportRef.current = defaultViewport;

  const [flyToTarget, setFlyToTarget] = useState(
    initialSelection?.latitude != null && initialSelection?.longitude != null
      ? { center: [Number(initialSelection.latitude), Number(initialSelection.longitude)], zoom: 17 }
      : useDashboardMapConfig
        ? { center: PUNE_DEFAULT_CENTER, zoom: PUNE_DEFAULT_ZOOM }
        : { center: INDIA_CENTER, zoom: 4 }
  );
  const pinSequence = useRef(0);
  const pinController = useRef(null);
  const hasSelectionRef = useRef(Boolean(initialSelection?.latitude != null && initialSelection?.longitude != null));

  useEffect(() => {
    hasSelectionRef.current = Boolean(selection?.latitude != null && selection?.longitude != null);
  }, [selection?.latitude, selection?.longitude]);

  useEffect(() => {
    if (!open || !useDashboardMapConfig) return undefined;
    let active = true;
    const token = getStoredAuthToken();
    const headers = token ? { Authorization: `Bearer ${token}` } : {};

    Promise.all([
      fetch('/api/v1/gis/principal', { credentials: 'include', headers })
        .then((res) => res.json().then((body) => ({ ok: res.ok, body })))
        .catch(() => null),
      fetchGisCoverage().catch(() => null),
      fetchJurisdictionReports({ limit: 50 }).catch(() => null),
    ]).then(([principalRes, coverageRes, reportsRes]) => {
      if (!active) return;
      if (principalRes?.ok && principalRes.body?.success && principalRes.body?.data?.gis_context) {
        const ctx = principalRes.body.data.gis_context;
        setGisContext(ctx);
        const vp = ctx?.gis_configured ? ctx?.initial_viewport : null;
        if (
          !hasSelectionRef.current &&
          vp &&
          Number.isFinite(Number(vp.lat)) &&
          Number.isFinite(Number(vp.lon))
        ) {
          setFlyToTarget({
            center: [Number(vp.lat), Number(vp.lon)],
            zoom: Number(vp.zoom) || PUNE_DEFAULT_ZOOM,
          });
        }
      }
      if (Array.isArray(coverageRes?.regions)) {
        setActiveCoverageRegions(
          coverageRes.regions.filter((r) => r.activation_status === 'active')
        );
      }
      if (Array.isArray(reportsRes?.items)) {
        setJurisdictionReports(reportsRes.items);
      }
    });

    return () => {
      active = false;
    };
  }, [open, useDashboardMapConfig]);

  useEffect(() => {
    if (!open) return;
    pinController.current?.abort();
    pinSequence.current += 1;
    setBusy(false);
    setFeature(null);
    setCoordError('');
    if (initialSelection?.latitude != null && initialSelection?.longitude != null) {
      const initLat = Number(initialSelection.latitude);
      const initLon = Number(initialSelection.longitude);
      setSelection(initialSelection);
      setCoordInput(
        Number.isFinite(initLat) && Number.isFinite(initLon)
          ? `${initLat.toFixed(6)}, ${initLon.toFixed(6)}`
          : ''
      );
      setPinState(initialSelection.location_match_status === 'matched' ? 'matched' : 'idle');
      setMessage(
        readOnly
          ? READONLY_MESSAGE
          : initialSelection.location_match_status === 'matched'
            ? `Matched ${initialSelection.road_name || initialSelection.road_segment_id}. Click the map or search coordinates to update.`
            : DEFAULT_MESSAGE
      );
      setFlyToTarget({
        center: [initLat, initLon],
        zoom: 17,
      });
    } else {
      setSelection(null);
      setCoordInput('');
      setPinState('idle');
      setMessage(readOnly ? READONLY_MESSAGE : DEFAULT_MESSAGE);
      setFlyToTarget(defaultViewportRef.current);
    }
  }, [
    open,
    readOnly,
    initialSelection?.road_segment_id,
    initialSelection?.latitude,
    initialSelection?.longitude,
  ]);

  useEffect(() => () => pinController.current?.abort(), []);

  const handleClearPin = () => {
    pinController.current?.abort();
    pinSequence.current += 1;
    setBusy(false);
    setSelection(null);
    setFeature(null);
    setCoordInput('');
    setCoordError('');
    setPinState('idle');
    setMessage(DEFAULT_MESSAGE);
  };

  const locateAndMatchPoint = async (lat, lon) => {
    if (readOnly) return;
    pinController.current?.abort();
    const controller = new AbortController();
    pinController.current = controller;
    const sequence = ++pinSequence.current;

    setBusy(true);
    setPinState('validating');
    setFeature(null);
    setCoordError('');
    setSelection({
      latitude: lat,
      longitude: lon,
      road_id: null,
      road_segment_id: null,
      road_name: '',
      road_type: '',
      location: '',
      location_match_status: 'pending',
      location_source: 'map_pin',
      jurisdiction_valid: false,
    });
    setFlyToTarget({ center: [lat, lon], zoom: 17 });
    setMessage('Validating jurisdiction for the selected coordinates…');

    try {
      const validation = await validateAdminInspectionLocation(
        { latitude: lat, longitude: lon },
        { signal: controller.signal, role: staffRole }
      );
      if (sequence !== pinSequence.current) return;
      if (!validation?.valid) {
        throw new Error('The selected point is outside your authorized jurisdiction.');
      }

      setMessage('Jurisdiction valid. Matching nearest active SRAMS road segment…');
      const response = await fetch(
        `/api/v1/road-segments/nearest?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}`,
        {
          credentials: 'include',
          signal: controller.signal,
          headers: { Accept: 'application/json' },
        }
      );
      let body = null;
      try {
        body = await response.json();
      } catch {
        body = null;
      }
      if (!response.ok || !body || typeof body !== 'object' || !body.success) {
        throw new Error(
          body?.error?.message ||
            (response.ok
              ? 'Road matching service returned an invalid response.'
              : 'Road matching is unavailable; please retry.')
        );
      }
      if (sequence !== pinSequence.current) return;

      const result = body.data || body;
      const props = result.segment?.properties || {};
      const segmentId = result.segment_id || props.segment_id || null;
      const parentRoadId = result.road_id || props.road_id || null;
      const matched = Boolean(result.matched && segmentId && parentRoadId);
      const placeName = validation.admin_region_name || result.region_name || '';
      const locationText = [placeName, `${lat.toFixed(6)}, ${lon.toFixed(6)}`].filter(Boolean).join(' · ');

      if (matched) {
        const roadName = result.road_name || props.road_name || props.road_ref || 'Unnamed verified road';
        const roadType = result.road_type || props.highway || '—';
        const matchDist = result.match_distance_m ?? result.distance_m;
        setFeature(result.segment);
        setSelection({
          latitude: lat,
          longitude: lon,
          place_name: placeName,
          road_id: parentRoadId,
          road_code: result.road_code || null,
          road_segment_id: segmentId,
          road_name: roadName,
          road_ref: result.road_ref || props.road_ref || null,
          road_type: roadType,
          location: locationText,
          location_match_status: 'matched',
          road_match_status: 'matched',
          location_source: 'map_pin',
          admin_region_id: validation.admin_region_id || result.region_id || null,
          admin_region_name: validation.admin_region_name || result.region_name || null,
          match_distance_m: matchDist,
          jurisdiction_valid: true,
        });
        setPinState('matched');
        setMessage(`Matched ${roadName} (${matchDist} m away). Review and confirm this location.`);
      } else {
        setFeature(null);
        setSelection({
          latitude: lat,
          longitude: lon,
          place_name: placeName,
          road_id: null,
          road_segment_id: null,
          road_name: '',
          road_type: '',
          location: locationText,
          location_match_status: 'unmatched',
          road_match_status: result.status || 'unmatched',
          location_source: 'map_pin',
          admin_region_id: validation.admin_region_id || null,
          admin_region_name: validation.admin_region_name || null,
          match_distance_m: result.distance_m ?? null,
          jurisdiction_valid: true,
        });
        setPinState('unmatched');
        setMessage(noMatchMessage(result.status));
      }
      setFlyToTarget({ center: [lat, lon], zoom: 17 });
    } catch (error) {
      if (error?.name === 'AbortError' || sequence !== pinSequence.current) return;
      setPinState('invalid');
      setFeature(null);
      setSelection((current) =>
        current
          ? {
              ...current,
              road_id: null,
              road_segment_id: null,
              road_name: '',
              road_type: '',
              location: '',
              location_match_status: 'invalid',
              jurisdiction_valid: false,
              validation_error: error.message,
            }
          : current
      );
      setMessage(error.message || 'This point could not be validated. Choose another point.');
    } finally {
      if (sequence === pinSequence.current) setBusy(false);
    }
  };

  const handleMapClick = async ({ lat, lon }) => {
    if (readOnly) return;
    setCoordInput(`${Number(lat).toFixed(6)}, ${Number(lon).toFixed(6)}`);
    setCoordError('');
    await locateAndMatchPoint(lat, lon);
  };

  const handleCoordinateSearch = async () => {
    if (readOnly || busy) return;
    const parsed = parseGpsCoordinates(coordInput);
    if (!parsed.valid) {
      setCoordError(parsed.error);
      return;
    }
    setCoordError('');
    await locateAndMatchPoint(parsed.lat, parsed.lon);
  };

  const canConfirm = Boolean(
    !readOnly &&
      !busy &&
      selection?.jurisdiction_valid &&
      selection?.location_match_status === 'matched' &&
      selection?.road_segment_id &&
      selection?.road_id
  );

  if (!open) return null;

  return (
    <div
      className="srams-modal-backdrop"
      role="presentation"
      onMouseDown={(event) => event.target === event.currentTarget && onClose?.()}
    >
      <section
        className="srams-modal-panel srams-location-picker"
        role="dialog"
        aria-modal="true"
        aria-labelledby="inspection-location-picker-title"
      >
        <header className="srams-location-picker-header">
          <div>
            <h2 id="inspection-location-picker-title">Select Inspection Location</h2>
            <p>
              {readOnly
                ? 'Viewing the selected inspection coordinates and matched road segment.'
                : 'Click on the map or search GPS coordinates. The server validates your jurisdiction and matches the nearest active SRAMS road segment within 35 m.'}
            </p>
          </div>
          <button type="button" className="btn btn-outline btn-sm" onClick={onClose}>
            Close
          </button>
        </header>

        {!readOnly && (
          <div className="srams-picker-coord-bar" role="search" aria-label="Search by GPS coordinates">
            <div className="srams-picker-coord-row">
              <label htmlFor="srams-picker-coord-input" className="srams-picker-coord-label">
                GPS Coordinates
              </label>
              <div className="srams-picker-coord-input-group">
                <input
                  id="srams-picker-coord-input"
                  type="text"
                  className={`srams-picker-coord-input ${coordError ? 'has-error' : ''}`}
                  value={coordInput}
                  onChange={(e) => {
                    setCoordInput(e.target.value);
                    if (coordError) setCoordError('');
                  }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      handleCoordinateSearch();
                    }
                  }}
                  placeholder="Enter coordinates (e.g. 18.5204, 73.8567)"
                  aria-label="Enter GPS coordinates"
                  aria-invalid={Boolean(coordError)}
                  data-testid="coord-search-input"
                />
                <button
                  type="button"
                  className="btn btn-teal btn-sm srams-coord-search-btn"
                  disabled={busy}
                  onClick={handleCoordinateSearch}
                  data-testid="coord-search-btn"
                >
                  {busy ? (
                    <>
                      <span className="inline-spinner" aria-hidden="true" />
                      <span>Locating…</span>
                    </>
                  ) : (
                    <>
                      <AdminUiIcon name="map-pin" size={15} />
                      <span>Locate</span>
                    </>
                  )}
                </button>
              </div>
            </div>
            {coordError && (
              <p className="srams-picker-coord-error" role="alert" data-testid="coord-search-error">
                {coordError}
              </p>
            )}
          </div>
        )}

        <div className="srams-location-picker-map">
          <GISMap
            gisClient={client}
            tileConfig={useDashboardMapConfig ? tileState?.activeConfig : tileConfig}
            tileState={useDashboardMapConfig ? tileState : null}
            initialCenter={flyToTarget?.center || defaultViewport.center}
            initialZoom={flyToTarget?.zoom || defaultViewport.zoom}
            minZoom={4}
            showBoundaries={useDashboardMapConfig}
            showReports={useDashboardMapConfig}
            activeCoverageRegions={useDashboardMapConfig ? activeCoverageRegions : []}
            reports={useDashboardMapConfig ? jurisdictionReports : []}
            interactiveRoads={false}
            animateMapChanges={false}
            selectedSegmentFeature={feature}
            pickedLocation={
              selection?.latitude != null && selection?.longitude != null
                ? {
                    lat: Number(selection.latitude),
                    lon: Number(selection.longitude),
                    title: selection.road_name || 'Selected Coordinates',
                    subtitle: selection.admin_region_name || '',
                  }
                : null
            }
            flyToTarget={flyToTarget}
            onMapClick={readOnly ? null : handleMapClick}
            onTileLoad={useDashboardMapConfig ? () => dispatchTile({ type: 'TILE_LOAD' }) : undefined}
            onTileError={useDashboardMapConfig ? () => dispatchTile({ type: 'TILE_ERROR' }) : undefined}
          />
        </div>

        <div className="srams-location-picker-summary">
          <p role="status">{busy ? 'Validating location and matching nearest road…' : message}</p>

          {selection?.latitude != null && selection?.longitude != null && (
            <dl>
              <div>
                <dt>Coordinates</dt>
                <dd>
                  {Number(selection.latitude).toFixed(6)}, {Number(selection.longitude).toFixed(6)}
                </dd>
              </div>
              <div>
                <dt>Location</dt>
                <dd>{selection.location || '—'}</dd>
              </div>
              <div>
                <dt>Jurisdiction</dt>
                <dd>{selection.admin_region_name || (selection.jurisdiction_valid ? 'Validated' : 'Not validated')}</dd>
              </div>
              <div>
                <dt>Road Name</dt>
                <dd>{selection.road_name || '—'}</dd>
              </div>
              <div>
                <dt>Parent Road ID</dt>
                <dd>{selection.road_id || '—'}</dd>
              </div>
              <div>
                <dt>Segment ID</dt>
                <dd>{selection.road_segment_id || '—'}</dd>
              </div>
              <div>
                <dt>Road Type</dt>
                <dd>{selection.road_type || '—'}</dd>
              </div>
              <div>
                <dt>Match Distance</dt>
                <dd>{selection.match_distance_m != null ? `${selection.match_distance_m} m` : '—'}</dd>
              </div>
              <div>
                <dt>Match Status</dt>
                <dd>{selection.location_match_status || '—'}</dd>
              </div>
            </dl>
          )}

          <footer>
            {!readOnly && (
              <button type="button" className="btn btn-outline" onClick={handleClearPin} disabled={!selection && !busy}>
                Clear pin
              </button>
            )}
            <button type="button" className="btn btn-outline" onClick={onClose}>
              Cancel
            </button>
            {!readOnly && (
              <button
                type="button"
                className="btn btn-teal"
                disabled={!canConfirm}
                onClick={() => onConfirm?.(selection)}
              >
                Confirm Location
              </button>
            )}
          </footer>

          <span className="srams-location-pin-status" data-status={pinState}>
            {pinState === 'matched'
              ? 'Road matched'
              : pinState === 'unmatched'
                ? 'No road match'
                : pinState === 'validating'
                  ? 'Validating location'
                  : pinState === 'invalid'
                    ? 'Validation failed'
                    : 'No pin selected'}
          </span>
        </div>
      </section>
    </div>
  );
}
