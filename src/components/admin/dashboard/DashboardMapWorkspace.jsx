import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function DashboardMapWorkspace({ children }) {
  return (
    <section
      className="srams-workspace-card srams-map-workspace"
      aria-labelledby="road-condition-map-heading"
    >
      <div className="srams-workspace-header">
        <h2 id="road-condition-map-heading" className="srams-workspace-title">
          Road Condition Map
        </h2>
      </div>

      <div
        id="srams-road-map-canvas"
        className="srams-map-canvas-slot"
        data-testid="road-condition-map-container"
      >
        {children || (
          <div className="srams-map-empty-state">
            <span className="srams-map-empty-icon" aria-hidden="true">
              <AdminUiIcon name="map" size={26} />
            </span>
            <p className="srams-map-empty-title">No road segments available to display</p>
            <p className="srams-map-empty-desc">
              Registered road network segments within your jurisdiction will appear in this map
              view.
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
