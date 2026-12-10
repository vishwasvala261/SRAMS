import React from 'react';
import RoadSummaryCard from './RoadSummaryCard.jsx';
import { PRIORITY_CLASSIFICATIONS } from './priorityConfig.js';

export default function RoadSummaryCards({
  title = 'Priority and Urgency Summary',
  classifications = PRIORITY_CLASSIFICATIONS,
  countsByPriority,
  gisSummary = null,
}) {
  return (
    <section
      className="srams-summary-section"
      aria-labelledby="srams-priority-summary-heading"
    >
      <div className="srams-summary-section-header srams-summary-header-row">
        <h2 id="srams-priority-summary-heading" className="srams-summary-section-title">
          {title}
        </h2>
        {gisSummary && (
          <div className="srams-gis-condition-strip" data-testid="gis-condition-summary-strip">
            <span className="srams-cond-chip is-total">
              Imported: {Number(gisSummary.total_segments || 0).toLocaleString()} segs (
              {Number(gisSummary.total_road_length_km || 0).toLocaleString()} km)
            </span>
            <span className="srams-cond-chip is-good">
              Good: {Number(gisSummary.green_segments || 0).toLocaleString()}
            </span>
            <span className="srams-cond-chip is-fair">
              Fair: {Number(gisSummary.yellow_segments || 0).toLocaleString()}
            </span>
            <span className="srams-cond-chip is-poor">
              Poor: {Number(gisSummary.red_segments || 0).toLocaleString()}
            </span>
            <span className="srams-cond-chip is-unassessed">
              Unassessed: {Number(gisSummary.unverified_segments || 0).toLocaleString()}
            </span>
          </div>
        )}
      </div>

      <div className="srams-summary-grid" data-testid="road-summary-cards-grid">
        {classifications.map((classification) => (
          <RoadSummaryCard
            key={classification.key}
            classification={classification}
            count={countsByPriority?.[classification.key]}
          />
        ))}
      </div>
    </section>
  );
}
