import React, { useMemo, useRef } from 'react';
import { TileLayer } from 'react-leaflet';
import { resolveTileProviderConfig } from '../core/tileProvider.ts';

export default function GISBaseLayer({
  tileConfig = null,
  tileState = null,
  onTileLoad = null,
  onTileError = null,
}) {
  const onTileLoadRef = useRef(onTileLoad);
  const onTileErrorRef = useRef(onTileError);
  const tileStateRef = useRef(tileState);
  onTileLoadRef.current = onTileLoad;
  onTileErrorRef.current = onTileError;
  tileStateRef.current = tileState;

  const resolved = useMemo(
    () => tileState?.activeConfig || tileConfig || resolveTileProviderConfig(),
    [tileState?.activeConfig, tileConfig]
  );

  const eventHandlers = useMemo(
    () => ({
      tileload: () => {
        const st = tileStateRef.current;
        const needsRecoveryDispatch = !st || st.mode !== 'primary' || (st.errorCount || 0) > 0;
        if (needsRecoveryDispatch && typeof onTileLoadRef.current === 'function') {
          onTileLoadRef.current();
        }
      },
      tileerror: () => {
        if (typeof onTileErrorRef.current === 'function') {
          onTileErrorRef.current();
        }
      },
    }),
    []
  );

  if (tileState?.mode === 'unavailable') {
    return null;
  }

  const layerKey = tileState
    ? `${resolved.providerId}:${tileState.mode}:${tileState.manualRetriesUsed}:${resolved.maxZoom}`
    : `${resolved.providerId}:${resolved.maxZoom}`;

  return (
    <TileLayer
      key={layerKey}
      url={resolved.url}
      attribution={resolved.attribution}
      minZoom={resolved.minZoom ?? 4}
      maxZoom={resolved.maxZoom ?? 19}
      tileSize={resolved.tileSize ?? 256}
      zoomOffset={resolved.zoomOffset ?? 0}
      crossOrigin={resolved.crossOrigin ?? false}
      keepBuffer={1}
      updateWhenIdle={true}
      eventHandlers={eventHandlers}
    />
  );
}
