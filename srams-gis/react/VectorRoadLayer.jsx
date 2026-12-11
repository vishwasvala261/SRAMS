import { useEffect, useRef } from 'react';
import L from 'leaflet';
import { useMap } from 'react-leaflet';
import {
  REGION_ACTIVATION_COLORS,
  getRoadFeatureStyle,
} from '../core/constants.ts';
import { createGisClient } from '../core/gisClient.ts';

if (typeof window !== 'undefined') {
  window.L = L;
  if (L.DomEvent && typeof L.DomEvent.fakeStop !== 'function') {
    L.DomEvent.fakeStop = function fakeStop() {};
  }
}

let vectorGridLoaded = false;
async function ensureVectorGrid() {
  if (!vectorGridLoaded) {
    await import('leaflet.vectorgrid');
    vectorGridLoaded = true;
  }
}

const fallbackClient = createGisClient();

export default function VectorRoadLayer({
  gisClient = null,
  conditionFilter = '',
  highwayFilter = '',
  priorityFilter = '',
  cacheBuster = 0,
  showBoundaries = true,
  interactive = true,
  onSelectSegment,
  onSelectMapRegion,
  onTileError,
}) {
  const map = useMap();
  const onSelectSegmentRef = useRef(onSelectSegment);
  const onSelectMapRegionRef = useRef(onSelectMapRegion);
  const onTileErrorRef = useRef(onTileError);
  onSelectSegmentRef.current = onSelectSegment;
  onSelectMapRegionRef.current = onSelectMapRegion;
  onTileErrorRef.current = onTileError;

  useEffect(() => {
    let active = true;
    let gridLayer = null;
    const client = gisClient || fallbackClient;

    ensureVectorGrid()
      .then(() => {
        if (!active || typeof L.vectorGrid?.protobuf !== 'function') return;

        const tileUrl = client.buildVectorTileUrl({
          condition: conditionFilter,
          highway: highwayFilter,
          priority: priorityFilter,
          networkLayer: 'motorable',
          cacheBuster,
        });

        gridLayer = L.vectorGrid.protobuf(tileUrl, {
          rendererFactory: L.canvas.tile,
          interactive,
          maxNativeZoom: 16,
          keepBuffer: 0,
          updateWhenZooming: false,
          updateWhenIdle: true,
          getFeatureId: (feat) =>
            feat.properties?.segment_id || feat.properties?.osm_way_id || feat.properties?.region_id,
          vectorTileLayerStyles: {
            road_segments: (properties, zoom) => getRoadFeatureStyle(properties, zoom),
            admin_regions: (properties, zoom) => {
              if (!showBoundaries) {
                return { stroke: false, fill: false, weight: 0, opacity: 0, fillOpacity: 0 };
              }
              const tier = String(properties?.intelligence_tier || 'context_only');
              const isState =
                properties?.region_type === 'state' || properties?.region_type === 'union_territory';
              const strokeColor =
                REGION_ACTIVATION_COLORS[tier] || REGION_ACTIVATION_COLORS.context_only;
              const isActive = tier === 'active';
              const isPartial = tier === 'partial';
              const isAwaiting = tier === 'awaiting_activation';

              return {
                color: strokeColor,
                weight: isActive ? 2.4 : isPartial ? (zoom <= 6 ? 2.0 : 2.2) : isState ? 1.5 : 1.0,
                opacity: isActive ? 0.92 : isPartial ? 0.8 : isAwaiting ? 0.65 : 0.42,
                dashArray: isActive ? undefined : isPartial ? '6 3' : isState ? undefined : '4 3',
                fill: true,
                fillColor: strokeColor,
                fillOpacity: isActive ? 0.14 : isPartial ? 0.08 : isAwaiting ? 0.05 : 0.02,
              };
            },
          },
        });

        gridLayer.on('click', (e) => {
          const props = e.layer?.properties;
          if (props?.segment_id && typeof onSelectSegmentRef.current === 'function') {
            L.DomEvent.stopPropagation(e);
            onSelectSegmentRef.current(props.segment_id);
          } else if (props?.osm_way_id && e.latlng) {
            L.DomEvent.stopPropagation(e);
            map.setView(e.latlng, Math.max(map.getZoom() + 3, 12));
          } else if (props?.region_id && typeof onSelectMapRegionRef.current === 'function') {
            L.DomEvent.stopPropagation(e);
            onSelectMapRegionRef.current(props.region_id);
          }
        });

        gridLayer.on('tileerror', () => {
          if (typeof onTileErrorRef.current === 'function') {
            onTileErrorRef.current('Some map vector tiles failed to load.');
          }
        });

        gridLayer.addTo(map);
      })
      .catch(() => {
        if (active && typeof onTileErrorRef.current === 'function') {
          onTileErrorRef.current('Unable to initialize vector tile renderer.');
        }
      });

    return () => {
      active = false;
      if (gridLayer && map.hasLayer(gridLayer)) {
        map.removeLayer(gridLayer);
      }
    };
  }, [
    map,
    gisClient,
    conditionFilter,
    highwayFilter,
    priorityFilter,
    cacheBuster,
    showBoundaries,
    interactive,
  ]);

  return null;
}
