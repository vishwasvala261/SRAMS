import React, { useState } from 'react';
import { AdminUiIcon } from '../../Icons.jsx';
import '../../../../srams-gis/react/styles.css';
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
  reports = [],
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
  const [resetTarget, setResetTarget] = useState(null);

  const handleResetMap = () => {
    if (!viewport) return;
    setResetTarget({
      center: [viewport.lat, viewport.lon],
      zoom: viewport.zoom,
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
        {isConfigured && !gisLoading && (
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
        ) : isConfigured ? (
          <GISMap
            gisClient={gisClient}
            tileConfig={tileState?.activeConfig}
            tileState={tileState}
            initialCenter={[viewport.lat, viewport.lon]}
            initialZoom={viewport.zoom}
            showBoundaries={showBoundaries}
            showReports={showReports}
            selectedSegmentFeature={selectedSegmentFeature}
            highlightedCorridor={highlightedCorridor}
            reports={reports}
            flyToTarget={resetTarget || flyToTarget}
            onSelectSegment={onSelectSegment}
            onViewportChange={onViewportChange}
            onTileLoad={onTileLoad}
            onTileError={onTileError}
          />
        ) : (
          <div className="srams-map-empty-state" data-testid="gis-unconfigured-state">
            <span className="srams-map-empty-icon" aria-hidden="true">
              <AdminUiIcon name="map" size={26} />
            </span>
            <p className="srams-map-empty-title">
              GIS coverage is not yet configured for your department.
            </p>
            <p className="srams-map-empty-desc">
              {gisError ||
                'Your department does not currently have an active GIS boundary mapping. Other dashboard modules remain available.'}
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
