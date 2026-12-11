import React, { useState } from 'react';
import { AdminUiIcon } from '../../Icons.jsx';
import '../../../../srams-gis/react/styles.css';
import { INDIA_CENTER, INDIA_INITIAL_ZOOM } from '../../gis/constants.js';
import GISMap from '../../gis/GISMap.jsx';

export default function DashboardMapWorkspace({
  children,
  headerActions = null,
  gisClient = null,
  gisContext = null,
  gisLoading = false,
  gisError = '',
  tileState = null,
  selectedSegmentFeature = null,
  highlightedCorridor = null,
  activeCoverageRegions = [],
  reports = [],
  conditionFilter = '',
  highwayFilter = '',
  priorityFilter = '',
  showBoundaries = true,
  showReports = true,
  flyToTarget = null,
  onSelectSegment = null,
  onViewportChange = null,
  onTileLoad = null,
  onTileError = null,
}) {
  const isConfigured = Boolean(gisContext?.gis_configured && gisContext?.initial_viewport);
  const viewport = gisContext?.initial_viewport;
  const effectiveCenter = isConfigured ? [viewport.lat, viewport.lon] : INDIA_CENTER;
  const effectiveZoom = isConfigured ? viewport.zoom : INDIA_INITIAL_ZOOM;
  const [resetTarget, setResetTarget] = useState(null);

  const handleResetMap = () => {
    setResetTarget({
      center: effectiveCenter,
      zoom: effectiveZoom,
      _ts: Date.now(),
    });
  };

  return (
    <section
      className="srams-workspace-card srams-map-workspace"
      aria-labelledby="road-condition-map-heading"
    >
      <div className="srams-workspace-header">
        <h2 id="road-condition-map-heading" className="srams-workspace-title">
          Road Condition Map
          {viewport?.label ? ` — ${viewport.label}` : ''}
        </h2>
        {!gisLoading && (
          <button
            type="button"
            className="srams-map-reset-btn"
            onClick={handleResetMap}
            title="Reset map to starting location"
            aria-label="Reset map to starting location"
          >
            <svg
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
              <path d="M3 3v5h5" />
            </svg>
            <span>Reset</span>
          </button>
        )}
        {headerActions}
      </div>

      <div
        id="srams-road-map-canvas"
        className="srams-map-canvas-slot"
        data-testid="road-condition-map-container"
        style={{ minHeight: 0, position: 'relative' }}
      >
        {children ? (
          children
        ) : gisLoading ? (
          <div className="srams-map-empty-state">
            <span className="srams-map-empty-icon" aria-hidden="true">
              <AdminUiIcon name="map" size={26} />
            </span>
            <p className="srams-map-empty-title">Loading department GIS jurisdiction...</p>
          </div>
        ) : (
          <>
            {!isConfigured && (
              <div
                className="srams-corridor-geometry-notice"
                role="status"
                data-testid="gis-unconfigured-state"
                style={{
                  position: 'absolute',
                  top: '10px',
                  left: '52px',
                  right: '12px',
                  zIndex: 800,
                  background: 'rgba(15, 23, 42, 0.88)',
                  color: '#f8fafc',
                  padding: '6px 10px',
                  borderRadius: '6px',
                  fontSize: '0.82rem',
                }}
              >
                {gisError ||
                  'Department boundary is not yet mapped — displaying India OSM basemap & active SRAMS layers.'}
              </div>
            )}
            <GISMap
              gisClient={gisClient}
              tileConfig={tileState?.activeConfig}
              tileState={tileState}
              initialCenter={effectiveCenter}
              initialZoom={effectiveZoom}
              conditionFilter={conditionFilter}
              highwayFilter={highwayFilter}
              priorityFilter={priorityFilter}
              showBoundaries={showBoundaries}
              showReports={showReports}
              activeCoverageRegions={activeCoverageRegions}
              selectedSegmentFeature={selectedSegmentFeature}
              highlightedCorridor={highlightedCorridor}
              reports={reports}
              flyToTarget={resetTarget || flyToTarget}
              onSelectSegment={onSelectSegment}
              onViewportChange={onViewportChange}
              onTileLoad={onTileLoad}
              onTileError={onTileError}
            />
          </>
        )}
      </div>
    </section>
  );
}
