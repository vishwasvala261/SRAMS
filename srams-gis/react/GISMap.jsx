import React, { useEffect, useRef } from 'react';
import {
  CircleMarker,
  GeoJSON,
  MapContainer,
  Popup,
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

function MapViewportController({ flyToTarget, onViewportChange, onMapClick = null, animateMapChanges = true }) {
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
      map.fitBounds(flyToTarget.bounds, {
        padding: [24, 24],
        maxZoom: flyToTarget.maxZoom || 16,
        animate: animateMapChanges,
      });
    } else if (flyToTarget.center) {
      map.setView(flyToTarget.center, flyToTarget.zoom || INDIA_INITIAL_ZOOM, { animate: animateMapChanges });
    }
  }, [map, flyToTarget, animateMapChanges]);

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
  externalRoadFeatures = [],
  onSelectExternalRoad,
  interactiveRoads = true,
  animateMapChanges = true,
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
        zoomAnimation={animateMapChanges}
        fadeAnimation={animateMapChanges}
        markerZoomAnimation={animateMapChanges}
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
          interactive={interactiveRoads}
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
        {externalRoadFeatures?.length > 0 && (
          <GeoJSON
            key={`external-osm-${externalRoadFeatures.length}-${externalRoadFeatures[0]?.id || ''}`}
            data={{ type: 'FeatureCollection', features: externalRoadFeatures }}
            style={() => ({ color: '#f97316', weight: 5, opacity: 0.9, dashArray: '7 5' })}
            eventHandlers={{ click: (event) => onSelectExternalRoad?.(event.layer?.feature) }}
          />
        )}
        {pickedLocation &&
          Number.isFinite(pickedLocation.lat) &&
          Number.isFinite(pickedLocation.lon) && (
            <CircleMarker
              center={[pickedLocation.lat, pickedLocation.lon]}
              radius={8}
              pathOptions={{ color: '#0f766e', fillColor: '#14b8a6', fillOpacity: 0.9, weight: 2 }}
            >
              <Popup>
                <div style={{ fontSize: '0.8rem', lineHeight: 1.45 }}>
                  <strong>{pickedLocation.title || 'Inspection Pin'}</strong>
                  <div>
                    {Number(pickedLocation.lat).toFixed(6)}, {Number(pickedLocation.lon).toFixed(6)}
                  </div>
                  {pickedLocation.subtitle ? <div>{pickedLocation.subtitle}</div> : null}
                </div>
              </Popup>
            </CircleMarker>
          )}
        <MapViewportController
          flyToTarget={flyToTarget}
          onViewportChange={onViewportChange}
          onMapClick={onMapClick}
          animateMapChanges={animateMapChanges}
        />
      </MapContainer>
    </div>
  );
}
