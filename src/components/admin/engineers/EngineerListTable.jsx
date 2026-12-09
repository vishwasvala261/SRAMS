import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export function formatDisplayDate(isoDate) {
  if (!isoDate || typeof isoDate !== 'string') {
    return '—';
  }
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate);
  if (!match) {
    return isoDate;
  }
  const [, year, month, day] = match;
  const dateObj = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day)));
  if (Number.isNaN(dateObj.getTime())) {
    return isoDate;
  }
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC'
  }).format(dateObj);
}

export default function EngineerListTable({
  engineers = [],
  isLoading = false,
  loadError = '',
  isPrimaryAdmin = false,
  onRetry,
  onAddEngineer
}) {
  return (
    <section
      className="srams-workspace-card srams-eng-list-card"
      aria-labelledby="registered-engineers-heading"
    >
      <div className="srams-workspace-header srams-eng-list-header">
        <div className="srams-eng-list-title-group">
          <h2 id="registered-engineers-heading" className="srams-workspace-title">
            Registered Civil Engineers
          </h2>
          {!isLoading && !loadError && (
            <span className="srams-eng-count-pill" data-testid="engineer-count-pill">
              {engineers.length} {engineers.length === 1 ? 'Engineer' : 'Engineers'}
            </span>
          )}
        </div>
      </div>

      {isLoading ? (
        <div className="srams-eng-state-box" role="status" aria-live="polite">
          <span className="inline-spinner" aria-hidden="true" />
          <span>Loading department engineers...</span>
        </div>
      ) : loadError ? (
        <div className="srams-eng-state-box srams-eng-error-state" role="alert">
          <div className="srams-map-empty-icon">
            <AdminUiIcon name="alert" size={22} />
          </div>
          <p className="srams-map-empty-title">Unable to Load Engineers</p>
          <p className="srams-map-empty-desc">{loadError}</p>
          {onRetry && (
            <button type="button" className="btn btn-outline btn-sm mt-3" onClick={onRetry}>
              Retry
            </button>
          )}
        </div>
      ) : engineers.length === 0 ? (
        <div className="srams-eng-empty-state" data-testid="engineers-empty-state">
          <div className="srams-map-empty-icon">
            <AdminUiIcon name="engineers" size={22} />
          </div>
          <h3 className="srams-map-empty-title">No Civil Engineers Registered</h3>
          <p className="srams-map-empty-desc">
            {isPrimaryAdmin
              ? 'No Civil Engineers have been added to your department yet. Add a Civil Engineer to generate their official Engineer ID and credentials.'
              : 'No Civil Engineers are currently registered under your department.'}
          </p>
          {isPrimaryAdmin && onAddEngineer && (
            <button
              type="button"
              className="btn btn-teal btn-sm mt-3"
              onClick={onAddEngineer}
              data-testid="empty-state-add-engineer-btn"
            >
              <span>+ Add New Civil Engineer</span>
            </button>
          )}
        </div>
      ) : (
        <div className="table-responsive srams-eng-table-wrap">
          <table
            className="srams-eng-table"
            aria-label="Registered Civil Engineers"
            data-testid="engineers-table"
          >
            <thead>
              <tr>
                <th scope="col">Engineer Name</th>
                <th scope="col">Engineer ID</th>
                <th scope="col">Qualification</th>
                <th scope="col">Joining Date</th>
                <th scope="col">Mobile Number</th>
                <th scope="col">Email Address</th>
              </tr>
            </thead>
            <tbody>
              {engineers.map((eng) => (
                <tr key={eng.engineer_id}>
                  <td className="srams-eng-name-cell">
                    <strong>{eng.full_name}</strong>
                  </td>
                  <td>
                    <span className="reg-id-value srams-eng-id-chip">{eng.engineer_id}</span>
                  </td>
                  <td>{eng.qualification}</td>
                  <td className="srams-eng-nowrap">{formatDisplayDate(eng.joining_date)}</td>
                  <td className="srams-eng-nowrap">{eng.mobile_number}</td>
                  <td className="srams-eng-email-cell">{eng.email}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
