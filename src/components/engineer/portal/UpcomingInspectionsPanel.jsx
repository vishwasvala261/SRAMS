import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function UpcomingInspectionsPanel({
  inspections = [],
  startingId = '',
  onStartInspection,
  onViewAll
}) {
  return (
    <section
      className="srams-workspace-card srams-eng-panel-card"
      aria-labelledby="upcoming-inspections-heading"
      data-testid="upcoming-inspections-panel"
    >
      <div className="srams-workspace-header">
        <h2 id="upcoming-inspections-heading" className="srams-workspace-title">
          Upcoming &amp; Pending Inspections
        </h2>
        <button
          type="button"
          className="srams-eng-panel-link"
          onClick={onViewAll}
          data-testid="upcoming-inspections-view-all"
        >
          <span>View All</span>
          <AdminUiIcon name="arrow-right" size={15} />
        </button>
      </div>

      {inspections.length > 0 ? (
        <div className="table-responsive srams-eng-table-wrap">
          <table className="srams-eng-table" aria-label="Upcoming and Pending Inspections">
            <thead>
              <tr>
                <th scope="col">Road ID</th>
                <th scope="col">Road Name</th>
                <th scope="col">Location</th>
                <th scope="col">Inspection Deadline</th>
                <th scope="col">Inspection Status</th>
                <th scope="col">Deadline Status</th>
                <th scope="col">Action</th>
              </tr>
            </thead>
            <tbody>
              {inspections.map((item) => {
                const isStarting = startingId === item.assignment_id;
                const dlClass =
                  item.deadline_status === 'Missed'
                    ? 'is-missed'
                    : item.deadline_status === 'On Time'
                    ? 'is-ontime'
                    : 'is-upcoming';
                return (
                  <tr
                    key={item.assignment_id}
                    data-testid={`upcoming-assignment-${item.assignment_id}`}
                  >
                    <td className="srams-eng-nowrap">
                      <strong className="srams-wiz-mono">{item.road_id}</strong>
                      <div className="srams-asgn-subcell">{item.assignment_id}</div>
                    </td>
                    <td className="srams-eng-name-cell">
                      <strong>{item.road_name}</strong>
                    </td>
                    <td>{item.location}</td>
                    <td className="srams-eng-nowrap">{item.deadline_display}</td>
                    <td>
                      <span
                        className={`srams-asgn-status-pill ${
                          item.status === 'Completed' ? 'is-completed' : 'is-pending'
                        }`}
                      >
                        {item.status}
                      </span>
                    </td>
                    <td>
                      <span className={`srams-asgn-deadline-pill ${dlClass}`}>
                        {item.deadline_status}
                      </span>
                    </td>
                    <td className="srams-eng-nowrap">
                      <button
                        type="button"
                        className="btn btn-teal btn-sm"
                        disabled={isStarting || item.status !== 'Pending'}
                        onClick={() => onStartInspection && onStartInspection(item)}
                        data-testid={`start-inspection-btn-${item.assignment_id}`}
                      >
                        {isStarting
                          ? 'Starting...'
                          : item.active_draft_id
                          ? 'Resume Inspection'
                          : 'Start Inspection'}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="srams-eng-panel-empty" data-testid="upcoming-inspections-empty">
          <div className="srams-map-empty-icon" aria-hidden="true">
            <AdminUiIcon name="clipboard" size={22} />
          </div>
          <p className="srams-map-empty-title">No upcoming or pending inspections</p>
          <p className="srams-map-empty-desc">
            Scheduled road inspections assigned by your department will appear here.
          </p>
        </div>
      )}
    </section>
  );
}
