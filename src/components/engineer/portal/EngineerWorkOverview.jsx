import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

const SUMMARY_CARDS = [
  {
    id: 'assigned-inspections',
    statKey: 'assignedInspections',
    title: 'Assigned Inspections',
    icon: 'clipboard',
    toneClass: 'is-navy',
    emptyHint: 'No inspections assigned yet'
  },
  {
    id: 'pending-inspections',
    statKey: 'pendingInspections',
    title: 'Pending Inspections',
    icon: 'urgent',
    toneClass: 'is-amber',
    emptyHint: 'No pending inspections'
  },
  {
    id: 'submitted-reports',
    statKey: 'submittedReports',
    title: 'Submitted Reports',
    icon: 'file-text',
    toneClass: 'is-teal',
    emptyHint: 'No reports submitted yet'
  },
  {
    id: 'active-maintenance',
    statKey: 'activeMaintenance',
    title: 'Active Maintenance',
    icon: 'maintenance',
    toneClass: 'is-slate',
    emptyHint: 'No active tasks assigned'
  }
];

export default function EngineerWorkOverview({ stats = {} }) {
  return (
    <section
      className="srams-eng-overview-section"
      aria-labelledby="eng-work-overview-heading"
    >
      <div className="srams-summary-section-header">
        <h2 id="eng-work-overview-heading" className="srams-summary-section-title">
          Work Overview
        </h2>
      </div>

      <div className="srams-eng-stats-grid" data-testid="engineer-work-overview-grid">
        {SUMMARY_CARDS.map((card) => {
          const rawValue = stats?.[card.statKey];
          const hasNumericValue = typeof rawValue === 'number' && Number.isFinite(rawValue);

          return (
            <article
              key={card.id}
              className={`srams-eng-stat-card ${card.toneClass}`}
              data-testid={`eng-stat-card-${card.id}`}
            >
              <div className="srams-eng-stat-top">
                <span className="srams-eng-stat-title">{card.title}</span>
                <span className="srams-eng-stat-icon" aria-hidden="true">
                  <AdminUiIcon name={card.icon} size={19} />
                </span>
              </div>

              <div className="srams-eng-stat-value-row">
                <strong
                  className="srams-eng-stat-value"
                  aria-label={
                    hasNumericValue ? `${card.title}: ${rawValue}` : `${card.title}: Unavailable`
                  }
                >
                  {hasNumericValue ? rawValue : '—'}
                </strong>
                {!hasNumericValue && (
                  <span className="srams-eng-stat-empty-label">{card.emptyHint}</span>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
