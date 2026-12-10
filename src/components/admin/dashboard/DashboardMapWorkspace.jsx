import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';
import '../../../../srams-gis/react/styles.css';
import GISMap from '../../gis/GISMap.jsx';

export default function DashboardMapWorkspace({
  children,
  gisClient = null,
  gisContext = null,
  gisLoading = false,
  gisError = '',
  tileState = null,
  selectedSegmentFeature = null,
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
      </div>

      <div
        id="srams-road-map-canvas"
        className="srams-map-canvas-slot"
        data-testid="road-condition-map-container"
        style={{ minHeight: '420px', position: 'relative' }}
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
            reports={reports}
            flyToTarget={flyToTarget}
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
