import React from 'react';
import {
  CONDITION_META,
  HIGHWAY_FILTER_OPTIONS,
  MAINTENANCE_PRIORITY_OPTIONS,
} from '../core/constants.ts';

export default function RoadFilters({
  conditionFilter = '',
  highwayFilter = '',
  priorityFilter = '',
  onChangeCondition,
  onChangeHighway,
  onChangePriority = null,
}) {
  return (
    <div className="gis-card">
      <h3 className="gis-card-title">Layer &amp; Condition Filters</h3>

      <div className="gis-filter-stack">
        <label className="gis-field-label">
          <span>Road Classification</span>
          <select
            className="gis-input"
            value={highwayFilter}
            onChange={(e) => onChangeHighway(e.target.value)}
          >
            {HIGHWAY_FILTER_OPTIONS.map((opt) => (
              <option key={opt.value || 'all'} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </label>

        {typeof onChangePriority === 'function' && (
          <label className="gis-field-label">
            <span>Maintenance Priority</span>
            <select
              className="gis-input"
              aria-label="Maintenance Priority Filter"
              value={priorityFilter}
              onChange={(e) => onChangePriority(e.target.value)}
            >
              {MAINTENANCE_PRIORITY_OPTIONS.map((opt) => (
                <option key={opt.value || 'all-prio'} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </label>
        )}

        <div className="gis-field-label">
          <span>Road Condition</span>
          <div className="gis-cond-chips">
            <button
              type="button"
              className={`cond-chip ${conditionFilter === '' ? 'is-active' : ''}`}
              onClick={() => onChangeCondition('')}
            >
              All
            </button>
            {CONDITION_META.map((c) => (
              <button
                key={c.key}
                type="button"
                className={`cond-chip ${conditionFilter === c.key ? 'is-active' : ''}`}
                onClick={() => onChangeCondition(conditionFilter === c.key ? '' : c.key)}
              >
                <span className="cond-dot" style={{ backgroundColor: c.color }} />
                <span>{c.key.toUpperCase()}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
