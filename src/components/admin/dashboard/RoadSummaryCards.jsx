import React from 'react';
import RoadSummaryCard from './RoadSummaryCard.jsx';
import { PRIORITY_CLASSIFICATIONS } from './priorityConfig.js';

export default function RoadSummaryCards({
  title = 'Priority and Urgency Summary',
  classifications = PRIORITY_CLASSIFICATIONS,
  countsByPriority
}) {
  return (
    <section
      className="srams-summary-section"
      aria-labelledby="srams-priority-summary-heading"
    >
      <div className="srams-summary-section-header">
        <h2 id="srams-priority-summary-heading" className="srams-summary-section-title">
          {title}
        </h2>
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
