import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function EngineerQuickActions({ onNewInspection, onViewInspections }) {
  return (
    <section
      className="srams-eng-quick-actions-section"
      aria-labelledby="eng-quick-actions-heading"
    >
      <div className="srams-summary-section-header">
        <h2 id="eng-quick-actions-heading" className="srams-summary-section-title">
          Quick Actions
        </h2>
      </div>

      <div className="srams-eng-quick-actions-grid" data-testid="engineer-quick-actions">
        <button
          type="button"
          className="srams-eng-quick-card is-primary"
          onClick={onNewInspection}
          data-testid="quick-action-new-inspection"
        >
          <div className="srams-eng-quick-icon" aria-hidden="true">
            <AdminUiIcon name="road" size={22} />
          </div>
          <div className="srams-eng-quick-copy">
            <strong>New Inspection</strong>
            <span>Start a field road condition assessment and log observations.</span>
          </div>
          <span className="srams-eng-quick-arrow" aria-hidden="true">
            <AdminUiIcon name="arrow-right" size={18} />
          </span>
        </button>

        <button
          type="button"
          className="srams-eng-quick-card is-secondary"
          onClick={onViewInspections}
          data-testid="quick-action-my-inspections"
        >
          <div className="srams-eng-quick-icon" aria-hidden="true">
            <AdminUiIcon name="clipboard" size={22} />
          </div>
          <div className="srams-eng-quick-copy">
            <strong>My Inspections</strong>
            <span>Review scheduled road inspections and assignment details.</span>
          </div>
          <span className="srams-eng-quick-arrow" aria-hidden="true">
            <AdminUiIcon name="arrow-right" size={18} />
          </span>
        </button>
      </div>
    </section>
  );
}
