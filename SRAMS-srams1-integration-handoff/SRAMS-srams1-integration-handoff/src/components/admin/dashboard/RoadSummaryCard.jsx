import React from 'react';
import { getPriorityCssVariables } from './priorityConfig.js';

export default function RoadSummaryCard({ classification, count }) {
  if (!classification) {
    return null;
  }

  const { key, priority, urgency } = classification;
  const hasCount = typeof count === 'number' && Number.isFinite(count);

  return (
    <article
      className={`srams-summary-card priority-${key}`}
      style={getPriorityCssVariables(classification)}
      data-testid={`priority-summary-card-${key}`}
      data-priority={key}
    >
      <div className="srams-summary-card-left">
        <h3 className="srams-summary-priority-name">{priority}</h3>
        {hasCount && <span className="srams-summary-priority-count">{count}</span>}
      </div>

      <div className="srams-summary-card-right">
        <span className="srams-summary-urgency-label">Urgency</span>
        <span className="srams-summary-urgency-value">{urgency}</span>
      </div>
    </article>
  );
}
