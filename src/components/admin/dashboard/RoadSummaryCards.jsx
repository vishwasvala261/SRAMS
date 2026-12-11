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
      id="srams-priority-summary-section"
      className="srams-summary-section"
      aria-labelledby="srams-priority-summary-heading"
    >
      <div className="srams-summary-section-header">
        <h2 id="srams-priority-summary-heading" className="srams-summary-section-title">
          {title}
        </h2>
        {gisSummary && typeof gisSummary.total_segments === 'number' && (
          <p className="srams-drawer-muted" style={{ margin: 0 }}>
            {gisSummary.total_segments.toLocaleString()} segments &middot;{' '}
            {Number(gisSummary.total_road_length_km || 0).toFixed(1)} km mapped &middot;{' '}
            {Number(gisSummary.assessed_segments || 0).toLocaleString()} assessed &middot;{' '}
            {Number(gisSummary.total_reports || 0).toLocaleString()} citizen reports
          </p>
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
