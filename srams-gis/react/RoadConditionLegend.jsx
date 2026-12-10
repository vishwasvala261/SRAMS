import React from 'react';
import { CONDITION_META, REGION_ACTIVATION_META } from '../core/constants.ts';

export default function RoadConditionLegend() {
  return (
    <div className="gis-card">
      <h3 className="gis-card-title">Road Condition Legend (Segments)</h3>
      <ul className="gis-legend-list">
        {CONDITION_META.map((item) => (
          <li key={item.key} className="gis-legend-item">
            <span className="gis-legend-swatch" style={{ backgroundColor: item.color }} />
            <div>
              <strong>{item.label}</strong>
              <span>{item.desc}</span>
            </div>
          </li>
        ))}
      </ul>

      <h4 className="gis-card-subtitle">Region Activation Layer (Boundaries)</h4>
      <ul className="gis-legend-list">
        {REGION_ACTIVATION_META.map((item) => (
          <li key={item.key} className="gis-legend-item">
            <span
              className="gis-legend-swatch"
              style={{
                backgroundColor: item.color,
                borderRadius: '2px',
                border: `2px solid ${item.color}`,
                opacity: 0.85,
              }}
            />
            <div>
              <strong>{item.label}</strong>
              <span>{item.desc}</span>
            </div>
          </li>
        ))}
      </ul>

      <p className="gis-legend-footnote">
        <strong>Separation Rule:</strong> Yellow/grey region outlines indicate administrative boundary
        coverage awaiting activation and never imply assessed road damage. <strong>Unverified (GREY)</strong> road
        segments exist only inside activated municipalities with imported OSM geometries.
      </p>
    </div>
  );
}
