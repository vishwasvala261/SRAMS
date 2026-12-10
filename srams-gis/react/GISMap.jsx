import React, { useEffect, useRef } from 'react';
import {
  CircleMarker,
  MapContainer,
  ScaleControl,
  ZoomControl,
  useMap,
  useMapEvents,
} from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import GISBaseLayer from './GISBaseLayer.jsx';
import ActiveCoverageLayer from './ActiveCoverageLayer.jsx';
import VectorRoadLayer from './VectorRoadLayer.jsx';
import RoadSegmentLayer from './RoadSegmentLayer.jsx';
import { INDIA_CENTER, INDIA_INITIAL_ZOOM } from '../core/constants.ts';

function MapViewportController({ flyToTarget, onViewportChange, onMapClick = null }) {
  const map = useMap();
  const onViewportChangeRef = useRef(onViewportChange);
  const onMapClickRef = useRef(onMapClick);
  onViewportChangeRef.current = onViewportChange;
  onMapClickRef.current = onMapClick;

  const emitViewport = () => {
    const b = map.getBounds();
    if (typeof onViewportChangeRef.current === 'function') {
      onViewportChangeRef.current({
        zoom: map.getZoom(),
        bbox: [
          Number(b.getWest().toFixed(5)),
          Number(b.getSouth().toFixed(5)),
          Number(b.getEast().toFixed(5)),
          Number(b.getNorth().toFixed(5)),
        ],
      });
    }
  };

  useMapEvents({
    moveend: emitViewport,
    zoomend: emitViewport,
    click: (e) => {
      if (typeof onMapClickRef.current === 'function' && e?.latlng) {
        onMapClickRef.current({ lat: e.latlng.lat, lon: e.latlng.lng });
      }
    },
  });

  useEffect(() => {
    emitViewport();
    const container = map.getContainer();
    let timer = null;
    const scheduleInvalidate = () => {
      if (timer) clearTimeout(timer);
      timer = setTimeout(() => {
        try {
          map.invalidateSize({ pan: false });
        } catch {
          // ignore unmounted frame
        }
      }, 80);
    };

    let ro = null;
    if (typeof ResizeObserver !== 'undefined' && container) {
      ro = new ResizeObserver(scheduleInvalidate);
      ro.observe(container);
    }
    window.addEventListener('resize', scheduleInvalidate);

    return () => {
      if (timer) clearTimeout(timer);
      if (ro) ro.disconnect();
      window.removeEventListener('resize', scheduleInvalidate);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map]);

  useEffect(() => {
    if (!flyToTarget) return;
    if (flyToTarget.bounds) {
      map.fitBounds(flyToTarget.bounds, { padding: [24, 24], maxZoom: flyToTarget.maxZoom || 16 });
    } else if (flyToTarget.center) {
      map.setView(flyToTarget.center, flyToTarget.zoom || INDIA_INITIAL_ZOOM);
    }
  }, [map, flyToTarget]);

  return null;
}

export default function GISMap({
  gisClient = null,
  tileConfig,
  tileState = null,
  initialCenter = INDIA_CENTER,
  initialZoom = INDIA_INITIAL_ZOOM,
  minZoom = 4,
  maxBounds = [
    [2.0, 62.0],
    [40.0, 102.0],
  ],
  conditionFilter,
  highwayFilter,
  priorityFilter = '',
  tileCacheBuster = 0,
  showBoundaries = true,
  showReports = true,
  activeCoverageRegions = [],
  selectedSegmentFeature = null,
  highlightedCorridor = null,
  selectedRegionFeature = null,
  reports = [],
  pickedLocation = null,
  flyToTarget = null,
  onSelectSegment,
  onSelectMapRegion,
  onViewportChange,
  onMapClick = null,
  onTileLoad,
  onTileError,
  onVectorTileError,
}) {
  const effectiveMaxZoom = tileState?.activeConfig?.maxZoom || tileConfig?.maxZoom || 20;
  return (
    <div className="gis-map-frame">
      <MapContainer
        center={initialCenter}
        zoom={initialZoom}
        minZoom={minZoom}
        maxZoom={effectiveMaxZoom}
        maxBounds={maxBounds}
        zoomControl={false}
        className="gis-leaflet-container"
      >
        <ZoomControl position="topright" />
        <ScaleControl position="bottomleft" imperial={false} />
        <GISBaseLayer
          tileConfig={tileConfig}
          tileState={tileState}
          onTileLoad={onTileLoad}
          onTileError={onTileError}
        />
        <ActiveCoverageLayer activeRegions={activeCoverageRegions} visible={showBoundaries} />
        <VectorRoadLayer
          gisClient={gisClient}
          conditionFilter={conditionFilter}
          highwayFilter={highwayFilter}
          priorityFilter={priorityFilter}
          cacheBuster={tileCacheBuster}
          showBoundaries={showBoundaries}
          onSelectSegment={onSelectSegment}
          onSelectMapRegion={onSelectMapRegion}
          onTileError={onVectorTileError || onTileError}
        />
        <RoadSegmentLayer
          selectedSegmentFeature={selectedSegmentFeature}
          highlightedCorridor={highlightedCorridor}
          selectedRegionFeature={selectedRegionFeature}
          reports={reports}
          showReports={showReports}
        />
        {pickedLocation &&
          Number.isFinite(pickedLocation.lat) &&
          Number.isFinite(pickedLocation.lon) && (
            <CircleMarker
              center={[pickedLocation.lat, pickedLocation.lon]}
              radius={8}
              pathOptions={{ color: '#0f766e', fillColor: '#14b8a6', fillOpacity: 0.9, weight: 2 }}
            />
          )}
        <MapViewportController
          flyToTarget={flyToTarget}
          onViewportChange={onViewportChange}
          onMapClick={onMapClick}
        />
      </MapContainer>
    </div>
  );
}
