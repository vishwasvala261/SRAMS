import React, { useState } from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function InspectionSubmissionSuccess({
  inspection,
  onViewInspection,
  onViewMyInspections,
  onReturnPortal,
  onStartNewInspection
}) {
  const [copied, setCopied] = useState(false);

  if (!inspection) return null;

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
    <div
      className="srams-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="insp-success-heading"
      data-testid="inspection-submission-success"
    >
      <div className="srams-modal-panel srams-insp-success-modal">
        <div className="srams-insp-success-icon" aria-hidden="true">
          <AdminUiIcon name="check" size={26} />
        </div>

        <h2 id="insp-success-heading">Inspection Submitted Successfully</h2>
        <p className="srams-insp-success-subtitle">
          Your road inspection report and {inspection.photo_count || 0} photographs have been saved
          and recorded under {inspection.department_name || 'your department'}.
        </p>

        <div className="srams-insp-success-id-box">
          <div>
            <span className="srams-insp-success-id-label">Inspection ID</span>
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
            <dt>Road ID</dt>
            <dd className="srams-wiz-mono" data-testid="submitted-road-id">
              {inspection.road_id || '—'}
            </dd>
          </div>
          <div>
            <dt>Inspection Date</dt>
            <dd data-testid="submitted-inspection-date">{inspection.inspection_date || '—'}</dd>
          </div>
          <div>
            <dt>Submitted By</dt>
            <dd data-testid="submitted-engineer-name">{inspection.engineer_name || '—'}</dd>
          </div>
          <div>
            <dt>Status</dt>
            <dd>
              <span className="srams-insp-status-pill is-submitted">Submitted</span>
            </dd>
          </div>
        </dl>

        <div className="srams-insp-success-actions">
          {onViewInspection && (
            <button
              type="button"
              className="srams-insp-btn-primary"
              onClick={onViewInspection}
              data-testid="view-inspection-detail-btn"
            >
              <AdminUiIcon name="eye" size={16} />
              <span>View Inspection</span>
            </button>
          )}
          <button
            type="button"
            className="srams-insp-btn-secondary"
            onClick={onViewMyInspections}
            data-testid="view-my-inspections-btn"
          >
            Back to Inspections
          </button>
        </div>

        {(onStartNewInspection || onReturnPortal) && (
          <div className="srams-insp-success-links">
            {onStartNewInspection && (
              <button
                type="button"
                className="srams-insp-success-text-link"
                onClick={onStartNewInspection}
                data-testid="start-another-inspection-btn"
              >
                Start New Inspection
              </button>
            )}
            {onReturnPortal && (
              <button
                type="button"
                className="srams-insp-success-text-link"
                onClick={onReturnPortal}
                data-testid="return-engineer-portal-btn"
              >
                Return to Dashboard
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
