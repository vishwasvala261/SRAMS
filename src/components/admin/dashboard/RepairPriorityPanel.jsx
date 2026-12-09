import React from 'react';
import RepairPriorityTable from './RepairPriorityTable.jsx';

export default function RepairPriorityPanel({ records = [], onSelectRecord }) {
  return (
    <section
      className="srams-workspace-card srams-priority-panel"
      aria-labelledby="repair-priority-heading"
    >
      <div className="srams-workspace-header">
        <h2 id="repair-priority-heading" className="srams-workspace-title">
          Repair Priority
        </h2>
      </div>

      <RepairPriorityTable records={records} onSelectRecord={onSelectRecord} />
    </section>
  );
}
