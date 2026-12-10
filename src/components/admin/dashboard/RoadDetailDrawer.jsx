import React, { useEffect } from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

const CONDITION_LABELS = {
  green: 'Good',
  yellow: 'Fair',
  red: 'Poor',
  grey: 'Unassessed',
};

export default function RoadDetailDrawer({
  isOpen = false,
  onClose,
  title = 'Road Details',
  detail = null,
  reports = [],
  onScheduleInspection,
  children,
}) {
  useEffect(() => {
    if (!isOpen) return undefined;

    const handleKeyDown = (event) => {
      if (event.key === 'Escape' && onClose) {
        onClose();
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  const props = detail?.segment?.properties || null;
  const conditionKey = String(props?.condition || 'grey').toLowerCase();
  const conditionLabel = CONDITION_LABELS[conditionKey] || 'Unassessed';
  const priorityLabel = String(props?.maintenance_priority || 'unassessed').toUpperCase();
  const assessmentAvailable = Boolean(detail?.assessment_available ?? props?.assessment_available);
  const jurisdictionActive = Boolean(detail?.jurisdiction_active ?? props?.jurisdiction_active);
  const maintActions = Array.isArray(detail?.maintenance_actions) ? detail.maintenance_actions : [];
  const locationTrail = [
    props?.municipality_name,
    props?.subdistrict_name,
    props?.district_name,
    props?.state_name,
  ]
    .filter(Boolean)
    .join(', ');

  return (
    <div
      className={`srams-detail-drawer-layer ${isOpen ? 'is-open' : ''}`}
      aria-hidden={!isOpen}
      data-testid="road-detail-drawer-slot"
    >
      {isOpen && (
        <div
          className="srams-detail-drawer-backdrop"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <aside
        className={`srams-detail-drawer ${isOpen ? 'is-open' : ''}`}
        role="dialog"
        aria-modal={isOpen ? 'true' : undefined}
        aria-label={title}
      >
        <div className="srams-detail-drawer-header">
          <h2 className="srams-detail-drawer-title">{props?.road_name || title}</h2>
          <button
            type="button"
            className="srams-detail-drawer-close"
            onClick={onClose}
            tabIndex={isOpen ? 0 : -1}
            aria-label="Close road details drawer"
            data-testid="road-detail-drawer-close"
          >
            <AdminUiIcon name="close" size={18} />
          </button>
        </div>

        <div className="srams-detail-drawer-body">
          {children ? (
            children
          ) : props ? (
            <div className="srams-drawer-road-detail">
              <div className="srams-drawer-badges">
                <span className={`srams-cond-chip is-${conditionLabel.toLowerCase()}`}>
                  Condition: {conditionLabel}
                </span>
                <span className="srams-cond-chip is-total">Priority: {priorityLabel}</span>
                <span className="srams-cond-chip">
                  {jurisdictionActive ? 'Active SRAMS Jurisdiction' : 'OSM Baseline Only'}
                </span>
              </div>

              <dl className="srams-drawer-dl">
                <div>
                  <dt>Segment ID</dt>
                  <dd className="reg-id-value">{props.segment_id}</dd>
                </div>
                <div>
                  <dt>Primary OSM Way ID</dt>
                  <dd>{props.primary_osm_way_id}</dd>
                </div>
                {props.road_ref && (
                  <div>
                    <dt>Highway Reference</dt>
                    <dd>{props.road_ref}</dd>
                  </div>
                )}
                <div>
                  <dt>Highway Class</dt>
                  <dd>{props.highway || 'road'}</dd>
                </div>
                <div>
                  <dt>Administrative Location</dt>
                  <dd>{locationTrail || 'India GIS Record'}</dd>
                </div>
                <div>
                  <dt>Assessment Status</dt>
                  <dd>{assessmentAvailable ? props.assessment_status : 'Unassessed (no field inspection recorded)'}</dd>
                </div>
                <div>
                  <dt>Segment Length</dt>
                  <dd>{Number(props.segment_length_m || 0).toFixed(1)} m</dd>
                </div>
                {props.surface && (
                  <div>
                    <dt>Surface</dt>
                    <dd>{props.surface}</dd>
                  </div>
                )}
                <div>
                  <dt>Citizen Reports</dt>
                  <dd>{reports.length || Number(props.report_count || 0)}</dd>
                </div>
              </dl>

              {typeof onScheduleInspection === 'function' && (
                <div className="srams-drawer-actions">
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => onScheduleInspection(props)}
                  >
                    Schedule Field Inspection
                  </button>
                </div>
              )}

              <div className="srams-drawer-history">
                <h3>Maintenance &amp; Inspection History ({maintActions.length})</h3>
                {maintActions.length === 0 ? (
                  <p className="srams-drawer-empty-note">
                    No maintenance actions or field verifications recorded for this segment yet.
                  </p>
                ) : (
                  <ul className="srams-drawer-history-list">
                    {maintActions.map((act) => (
                      <li key={act.action_id}>
                        <strong>{String(act.work_status || '').replace('_', ' ').toUpperCase()}</strong>{' '}
                        <span>
                          &bull; {act.actor_role} ({act.actor_id})
                        </span>
                        {act.scheduled_date && <span> &bull; Scheduled: {act.scheduled_date}</span>}
                        {act.inspection_notes && <p>{act.inspection_notes}</p>}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          ) : (
            <div className="srams-detail-drawer-empty">
              <p>Select a road segment on the GIS map or repair queue to inspect real segment metadata and maintenance history.</p>
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
