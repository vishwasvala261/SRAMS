import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createGisClient } from '../../../srams-gis/core/gisClient.ts';
import { INDIA_CENTER } from '../../../srams-gis/core/constants.ts';
import { resolveTileProviderConfig } from '../../../srams-gis/core/tileProvider.ts';
import GISMap from '../../../srams-gis/react/GISMap.jsx';
import { validateAdminInspectionLocation } from '../../services/assignmentService.js';

const DEFAULT_MESSAGE = 'Click on the map to drop an inspection pin near an active SRAMS road.';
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
}) {
  const client = useMemo(() => createGisClient({ baseUrl: '/api/v1', credentials: 'include' }), []);
  const [selection, setSelection] = useState(initialSelection);
  const [feature, setFeature] = useState(null);
  const [busy, setBusy] = useState(false);
  const [pinState, setPinState] = useState('idle');
  const [message, setMessage] = useState(readOnly ? READONLY_MESSAGE : DEFAULT_MESSAGE);
  const [flyToTarget, setFlyToTarget] = useState(
    initialSelection?.latitude != null && initialSelection?.longitude != null
      ? { center: [Number(initialSelection.latitude), Number(initialSelection.longitude)], zoom: 17 }
      : { center: INDIA_CENTER, zoom: 4 }
  );
  const [tileConfig] = useState(() => resolveTileProviderConfig());
  const pinSequence = useRef(0);
  const pinController = useRef(null);

  useEffect(() => {
    if (!open) return;
    pinController.current?.abort();
    pinSequence.current += 1;
    setBusy(false);
    setFeature(null);
    if (initialSelection?.latitude != null && initialSelection?.longitude != null) {
      setSelection(initialSelection);
      setPinState(initialSelection.location_match_status === 'matched' ? 'matched' : 'idle');
      setMessage(
        readOnly
          ? READONLY_MESSAGE
          : initialSelection.location_match_status === 'matched'
            ? `Matched ${initialSelection.road_name || initialSelection.road_segment_id}. Click the map to move the pin or confirm.`
            : DEFAULT_MESSAGE
      );
      setFlyToTarget({
        center: [Number(initialSelection.latitude), Number(initialSelection.longitude)],
        zoom: 17,
      });
    } else {
      setSelection(null);
      setPinState('idle');
      setMessage(readOnly ? READONLY_MESSAGE : DEFAULT_MESSAGE);
      setFlyToTarget({ center: INDIA_CENTER, zoom: 4 });
    }
  }, [open, readOnly, initialSelection?.road_segment_id, initialSelection?.latitude, initialSelection?.longitude]);

  useEffect(() => () => pinController.current?.abort(), []);

  const handleClearPin = () => {
    pinController.current?.abort();
    pinSequence.current += 1;
    setBusy(false);
    setSelection(null);
    setFeature(null);
    setPinState('idle');
    setMessage(DEFAULT_MESSAGE);
  };

  const handleMapClick = async ({ lat, lon }) => {
    if (readOnly) return;
    pinController.current?.abort();
    const controller = new AbortController();
    pinController.current = controller;
    const sequence = ++pinSequence.current;

    setBusy(true);
    setPinState('validating');
    setFeature(null);
    setSelection({
      latitude: lat,
      longitude: lon,
      road_id: null,
      road_segment_id: null,
      road_name: '',
      location_match_status: 'pending',
      location_source: 'map_pin',
      jurisdiction_valid: false,
    });
    setMessage('Validating jurisdiction for the selected coordinates…');

    try {
      const validation = await validateAdminInspectionLocation(
        { latitude: lat, longitude: lon },
        { signal: controller.signal }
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
      const body = await response.json();
      if (!response.ok || !body?.success) {
        throw new Error(body?.error?.message || 'Road matching is unavailable; please retry.');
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
                : 'Click on the map to drop a pin. The server validates your jurisdiction and matches the nearest active SRAMS road segment within 35 m.'}
            </p>
          </div>
          <button type="button" className="btn btn-outline btn-sm" onClick={onClose}>
            Close
          </button>
        </header>

        <div className="srams-location-picker-map">
          <GISMap
            gisClient={client}
            tileConfig={tileConfig}
            initialCenter={flyToTarget?.center || INDIA_CENTER}
            initialZoom={flyToTarget?.zoom || 4}
            minZoom={4}
            showBoundaries={false}
            showReports={false}
            interactiveRoads={false}
            animateMapChanges={false}
            selectedSegmentFeature={feature}
            pickedLocation={
              selection?.latitude != null && selection?.longitude != null
                ? { lat: Number(selection.latitude), lon: Number(selection.longitude) }
                : null
            }
            flyToTarget={flyToTarget}
            onMapClick={readOnly ? null : handleMapClick}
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
