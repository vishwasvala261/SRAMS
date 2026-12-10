import React from 'react';
import '../../../../srams-gis/react/styles.css';
import { SramsGisWorkspace } from '../../../../srams-gis/react/index.js';
import { getActiveCsrfToken } from '../../../services/authService.js';

export default function DashboardMapWorkspace({
  user,
  gisPrincipal = null,
  assignedEngineers = [],
  isPriorityCollapsed = false,
  onTogglePriorityPanel,
  onOverviewLoaded,
  onSummaryLoaded,
  onMaintenanceLoaded,
  onSegmentSelect,
  focusSegmentRequest = null,
  onSessionExpired,
}) {
  const initialRegionId =
    gisPrincipal?.authorized_region_ids?.[0] || gisPrincipal?.state_region_id || '';
  const jurisdictionLabel = [
    'India',
    user?.state || null,
    user?.district || null,
    gisPrincipal?.governing_body_name || user?.governing_body || null,
  ]
    .filter(Boolean)
    .join(' · ');

  return (
    <section
      className="srams-workspace-card srams-map-workspace srams-gis-primary-workspace"
      aria-labelledby="road-map-workspace-heading"
    >
      <div className="srams-workspace-header">
        <div className="srams-workspace-header-left">
          <h2 id="road-map-workspace-heading" className="srams-workspace-title">
            Road Network GIS Workspace
          </h2>
          {jurisdictionLabel && (
            <span className="srams-workspace-jurisdiction-pill" title={jurisdictionLabel}>
              {jurisdictionLabel}
            </span>
          )}
        </div>

        <div className="srams-workspace-header-actions">
          {typeof onTogglePriorityPanel === 'function' && (
            <button
              type="button"
              className="btn btn-outline btn-sm"
              onClick={onTogglePriorityPanel}
              data-testid="toggle-priority-panel-btn"
            >
              {isPriorityCollapsed ? 'Show Repair Queue' : 'Expand Map'}
            </button>
          )}
        </div>
      </div>

      <div
        id="srams-road-map-canvas"
        className="srams-map-canvas srams-gis-map-host"
        data-testid="road-map-workspace"
      >
        <SramsGisWorkspace
          apiBaseUrl="/api/v1"
          credentials="include"
          getCsrfToken={getActiveCsrfToken}
          authPrincipal={gisPrincipal}
          assignedEngineers={assignedEngineers}
          initialRegionId={initialRegionId}
          enableCitizenReporting={false}
          showOverviewStrip={false}
          onOverviewLoaded={onOverviewLoaded}
          onSummaryLoaded={onSummaryLoaded}
          onMaintenanceLoaded={onMaintenanceLoaded}
          onSegmentSelect={onSegmentSelect}
          focusSegmentRequest={focusSegmentRequest}
          onSessionExpired={onSessionExpired}
        />
      </div>
    </section>
  );
}
