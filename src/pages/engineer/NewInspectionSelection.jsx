import React from 'react';
import { AdminUiIcon } from '../../components/Icons.jsx';
import EngineerPortalShell from '../../components/engineer/portal/EngineerPortalShell.jsx';
import { useRouter } from '../../router.jsx';

export default function NewInspectionSelection() {
  const { navigate } = useRouter();

  return (
    <EngineerPortalShell
      activeItemId="new-inspection"
      title="New Inspection"
      subtitle="Choose whether to begin a scheduled department assignment or an independent field inspection."
    >
      <div className="srams-wiz-container" data-testid="new-inspection-selection-page">
        <div className="srams-insp-select-header">
          <button
            type="button"
            className="srams-insp-back-link"
            onClick={() => navigate('/engineer/dashboard')}
            data-testid="back-to-dashboard-btn"
          >
            <AdminUiIcon name="arrow-left" size={15} />
            <span>Back to Home</span>
          </button>
          <div className="srams-wiz-title-group">
            <h2>New Inspection</h2>
            <p>Select how you would like to initiate your road inspection.</p>
          </div>
        </div>

        <div className="srams-insp-mode-grid" data-testid="inspection-mode-options">
          {/* Option 1: Start Assigned Inspection */}
          <article
            className="portal-card srams-insp-mode-card is-assigned"
            data-testid="option-assigned-inspection"
          >
            <div className="srams-insp-mode-top">
              <div className="srams-insp-mode-icon is-teal" aria-hidden="true">
                <AdminUiIcon name="clipboard" size={24} />
              </div>
              <span className="srams-insp-mode-tag is-teal">Department Scheduled</span>
            </div>

            <div className="srams-insp-mode-body">
              <h3>Start Assigned Inspection</h3>
              <p>
                View and start inspections assigned to you by the Administration Department.
              </p>
              <ul className="srams-insp-mode-points">
                <li>Prefills Road ID, Road Name, and Location automatically</li>
                <li>Tracks assigned inspection deadline and completion status</li>
              </ul>
            </div>

            <div className="srams-insp-mode-footer">
              <button
                type="button"
                className="srams-insp-btn-primary srams-insp-mode-btn"
                onClick={() => navigate('/engineer/inspections/scheduled')}
                data-testid="view-assigned-inspections-btn"
              >
                <span>View Assigned Inspections</span>
                <AdminUiIcon name="arrow-right" size={16} />
              </button>
            </div>
          </article>

          {/* Option 2: Independent Inspection */}
          <article
            className="portal-card srams-insp-mode-card is-independent"
            data-testid="option-independent-inspection"
          >
            <div className="srams-insp-mode-top">
              <div className="srams-insp-mode-icon is-navy" aria-hidden="true">
                <AdminUiIcon name="road" size={24} />
              </div>
              <span className="srams-insp-mode-tag is-navy">Field Initiated</span>
            </div>

            <div className="srams-insp-mode-body">
              <h3>Independent Inspection</h3>
              <p>
                Conduct a road inspection independently without an existing scheduled assignment.
              </p>
              <ul className="srams-insp-mode-points">
                <li>Opens the full 8-step road inspection wizard directly</li>
                <li>Remains separate from administrative inspection schedules</li>
              </ul>
            </div>

            <div className="srams-insp-mode-footer">
              <button
                type="button"
                className="srams-insp-btn-secondary srams-insp-mode-btn"
                onClick={() => navigate('/engineer/inspections/form')}
                data-testid="start-independent-inspection-btn"
              >
                <span>Start Independent Inspection</span>
                <AdminUiIcon name="arrow-right" size={16} />
              </button>
            </div>
          </article>
        </div>
      </div>
    </EngineerPortalShell>
  );
}
