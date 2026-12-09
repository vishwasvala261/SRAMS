import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function RecentActivityPanel({ activities = [] }) {
  return (
    <section
      className="srams-workspace-card srams-eng-panel-card"
      aria-labelledby="recent-activity-heading"
      data-testid="recent-activity-panel"
    >
      <div className="srams-workspace-header">
        <h2 id="recent-activity-heading" className="srams-workspace-title">
          Recent Activity
        </h2>
      </div>

      {activities.length > 0 ? (
        <ul className="srams-eng-activity-list">
          {activities.map((entry) => (
            <li key={entry.id} className="srams-eng-activity-item">
              <span className="srams-eng-activity-dot" aria-hidden="true" />
              <div className="srams-eng-activity-body">
                <strong>{entry.title}</strong>
                {entry.description && <p>{entry.description}</p>}
                {entry.timestamp && <span>{entry.timestamp}</span>}
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <div className="srams-eng-panel-empty" data-testid="recent-activity-empty">
          <div className="srams-map-empty-icon" aria-hidden="true">
            <AdminUiIcon name="activity" size={22} />
          </div>
          <p className="srams-map-empty-title">No recent activity</p>
          <p className="srams-map-empty-desc">
            Inspection milestones, submitted reports, and maintenance updates will be listed here.
          </p>
        </div>
      )}
    </section>
  );
}
