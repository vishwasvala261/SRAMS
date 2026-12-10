import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function DepartmentInfo({ user, isCollapsed = false }) {
  if (!user) {
    return null;
  }

  const cityOrDistrict = user.city || user.district || '';
  const locationText = [cityOrDistrict, user.state].filter(Boolean).join(', ');
  const summaryTitle = [user.department_name, user.department_id, locationText]
    .filter(Boolean)
    .join(' • ');

  if (isCollapsed) {
    return (
      <div
        className="srams-dept-info is-collapsed"
        title={summaryTitle}
        aria-label={`Department: ${summaryTitle}`}
      >
        <div className="srams-dept-collapsed-badge">
          <AdminUiIcon name="department" size={18} />
        </div>
      </div>
    );
  }

  return (
    <section className="srams-dept-info" aria-label="Authenticated Department Information">
      <div className="srams-dept-header">
        <span className="srams-dept-icon" aria-hidden="true">
          <AdminUiIcon name="department" size={16} />
        </span>
        <span className="srams-dept-kicker">Department Workspace</span>
      </div>
      <p className="srams-dept-name" title={user.department_name}>
        {user.department_name}
      </p>
      <div className="srams-dept-meta">
        <span className="srams-dept-id" data-testid="sidebar-department-id">
          {user.department_id}
        </span>
        {locationText && (
          <span className="srams-dept-location" data-testid="sidebar-department-location">
            {locationText}
          </span>
        )}
      </div>
    </section>
  );
}
