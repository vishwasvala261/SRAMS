import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createGisClient } from '../../../srams-gis/core/gisClient.ts';
import { INDIA_CENTER } from '../../../srams-gis/core/constants.ts';
import { resolveTileProviderConfig } from '../../../srams-gis/core/tileProvider.ts';
import GISMap from '../../../srams-gis/react/GISMap.jsx';
import { searchAdminInspectionLocations, validateAdminInspectionLocation } from '../../services/assignmentService.js';

export default function InspectionLocationPicker({ open, initialSelection = null, onConfirm, onClose, readOnly = false }) {
  const client = useMemo(() => createGisClient({ baseUrl: '/api/v1', credentials: 'include' }), []);
  const [selection, setSelection] = useState(initialSelection);
  const [selectedArea, setSelectedArea] = useState(null);
  const [feature, setFeature] = useState(null);
  const [busy, setBusy] = useState(false);
  const [pinState, setPinState] = useState('idle');
  const [message, setMessage] = useState('Search an area or landmark, then click the map to place the inspection pin.');
  const [flyToTarget, setFlyToTarget] = useState(initialSelection?.latitude != null
    ? { center: [Number(initialSelection.latitude), Number(initialSelection.longitude)], zoom: 17 }
    : { center: INDIA_CENTER, zoom: 4 });
  const [tileConfig] = useState(() => resolveTileProviderConfig());
  const [query, setQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [searchStatus, setSearchStatus] = useState('idle');
  const [searchNote, setSearchNote] = useState('');
  const [osmFeatures, setOsmFeatures] = useState([]);
  const [osmPlaces, setOsmPlaces] = useState([]);
  const [osmStatus, setOsmStatus] = useState('idle');
  const [selectedOsmRoad, setSelectedOsmRoad] = useState(null);
  const [mapViewport, setMapViewport] = useState(null);
  const pinSequence = useRef(0);
  const searchSequence = useRef(0);
  const searchController = useRef(null);

  useEffect(() => {
    if (!open) return;
    setSelection(initialSelection || null);
    setSelectedArea(null);
    setFeature(null);
    setSearchResults([]);
    setSearchStatus('idle');
    setSearchNote('');
    setOsmFeatures([]);
    setOsmPlaces([]);
    setSelectedOsmRoad(null);
    setPinState('idle');
    setMessage('Search an area or landmark, then click the map to place the inspection pin.');
    setFlyToTarget(initialSelection?.latitude != null
      ? { center: [Number(initialSelection.latitude), Number(initialSelection.longitude)], zoom: 17 }
      : { center: INDIA_CENTER, zoom: 4 });
  }, [open, initialSelection?.road_segment_id, initialSelection?.latitude, initialSelection?.longitude]);

  useEffect(() => () => searchController.current?.abort(), []);

  const searchPlaces = async (event) => {
    event.preventDefault();
    const term = query.trim();
    if (term.length < 2) {
      setSearchResults([]);
      setSearchStatus('empty');
      setSearchNote('Enter at least two characters to search geographic data.');
      return;
    }
    searchController.current?.abort();
    const controller = new AbortController();
    searchController.current = controller;
    const sequence = ++searchSequence.current;
    setSearchStatus('loading');
    setSearchNote('Searching SRAMS jurisdiction records and hosted OSM road data…');
    setOsmStatus('loading');
    try {
      const [placeResult, osmResult] = await Promise.allSettled([
        searchAdminInspectionLocations(term, { signal: controller.signal, internalOnly: true }),
        fetch(`/api/v1/osm/roads/search?q=${encodeURIComponent(term)}`, {
          credentials: 'include', signal: controller.signal, headers: { Accept: 'application/json' },
        }).then(async (response) => {
          const body = await response.json();
          if (!response.ok || !body?.success) throw new Error(body?.error?.message || 'OSM road search failed.');
          return body.data || {};
        }),
      ]);
      if (sequence !== searchSequence.current) return;
      const osm = osmResult.status === 'fulfilled' ? osmResult.value : null;
      setOsmFeatures(osm?.features || []);
      setOsmPlaces(osm?.places || []);
      setOsmStatus(osm ? ((osm.features || []).length ? 'results' : 'empty') : 'error');
      const result = placeResult.status === 'fulfilled' ? placeResult.value : { items: [], fallback_status: 'unavailable' };
      setSearchResults(result.items || []);
      setSearchStatus((result.items || []).length ? 'results' : 'empty');
      if (osm?.places?.length) {
        const p = osm.places[0];
        const lat = Number(p.lat); const lon = Number(p.lon);
        if (Number.isFinite(lat) && Number.isFinite(lon)) setFlyToTarget({ center: [lat, lon], zoom: 14 });
      }
      if (osmResult.status === 'rejected') {
        setSearchNote(`OSM road provider unavailable: ${osmResult.reason?.message || 'try again later'}. SRAMS place results remain available.`);
      } else if (result.fallback_status === 'unavailable') {
        setSearchNote('No SRAMS area record matched. The geographic search provider is temporarily unavailable.');
      } else if (result.fallback_status === 'not_configured') {
        setSearchNote('No SRAMS area record matched. External place search is not configured; no locality was invented.');
      } else if (!(result.items || []).length) {
        setSearchNote('No matching geographic records were found within your authorized jurisdiction.');
      } else {
        setSearchNote(result.boundary_notice || 'Select a result to navigate; search does not place or confirm the inspection pin.');
      }
    } catch (error) {
      if (error.name === 'AbortError' || sequence !== searchSequence.current) return;
      setSearchStatus('error');
      setSearchResults([]);
      setSearchNote(error.message || 'Unable to search geographic records.');
    }
  };

  const loadViewportRoads = async () => {
    if (!mapViewport?.bbox || mapViewport.zoom < 11) {
      setOsmStatus('error');
      setSearchNote('Zoom in to a neighborhood before loading roads for the current view.');
      return;
    }
    setOsmStatus('loading');
    try {
      const bbox = mapViewport.bbox.join(',');
      const response = await fetch(`/api/v1/osm/roads/search?bbox=${encodeURIComponent(bbox)}`, {
        credentials: 'include', headers: { Accept: 'application/json' },
      });
      const body = await response.json();
      if (!response.ok || !body?.success) throw new Error(body?.error?.message || 'Viewport road search failed.');
      const data = body.data || {};
      setOsmFeatures(data.features || []);
      setOsmPlaces([]);
      setSelectedOsmRoad(null);
      setOsmStatus((data.features || []).length ? 'results' : 'empty');
    } catch (error) {
      setOsmStatus('error');
      setSearchNote(error.message || 'OSM road provider is unavailable.');
    }
  };

  const selectOsmPlace = (place) => {
    const lat = Number(place.lat); const lon = Number(place.lon);
    if (Number.isFinite(lat) && Number.isFinite(lon)) {
      setFlyToTarget({ center: [lat, lon], zoom: 14 });
      setSelectedArea({ name: place.display_name, source: 'osm_nominatim', boundary_status: 'unavailable' });
      setMessage('OSM place selected for navigation only. No SRAMS asset was created.');
    }
  };

  const selectOsmRoad = (road) => {
    if (!road?.geometry?.coordinates?.length) return;
    setSelectedOsmRoad(road);
    setMessage(`${road.properties?.name || road.properties?.ref || 'Unnamed OSM road'} selected for preview. OSM IDs are not SRAMS road IDs.`);
  };

  const positionAtSelectedOsmRoad = () => {
    const coords = selectedOsmRoad?.geometry?.coordinates || [];
    const point = coords[Math.floor(coords.length / 2)];
    if (!point) return;
    setFlyToTarget({ center: [Number(point[1]), Number(point[0])], zoom: 17 });
    setSelectedArea({ name: selectedOsmRoad.properties?.name || 'OSM road location', source: 'osm_road_preview', boundary_status: 'unavailable' });
    setMessage('Road is an external OSM preview only. Click the map and use the normal SRAMS validation/manual-pin workflow to set an assignment target.');
  };

  const updateSearchQuery = (value) => {
    searchSequence.current += 1;
    searchController.current?.abort();
    setQuery(value);
    setSearchResults([]);
    setSearchStatus('idle');
    setSearchNote('Submit a search to find available geographic records.');
    setOsmFeatures([]);
    setOsmPlaces([]);
    setSelectedOsmRoad(null);
    setOsmStatus('idle');
  };

  const selectArea = (item) => {
    pinSequence.current += 1;
    searchController.current?.abort();
    setBusy(false);
    setPinState('idle');
    setSelectedArea(item);
    setSelection(null);
    setFeature(null);
    setPinState('idle');
    setMessage('Area selected for navigation only. Click inside the map to place the inspection pin.');
    const geometry = item.boundary_geometry;
    if (geometry?.coordinates) {
      const coords = geometry.type === 'Point'
        ? [[geometry.coordinates[1], geometry.coordinates[0]]]
        : geometry.type === 'Polygon'
          ? geometry.coordinates.flat().map(([lon, lat]) => [lat, lon])
          : geometry.type === 'MultiPolygon'
            ? geometry.coordinates.flat(2).map(([lon, lat]) => [lat, lon])
            : [];
      if (coords.length) {
        const lats = coords.map(([lat]) => lat);
        const lons = coords.map(([, lon]) => lon);
        const bounds = [[Math.min(...lats), Math.min(...lons)], [Math.max(...lats), Math.max(...lons)]];
        setFlyToTarget({ bounds, maxZoom: 16 });
        return;
      }
    }
    if (Array.isArray(item.bbox) && item.bbox.length === 4) {
      const [west, south, east, north] = item.bbox.map(Number);
      setFlyToTarget({ bounds: [[south, west], [north, east]], maxZoom: 15 });
    } else if (Array.isArray(item.center) && item.center.length === 2) {
      setFlyToTarget({ center: item.center.map(Number), zoom: 14 });
    }
  };

  const handleMapClick = async ({ lat, lon }) => {
    const sequence = ++pinSequence.current;
    setBusy(true);
    setPinState('validating');
    setFeature(null);
    setSelection({
      latitude: lat,
      longitude: lon,
      place_name: selectedArea?.name || '',
      road_id: null,
      road_segment_id: null,
      location_match_status: 'pending',
      location_source: 'map_pin',
      jurisdiction_valid: false,
      manual_pin_confirmed: false,
    });
    setMessage('Validating this exact point against your authorized jurisdiction…');

    try {
      const validation = await validateAdminInspectionLocation({
        latitude: lat,
        longitude: lon,
        admin_region_id: selectedArea?.source === 'srams_admin_regions' && selectedArea.boundary_status === 'verified'
          ? selectedArea.region_id
          : null,
      });
      if (sequence !== pinSequence.current) return;
      if (!validation.valid) throw new Error('The selected point is outside the authorized jurisdiction.');

      setMessage('Jurisdiction valid. Checking for a genuine active road match…');
      const response = await fetch(`/api/v1/road-segments/nearest?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}`, {
        credentials: 'include', headers: { Accept: 'application/json' },
      });
      const body = await response.json();
      if (!response.ok || !body?.success) throw new Error(body?.error?.message || 'Road matching is unavailable; retry before confirming.');
      if (sequence !== pinSequence.current) return;
      const result = body.data || body;
      const props = result.segment?.properties || {};
      const roadId = result.road_id || props.road_id || props.road_ref || null;
      const matched = Boolean(result.matched && props.segment_id && roadId);
      const placeName = selectedArea?.name || validation.admin_region_name || '';
      const locationText = [placeName, `${lat.toFixed(6)}, ${lon.toFixed(6)}`].filter(Boolean).join(' · ');
      if (matched) {
        setFeature(result.segment);
        setSelection({
          latitude: lat,
          longitude: lon,
          place_name: placeName,
          road_id: roadId,
          road_segment_id: props.segment_id,
          road_name: result.road_name || props.road_name || props.road_ref || 'Unnamed verified road',
          location: locationText,
          location_match_status: 'matched',
          road_match_status: 'matched',
          location_source: 'map_pin',
          admin_region_id: validation.admin_region_id,
          admin_region_name: validation.admin_region_name,
          match_distance_m: result.distance_m,
          jurisdiction_valid: true,
          manual_pin_confirmed: false,
        });
        setPinState('matched');
        setMessage(`Jurisdiction validated. Matched ${result.road_name || roadId} at ${result.distance_m} m. Review and confirm this exact pin.`);
      } else {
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
          location_source: 'manual_pin',
          admin_region_id: validation.admin_region_id,
          admin_region_name: validation.admin_region_name,
          match_distance_m: null,
          jurisdiction_valid: true,
          manual_pin_confirmed: false,
        });
        setPinState('unmatched');
        setMessage('Jurisdiction validated, but no verified road match was found. Confirming will save this as an unmatched location with NULL road IDs.');
      }
      setFlyToTarget({ center: [lat, lon], zoom: 17 });
    } catch (error) {
      if (sequence !== pinSequence.current) return;
      setPinState('invalid');
      setSelection((current) => current ? { ...current, validation_error: error.message } : current);
      setMessage(error.message || 'This point could not be validated. Confirmation is disabled.');
    } finally {
      if (sequence === pinSequence.current) setBusy(false);
    }
  };

  const canConfirm = Boolean(
    !readOnly && selection?.jurisdiction_valid && !busy &&
    (selection?.location_match_status === 'matched' && selection?.road_id && selection?.road_segment_id ||
      selection?.location_match_status === 'unmatched' && selection?.manual_pin_confirmed === true)
  );
  const selectedRegionFeature = selectedArea?.boundary_geometry
    ? { region_id: selectedArea.result_id, name: selectedArea.name, geometry: selectedArea.boundary_geometry, boundary_status: selectedArea.boundary_status }
    : null;

  if (!open) return null;

  return (
    <div className="srams-modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose?.()}>
      <section className="srams-modal-panel srams-location-picker" role="dialog" aria-modal="true" aria-labelledby="inspection-location-picker-title">
        <header className="srams-location-picker-header">
          <div><h2 id="inspection-location-picker-title">Select Inspection Location</h2><p>Search navigates the map. A separate pin is required, and the server validates its jurisdiction.</p></div>
          <button type="button" className="btn btn-outline btn-sm" onClick={onClose}>Close</button>
        </header>
        {!readOnly && <div className="srams-location-picker-search">
          <form onSubmit={searchPlaces} role="search">
            <label htmlFor="inspection-area-search">Search an Indian road, highway reference, locality or landmark</label>
            <div className="srams-location-search-row">
              <input id="inspection-area-search" value={query} onChange={(event) => updateSearchQuery(event.target.value)} placeholder="Pune, MG Road, Mumbai, NH 48..." maxLength={120} />
              <button type="submit" className="btn btn-outline btn-sm" disabled={searchStatus === 'loading'}>{searchStatus === 'loading' ? 'Searching…' : 'Search'}</button>
            </div>
          </form>
          <p role="status">{searchNote}</p>
          <div className="srams-location-search-row">
            <button type="button" className="btn btn-outline btn-sm" onClick={loadViewportRoads} disabled={osmStatus === 'loading'}>Find roads in current map view</button>
            <span role="status">{osmStatus === 'loading' ? 'Loading OSM road features…' : osmStatus === 'results' ? `${osmFeatures.length} OSM road previews` : osmStatus === 'empty' ? 'No road features in this view/search' : osmStatus === 'error' ? 'OSM provider unavailable' : 'Road discovery is submitted on demand'}</span>
          </div>
          {osmPlaces.length > 0 && <ul className="srams-location-search-results" aria-label="OpenStreetMap place results">
            {osmPlaces.map((place) => <li key={`${place.osm_type}:${place.osm_id}`}><button type="button" onClick={() => selectOsmPlace(place)}><strong>{place.display_name}</strong><span>OSM {place.osm_type}/{place.osm_id} · navigation only</span></button></li>)}
          </ul>}
          {searchResults.length > 0 && <ul className="srams-location-search-results" aria-label="Geographic search results">
            {searchResults.map((item) => <li key={item.result_id}>
              <button type="button" onClick={() => selectArea(item)}>
                <strong>{item.name}</strong><span>{[item.place_type, item.parent_region_name, item.source === 'osm_nominatim' ? 'OpenStreetMap search result' : 'SRAMS geographic data'].filter(Boolean).join(' · ')}</span>
                <small>{item.boundary_status === 'verified' ? `Verified boundary · ${item.boundary_source}` : item.boundary_status === 'provider_unverified' ? 'OSM-mapped outline; not jurisdiction proof' : 'Boundary unavailable'}</small>
              </button>
            </li>)}
          </ul>}
          {(osmFeatures.length > 0 || osmPlaces.length > 0 || searchResults.some((item) => item.source === 'osm_nominatim')) && <small>© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a> (ODbL). External roads are previews, not SRAMS assets.</small>}
          {selectedArea && <p className="srams-location-selected-area">Navigation area: <strong>{selectedArea.name}</strong>. {selectedArea.boundary_status === 'unavailable' ? 'Boundary unavailable; no outline is shown.' : 'Area selection does not place or confirm a pin.'}</p>}
        </div>}
        <div className="srams-location-picker-map">
          <GISMap gisClient={client} tileConfig={tileConfig} initialCenter={flyToTarget?.center || INDIA_CENTER} initialZoom={flyToTarget?.zoom || 4} minZoom={4} showBoundaries={false} showReports={false} interactiveRoads={false} animateMapChanges={false} selectedSegmentFeature={feature} selectedRegionFeature={selectedRegionFeature} pickedLocation={selection ? { lat: Number(selection.latitude), lon: Number(selection.longitude) } : null} flyToTarget={flyToTarget} onMapClick={readOnly ? null : handleMapClick} onViewportChange={setMapViewport} externalRoadFeatures={osmFeatures} onSelectExternalRoad={selectOsmRoad} />
        </div>
        <div className="srams-location-picker-summary">
          <p role="status">{busy ? 'Validating location…' : message}</p>
          {selectedOsmRoad && <div className="srams-location-selected-area" aria-live="polite">
            <strong>{selectedOsmRoad.properties?.name || selectedOsmRoad.properties?.ref || 'Unnamed road'}</strong>
            <div>OSM identifier: {selectedOsmRoad.properties?.osm_identifier}</div>
            <div>Highway: {selectedOsmRoad.properties?.highway || 'unknown'} · ref: {selectedOsmRoad.properties?.ref || '—'}</div>
            <div>Preview validation: {selectedOsmRoad.properties?.validation_status || 'not classified'}{selectedOsmRoad.properties?.validation_warnings?.length ? ` · ${selectedOsmRoad.properties.validation_warnings.join(', ')}` : ''}</div>
            <div>SRAMS road ID: — · SRAMS segment ID: — (not created by search)</div>
            {!readOnly && <button type="button" className="btn btn-outline btn-sm" onClick={positionAtSelectedOsmRoad}>Use as pin location</button>}
          </div>}
          {selectedArea?.source === 'osm_nominatim' && <small>Geographic search data © OpenStreetMap contributors. Search outlines are unverified context, not jurisdiction boundaries.</small>}
          {selection && <dl>
            <div><dt>Area</dt><dd>{selection.place_name || selectedArea?.name || 'Not resolved'}</dd></div>
            <div><dt>Coordinates</dt><dd>{Number(selection.latitude).toFixed(6)}, {Number(selection.longitude).toFixed(6)}</dd></div>
            <div><dt>Jurisdiction</dt><dd>{selection.admin_region_name || (selection.jurisdiction_valid ? 'Validated' : 'Not validated')}</dd></div>
            <div><dt>Road ID</dt><dd>{selection.road_id || '—'}</dd></div>
            <div><dt>Segment</dt><dd>{selection.road_segment_id || '—'}</dd></div>
            <div><dt>Road match</dt><dd>{selection.road_match_status || selection.location_match_status}{selection.match_distance_m != null ? ` · ${selection.match_distance_m} m` : ''}</dd></div>
          </dl>}
          {!readOnly && selection?.location_match_status === 'unmatched' && selection.jurisdiction_valid && <label className="srams-location-manual-confirm"><input type="checkbox" checked={selection.manual_pin_confirmed === true} onChange={(event) => setSelection((current) => ({ ...current, manual_pin_confirmed: event.target.checked }))} /> I confirm this target has no verified road match; save it with NULL road and segment IDs.</label>}
          <footer>
            {!readOnly && <button type="button" className="btn btn-outline" onClick={() => { pinSequence.current += 1; setBusy(false); setSelection(null); setFeature(null); setPinState('idle'); setMessage('Pin cleared. Search results remain navigation-only.'); }}>Clear pin</button>}
            <button type="button" className="btn btn-outline" onClick={onClose}>Cancel</button>
            {!readOnly && <button type="button" className="btn btn-teal" disabled={!canConfirm} onClick={() => onConfirm?.({ ...selection, manual_pin_confirmed: selection.location_match_status === 'unmatched' })}>Confirm Location</button>}
          </footer>
          <span className="srams-location-pin-status" data-status={pinState}>{pinState === 'matched' ? 'Road matched' : pinState === 'unmatched' ? 'Road unmatched' : pinState === 'validating' ? 'Validating jurisdiction' : pinState === 'invalid' ? 'Validation failed' : 'No pin selected'}</span>
        </div>
      </section>
    </div>
  );
}
