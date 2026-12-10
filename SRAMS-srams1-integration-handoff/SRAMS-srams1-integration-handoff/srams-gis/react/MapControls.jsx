import React from 'react';
import { describeZoomTier } from '../core/constants.ts';

export default function MapControls({
  zoom,
  showBoundaries,
  showReports,
  showReportForm = false,
  enableCitizenReporting = true,
  activeRegionLabel = '',
  onToggleBoundaries,
  onToggleReports,
  onToggleReportForm = null,
  onFocusActiveRegion,
  onResetIndia,
}) {
  return (
    <div className="gis-toolbar">
      <div className="gis-zoom-pill">
        <strong>Zoom {zoom}</strong>
        <span>{describeZoomTier(zoom)}</span>
      </div>

      <div className="gis-toolbar-actions">
        <button
          type="button"
          className={`gis-btn gis-btn-sm ${showBoundaries ? 'gis-btn-primary' : 'gis-btn-outline'}`}
          onClick={onToggleBoundaries}
        >
          {showBoundaries ? 'Hide Boundaries' : 'Show Boundaries'}
        </button>
        <button
          type="button"
          className={`gis-btn gis-btn-sm ${showReports ? 'gis-btn-teal' : 'gis-btn-outline'}`}
          onClick={onToggleReports}
        >
          {showReports ? 'Hide Reports' : 'Show Reports'}
        </button>
        {enableCitizenReporting && typeof onToggleReportForm === 'function' && (
          <button
            type="button"
            className={`gis-btn gis-btn-sm ${showReportForm ? 'gis-btn-primary' : 'gis-btn-outline'}`}
            onClick={onToggleReportForm}
          >
            {showReportForm ? 'Close Citizen Report' : 'Report Road Damage'}
          </button>
        )}
        {activeRegionLabel && typeof onFocusActiveRegion === 'function' && (
          <button type="button" className="gis-btn gis-btn-teal gis-btn-sm" onClick={onFocusActiveRegion}>
            Focus {activeRegionLabel}
          </button>
        )}
        <button type="button" className="gis-btn gis-btn-outline gis-btn-sm" onClick={onResetIndia}>
          Reset to India View
        </button>
      </div>
    </div>
  );
}
