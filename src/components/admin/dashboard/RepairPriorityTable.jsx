import React from 'react';
import {
  getPriorityCssVariables,
  resolvePriorityClassification
} from './priorityConfig.js';

export function PriorityBadge({ priority }) {
  const classification = resolvePriorityClassification(priority);

  if (!classification) {
    if (!priority) return null;
    return <span className="srams-priority-badge is-neutral">{priority}</span>;
  }

  return (
    <span
      className={`srams-priority-badge priority-${classification.key}`}
      style={getPriorityCssVariables(classification)}
      data-testid={`priority-badge-${classification.key}`}
      data-priority={classification.key}
    >
      {classification.priority}
    </span>
  );
}

export default function RepairPriorityTable({ records = [], onSelectRecord }) {
  const isInteractive = typeof onSelectRecord === 'function';

  return (
    <div className="srams-priority-table-scroll" data-testid="repair-priority-scroll">
      <table className="srams-priority-table" aria-label="Repair Priority">
        <thead>
          <tr>
            <th scope="col" className="col-road-name">
              Road Name
            </th>
            <th scope="col" className="col-road-priority">
              Priority
            </th>
            <th scope="col" className="col-road-condition">
              Condition
            </th>
          </tr>
        </thead>
        <tbody>
          {records.length > 0 ? (
            records.map((record) => (
              <tr
                key={record.id || record.roadName}
                className={isInteractive ? 'is-selectable' : undefined}
                onClick={isInteractive ? () => onSelectRecord(record) : undefined}
              >
                <td className="col-road-name">{record.roadName}</td>
                <td className="col-road-priority">
                  <PriorityBadge priority={record.priority} />
                </td>
                <td className="col-road-condition">{record.condition}</td>
              </tr>
            ))
          ) : (
            <tr className="srams-priority-empty-row">
              <td colSpan={3}>
                <div className="srams-priority-empty-state">
                  <p className="srams-priority-empty-title">No priority records available</p>
                  <p className="srams-priority-empty-desc">
                    Road repair priority entries will be listed here once road assessments are
                    recorded.
                  </p>
                </div>
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
