import React from 'react';
import RepairPriorityTable from './RepairPriorityTable.jsx';

export default function RepairPriorityPanel({
  records = [],
  onSelectRecord,
  isCollapsed = false,
  onToggleCollapse,
  authorizedJurisdiction = '',
}) {
  if (isCollapsed) {
    return null;
  }

  return (
    <section
      className="srams-workspace-card srams-priority-panel"
      aria-labelledby="repair-priority-heading"
    >
      <div className="srams-workspace-header">
        <div className="srams-workspace-header-left">
          <h2 id="repair-priority-heading" className="srams-workspace-title">
            Repair Priority
          </h2>
          {authorizedJurisdiction && (
            <span className="srams-priority-scope-note">{authorizedJurisdiction}</span>
          )}
        </div>
        {typeof onToggleCollapse === 'function' && (
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={onToggleCollapse}
            aria-label="Hide repair priority panel"
            data-testid="collapse-priority-panel-btn"
          >
            Hide
          </button>
        )}
      </div>

      <RepairPriorityTable records={records} onSelectRecord={onSelectRecord} />
    </section>
  );
}
