import React, { useState } from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function InspectionSubmissionSuccess({
  inspection,
  onReturnPortal,
  onViewMyInspections,
  onStartNewInspection
}) {
  const [copied, setCopied] = useState(false);

  const handleCopyId = async () => {
    if (!inspection?.inspection_id) return;
    try {
      await navigator.clipboard.writeText(inspection.inspection_id);
      setCopied(true);
      globalThis.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  return (
    <section
      className="portal-card srams-insp-success-card"
      aria-labelledby="insp-success-heading"
      data-testid="inspection-submission-success"
    >
      <div className="srams-insp-success-icon" aria-hidden="true">
        <AdminUiIcon name="check" size={28} />
      </div>

      <span className="srams-insp-success-badge">Submitted</span>
      <h2 id="insp-success-heading">Inspection Submitted Successfully</h2>
      <p className="srams-insp-success-subtitle">
        Your road inspection record and photographic evidence have been securely saved under your department.
      </p>

      <div className="srams-insp-success-id-box">
        <div>
          <span className="srams-insp-success-id-label">Generated Inspection ID</span>
          <strong className="srams-insp-success-id-val" data-testid="submitted-inspection-id">
            {inspection.inspection_id}
          </strong>
        </div>
        <button
          type="button"
          className="srams-insp-copy-btn"
          onClick={handleCopyId}
          data-testid="copy-inspection-id-btn"
        >
          <AdminUiIcon name={copied ? 'check' : 'copy'} size={15} />
          <span>{copied ? 'Copied' : 'Copy ID'}</span>
        </button>
      </div>

      <dl className="srams-insp-success-details">
        <div>
          <dt>Engineer Name</dt>
          <dd data-testid="submitted-engineer-name">{inspection.engineer_name}</dd>
        </div>
        <div>
          <dt>Road ID</dt>
          <dd data-testid="submitted-road-id">{inspection.road_id}</dd>
        </div>
        <div>
          <dt>Inspection Date</dt>
          <dd data-testid="submitted-inspection-date">{inspection.inspection_date}</dd>
        </div>
        <div>
          <dt>Submission Status</dt>
          <dd>
            <span className="srams-insp-status-pill is-submitted">Submitted</span>
          </dd>
        </div>
      </dl>

      <div className="srams-insp-success-actions">
        <button
          type="button"
          className="srams-insp-btn-primary"
          onClick={onReturnPortal}
          data-testid="return-engineer-portal-btn"
        >
          Return to Dashboard
        </button>
        <button
          type="button"
          className="srams-insp-btn-secondary"
          onClick={onViewMyInspections}
          data-testid="view-my-inspections-btn"
        >
          View My Inspections
        </button>
        <button
          type="button"
          className="srams-insp-btn-ghost"
          onClick={onStartNewInspection}
          data-testid="start-another-inspection-btn"
        >
          Start New Inspection
        </button>
      </div>
    </section>
  );
}
