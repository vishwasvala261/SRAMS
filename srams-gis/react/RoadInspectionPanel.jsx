import React, { useEffect, useState } from 'react';
import RoadAssessmentHistory from './RoadAssessmentHistory.jsx';
import ReportHistoryPanel from './ReportHistoryPanel.jsx';
import {
  MAINTENANCE_PRIORITIES,
  MAX_IMAGE_UPLOAD_BYTES,
  WORK_STATUSES,
  WORK_STATUS_META,
} from '../core/constants.ts';
import { createGisClient } from '../core/gisClient.ts';

const fallbackClient = createGisClient();
const ALLOWED_MIME_TYPES = new Set(['image/jpeg', 'image/jpg', 'image/png', 'image/webp']);

export default function RoadInspectionPanel({
  detail,
  reports = [],
  loading = false,
  error = '',
  viewportInCoverage = false,
  authPrincipal = null,
  assignedEngineers = [],
  gisClient = null,
  onSegmentUpdated = null,
  onClose,
}) {
  const props = detail?.segment?.properties;
  const isEngineer = authPrincipal?.role_type === 'civil_engineer';
  const isStaff = isEngineer || Boolean(authPrincipal?.department_id);

  const [inspCondition, setInspCondition] = useState('yellow');
  const [inspPriority, setInspPriority] = useState('medium');
  const [workStatus, setWorkStatus] = useState('scheduled');
  const [assignedEngineerCode, setAssignedEngineerCode] = useState('');
  const [scheduledDate, setScheduledDate] = useState('');
  const [notes, setNotes] = useState('');
  const [evidenceFile, setEvidenceFile] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState('');
  const [actionSuccess, setActionSuccess] = useState('');

  useEffect(() => {
    if (!props) return;
    setInspCondition(
      props.condition === 'green' || props.condition === 'yellow' || props.condition === 'red'
        ? props.condition
        : 'yellow'
    );
    setInspPriority(props.maintenance_priority || 'medium');
    setWorkStatus('scheduled');
    setAssignedEngineerCode('');
    setScheduledDate('');
    setNotes('');
    setEvidenceFile(null);
    setActionError('');
    setActionSuccess('');
  }, [props?.segment_id]);

  if (!detail && !loading && !error) {
    return (
      <aside className="gis-inspection-panel is-empty">
        <h3>Road Segment Inspection</h3>
        <p className="gis-muted-note">
          {viewportInCoverage
            ? 'Click any local SRAMS road segment inside this activated jurisdiction, or use Search, to inspect physical condition, OSM provenance, maintenance priority, and report history.'
            : 'SRAMS road inspection is disabled outside activated municipalities. Pan/zoom India freely using external map tiles, or focus an activated jurisdiction to inspect SRAMS road intelligence.'}
        </p>
      </aside>
    );
  }

  const client = gisClient || fallbackClient;

  const handleEvidenceFileChange = (e) => {
    const file = e.target.files?.[0] || null;
    if (!file) {
      setEvidenceFile(null);
      return;
    }
    if (file.type && !ALLOWED_MIME_TYPES.has(file.type.toLowerCase())) {
      setActionError('Unsupported evidence image format. Use JPEG, PNG, or WEBP.');
      setEvidenceFile(null);
      return;
    }
    if (file.size > MAX_IMAGE_UPLOAD_BYTES) {
      setActionError(`Evidence image exceeds the ${Math.round(MAX_IMAGE_UPLOAD_BYTES / (1024 * 1024))} MB limit.`);
      setEvidenceFile(null);
      return;
    }
    setActionError('');
    setEvidenceFile(file);
  };

  const handleEngineerInspection = async (e) => {
    e.preventDefault();
    if (!props?.segment_id) return;
    setSubmitting(true);
    setActionError('');
    setActionSuccess('');
    try {
      const updated = await client.submitRoadInspection(props.segment_id, {
        condition: inspCondition,
        maintenancePriority: inspPriority,
        workStatus,
        scheduledDate: scheduledDate.trim(),
        inspectionNotes: notes.trim(),
        imageFile: evidenceFile,
      });
      setActionSuccess(
        `Verified condition set to ${updated.condition.toUpperCase()} (${updated.maintenance_priority} priority)${
          updated.action?.evidence_privacy_status
            ? ` · Evidence: ${updated.action.evidence_privacy_status}`
            : ''
        }.`
      );
      setNotes('');
      setEvidenceFile(null);
      if (typeof onSegmentUpdated === 'function') {
        onSegmentUpdated(props.segment_id);
      }
    } catch (err) {
      setActionError(err.message || 'Unable to log engineering inspection.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleMaintenanceSchedule = async (e) => {
    e.preventDefault();
    if (!props?.segment_id) return;
    setSubmitting(true);
    setActionError('');
    setActionSuccess('');
    try {
      const updated = await client.updateRoadMaintenance(props.segment_id, {
        workStatus,
        maintenancePriority: inspPriority,
        assignedEngineerCode: assignedEngineerCode.trim(),
        scheduledDate: scheduledDate.trim(),
        inspectionNotes: notes.trim(),
      });
      setActionSuccess(
        `Maintenance order updated to "${WORK_STATUS_META[workStatus]?.label || workStatus}" (${updated.maintenance_priority} priority)${
          updated.action?.assigned_engineer_code
            ? ` · Assigned: ${updated.action.assigned_engineer_code}`
            : ''
        }.`
      );
      setNotes('');
      if (typeof onSegmentUpdated === 'function') {
        onSegmentUpdated(props.segment_id);
      }
    } catch (err) {
      setActionError(err.message || 'Unable to update maintenance schedule.');
    } finally {
      setSubmitting(false);
    }
  };

  const maintenanceActions = detail?.maintenance_actions || [];
  const jurisdictionActive =
    detail?.jurisdiction_active !== undefined
      ? Boolean(detail.jurisdiction_active)
      : props?.jurisdiction_active !== undefined
      ? Boolean(props.jurisdiction_active)
      : Boolean(props?.srams_intelligence_available);
  const assessmentAvailable =
    detail?.assessment_available !== undefined
      ? Boolean(detail.assessment_available)
      : Boolean((detail?.assessments || []).length > 0 || (props?.assessment_status && props.assessment_status !== 'unverified'));

  return (
    <aside className="gis-inspection-panel" aria-live="polite">
      <div className="gis-inspect-header">
        <div>
          <span className="gis-eyebrow">Segment Inspection</span>
          <h3>{props?.road_name || props?.road_ref || 'Unnamed Road Segment'}</h3>
        </div>
        <button type="button" className="gis-btn gis-btn-outline gis-btn-sm" onClick={onClose}>
          Close
        </button>
      </div>

      {loading && <p className="gis-muted-note">Loading segment details...</p>}
      {error && <p className="gis-field-error">{error}</p>}

      {props && (
        <>
          <div className="gis-inspect-badges">
            <span className={`cond-badge cond-${props.condition}`}>
              {assessmentAvailable ? `Condition: ${props.condition.toUpperCase()}` : 'Condition: UNASSESSED'}
            </span>
            <span className={`gis-badge-pill ${jurisdictionActive ? 'gis-badge-active' : 'gis-badge-inactive'}`}>
              {jurisdictionActive ? 'Active SRAMS Jurisdiction' : 'Inactive Jurisdiction (Geographic Only)'}
            </span>
            <span className="gis-pill">Priority: {props.maintenance_priority}</span>
          </div>

          <dl className="gis-inspect-dl">
            {(props.road_code || props.parent_road_name) && (
              <div>
                <dt>Parent Road</dt>
                <dd>
                  {props.parent_road_name || 'Unnamed Road'}
                  {props.road_code ? ` (${props.road_code})` : ''}
                </dd>
              </div>
            )}
            {(props.alt_name || props.official_name) && (
              <div>
                <dt>Alternate / Official Name</dt>
                <dd>{props.alt_name || props.official_name}</dd>
              </div>
            )}
            {props.name_mr && (
              <div>
                <dt>Marathi Name (OSM)</dt>
                <dd>{props.name_mr}</dd>
              </div>
            )}
            {(props.road_ref || props.ref_old || props.int_ref) && (
              <div>
                <dt>Highway Reference</dt>
                <dd>
                  {[props.road_ref, props.ref_old ? `old: ${props.ref_old}` : '', props.int_ref]
                    .filter(Boolean)
                    .join(' · ')}
                </dd>
              </div>
            )}
            <div>
              <dt>Segment UUID</dt>
              <dd>{props.segment_id}</dd>
            </div>
            <div>
              <dt>OSM Way ID</dt>
              <dd>{props.primary_osm_way_id}</dd>
            </div>
            <div>
              <dt>Highway Class</dt>
              <dd>{props.highway}</dd>
            </div>
            <div>
              <dt>Segment Length</dt>
              <dd>{props.segment_length_m} m</dd>
            </div>
            <div>
              <dt>Municipality / Jurisdiction</dt>
              <dd>{props.municipality_name || 'Unactivated / Outside Municipality'}</dd>
            </div>
            <div>
              <dt>State / District</dt>
              <dd>
                {props.state_name || 'Unassigned'} / {props.district_name || 'Unassigned'}
              </dd>
            </div>
            <div>
              <dt>Surface / Lanes</dt>
              <dd>
                {props.surface || 'Unknown'} / {props.lanes || 'N/A'}
              </dd>
            </div>
            <div>
              <dt>Assessment Status</dt>
              <dd>{assessmentAvailable ? props.assessment_status : 'unverified (no SRAMS assessment)'}</dd>
            </div>
            <div>
              <dt>Reports Matched</dt>
              <dd>{props.report_count}</dd>
            </div>
          </dl>

          {detail?.rhi && (
            <div className="gis-subpanel">
              <div className="hit-top">
                <h4>Road Health Index ({detail.rhi.algorithm_version || 'srams-rhi-v2'})</h4>
                <span className="gis-pill">
                  {detail.rhi.rhi_score != null
                    ? `RHI ${detail.rhi.rhi_score}/100 (Grade ${detail.rhi.rhi_grade})`
                    : 'Unassessed'}
                </span>
              </div>
              <div className="hit-meta" style={{ marginBottom: '0.35rem' }}>
                <span>
                  Source:{' '}
                  {detail.rhi.verified_by_engineer
                    ? 'Engineer-Verified Inspection'
                    : detail.rhi.ai_detection_count > 0
                    ? 'AI Detection (Unverified by Engineer)'
                    : 'Citizen Report / Unverified'}
                </span>
                {detail.rhi.priority_score != null && (
                  <span>Priority Score (RPS): {detail.rhi.priority_score}/100</span>
                )}
              </div>
              {detail.rhi.rps_breakdown && (
                <div className="hit-meta" style={{ marginBottom: '0.35rem', flexWrap: 'wrap', gap: '0.45rem' }}>
                  <span>
                    RPS = 0.53E ({detail.rhi.rps_breakdown.engineer_score_e}) + 0.27M ({detail.rhi.rps_breakdown.model_severity_m}) + 0.20U ({detail.rhi.rps_breakdown.public_report_score_u})
                  </span>
                </div>
              )}
              {detail.rhi.ai_aggregation && detail.rhi.ai_aggregation.deduplicated_detection_count > 0 && (
                <div className="gis-history-item" style={{ marginBottom: '0.45rem' }}>
                  <div className="hit-top">
                    <strong>Consolidated AI Road-Segment Assessment</strong>
                    <span>Max Severity: {detail.rhi.ai_aggregation.max_severity_score}/100</span>
                  </div>
                  <div className="hit-meta" style={{ flexWrap: 'wrap', gap: '0.35rem' }}>
                    <span>Avg (supp.): {detail.rhi.ai_aggregation.avg_severity_score}/100</span>
                    <span>
                      Detections: {detail.rhi.ai_aggregation.deduplicated_detection_count ?? 0} unique /{' '}
                      {detail.rhi.ai_aggregation.raw_detection_count ?? 0} raw (
                      {detail.rhi.ai_aggregation.deduplication_applied
                        ? 'deduplication applied'
                        : 'no overlap merged'}
                      )
                    </span>
                    <span>
                      Severity Counts — Immediate: {detail.rhi.ai_aggregation.severity_counts?.Immediate || 0}, High:{' '}
                      {detail.rhi.ai_aggregation.severity_counts?.High || 0}, Medium:{' '}
                      {detail.rhi.ai_aggregation.severity_counts?.Medium || 0}, Low:{' '}
                      {detail.rhi.ai_aggregation.severity_counts?.Low || 0}
                    </span>
                    {detail.rhi.ai_aggregation.category_counts && (
                      <span>
                        Categories — Pothole: {detail.rhi.ai_aggregation.category_counts.pothole || 0}, Alligator:{' '}
                        {detail.rhi.ai_aggregation.category_counts.alligator_cracking || 0}, Lateral:{' '}
                        {detail.rhi.ai_aggregation.category_counts.lateral_cracking || 0}, Longitudinal:{' '}
                        {detail.rhi.ai_aggregation.category_counts.longitudinal_cracking || 0}
                      </span>
                    )}
                  </div>
                </div>
              )}
              {Array.isArray(detail.rhi.factors) && detail.rhi.factors.length > 0 && (
                <ul className="gis-history-list">
                  {detail.rhi.factors.map((f) => (
                    <li key={f.key} className="gis-history-item">
                      <div className="hit-top">
                        <strong>{f.label}</strong>
                        <span>
                          {f.impact >= 0 ? `+${f.impact}` : f.impact} ({Math.round(Number(f.weight || 0) * 100)}% wt)
                        </span>
                      </div>
                      <div className="hit-meta">
                        <span>Value: {String(f.raw_value)}</span>
                        <span>Status: {f.data_status}</span>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {!jurisdictionActive && (
            <div className="gis-subpanel">
              <p className="gis-muted-note">
                This road exists in the imported geographic database inside an inactive jurisdiction. Active SRAMS road assessment and maintenance workflows apply only to onboarded jurisdictions.
              </p>
            </div>
          )}

          {isStaff && jurisdictionActive && (
            <div className="gis-subpanel">
              <h4>
                {isEngineer
                  ? 'Civil Engineer Field Verification & Work Order'
                  : 'Administrator Maintenance Scheduling'}
              </h4>
              <p className="gis-muted-note" style={{ marginBottom: '0.55rem' }}>
                {isEngineer
                  ? `Authorized as Civil Engineer (${authPrincipal.engineer_code}) within ${authPrincipal.governing_body_name}.`
                  : `Authorized as Department Admin (${authPrincipal.administration_id}) — priority/work-order scheduling only (field condition verification requires a Civil Engineer).`}
              </p>

              <form
                className="gis-staff-action-form"
                onSubmit={isEngineer ? handleEngineerInspection : handleMaintenanceSchedule}
              >
                <div className="gis-two-col">
                  {isEngineer && (
                    <label className="gis-field-label">
                      <span>Verified Condition</span>
                      <select
                        className="gis-input"
                        value={inspCondition}
                        onChange={(e) => setInspCondition(e.target.value)}
                      >
                        <option value="green">GREEN (Good)</option>
                        <option value="yellow">YELLOW (Moderate Damage)</option>
                        <option value="red">RED (Severe Hazard)</option>
                      </select>
                    </label>
                  )}

                  <label className="gis-field-label">
                    <span>Maintenance Priority</span>
                    <select
                      className="gis-input"
                      value={inspPriority}
                      onChange={(e) => setInspPriority(e.target.value)}
                    >
                      {MAINTENANCE_PRIORITIES.map((p) => (
                        <option key={p} value={p}>
                          {p.toUpperCase()}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="gis-field-label">
                    <span>Work Order Status</span>
                    <select
                      className="gis-input"
                      value={workStatus}
                      onChange={(e) => setWorkStatus(e.target.value)}
                    >
                      {WORK_STATUSES.map((ws) => (
                        <option key={ws} value={ws}>
                          {WORK_STATUS_META[ws]?.label || ws}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>

                <div className="gis-two-col" style={{ marginTop: '0.45rem' }}>
                  <label className="gis-field-label">
                    <span>Target Scheduled Date</span>
                    <input
                      type="date"
                      className="gis-input"
                      value={scheduledDate}
                      onChange={(e) => setScheduledDate(e.target.value)}
                    />
                  </label>

                  {!isEngineer && (
                    <label className="gis-field-label">
                      <span>Assign Civil Engineer</span>
                      {Array.isArray(assignedEngineers) && assignedEngineers.length > 0 ? (
                        <select
                          className="gis-input"
                          value={assignedEngineerCode}
                          onChange={(e) => setAssignedEngineerCode(e.target.value)}
                        >
                          <option value="">Unassigned</option>
                          {assignedEngineers
                            .filter((eng) => String(eng.status || 'ACTIVE').toUpperCase() === 'ACTIVE')
                            .map((eng) => (
                              <option key={eng.engineer_id} value={eng.engineer_code}>
                                {eng.engineer_code} · {eng.full_name}
                              </option>
                            ))}
                        </select>
                      ) : (
                        <input
                          type="text"
                          className="gis-input"
                          placeholder="ENG-... (optional)"
                          value={assignedEngineerCode}
                          onChange={(e) => setAssignedEngineerCode(e.target.value)}
                        />
                      )}
                    </label>
                  )}

                  {isEngineer && (
                    <label className="gis-field-label">
                      <span>Field Evidence Photo (optional)</span>
                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        capture="environment"
                        className="gis-input"
                        onChange={handleEvidenceFileChange}
                      />
                    </label>
                  )}
                </div>

                <label className="gis-field-label" style={{ marginTop: '0.45rem' }}>
                  <span>Inspection / Maintenance Notes</span>
                  <textarea
                    rows={2}
                    className="gis-input"
                    placeholder="Field observation, patching scope, contractor note..."
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    maxLength={2000}
                  />
                </label>

                {actionError && <p className="gis-field-error">{actionError}</p>}
                {actionSuccess && <p className="gis-action-success">{actionSuccess}</p>}

                <button
                  type="submit"
                  className="gis-btn gis-btn-primary gis-btn-sm"
                  style={{ marginTop: '0.5rem' }}
                  disabled={submitting}
                >
                  {submitting
                    ? 'Saving...'
                    : isEngineer
                    ? 'Record Engineer Inspection'
                    : 'Update Maintenance Order'}
                </button>
              </form>
            </div>
          )}

          {maintenanceActions.length > 0 && (
            <div className="gis-subpanel">
              <h4>Maintenance &amp; Engineering Audit Log ({maintenanceActions.length})</h4>
              <ul className="gis-history-list">
                {maintenanceActions.map((act) => (
                  <li key={act.action_id} className="gis-history-item">
                    <div className="hit-top">
                      <strong>
                        {act.actor_role === 'civil_engineer' ? 'Civil Engineer' : 'Administrator'}{' '}
                        ({act.actor_id})
                      </strong>
                      <span
                        className="gis-work-pill"
                        style={{
                          backgroundColor: WORK_STATUS_META[act.work_status]?.color || '#64748b',
                        }}
                      >
                        {WORK_STATUS_META[act.work_status]?.label || act.work_status}
                      </span>
                    </div>
                    <div className="hit-meta">
                      <span>
                        Condition: {(act.previous_condition || '—').toUpperCase()} &rarr;{' '}
                        {act.new_condition.toUpperCase()}
                      </span>
                      <span>
                        Priority: {act.previous_priority || '—'} &rarr; {act.new_priority}
                      </span>
                      {act.assigned_engineer_code && <span>Assigned: {act.assigned_engineer_code}</span>}
                      {act.scheduled_date && <span>Scheduled: {act.scheduled_date}</span>}
                      {act.evidence_privacy_status && act.evidence_privacy_status !== 'not_supplied' && (
                        <span>Evidence privacy: {act.evidence_privacy_status}</span>
                      )}
                      {act.created_at && <span>{new Date(act.created_at).toLocaleString()}</span>}
                    </div>
                    {act.inspection_notes && (
                      <p className="gis-muted-note" style={{ marginTop: '0.25rem' }}>
                        {act.inspection_notes}
                      </p>
                    )}
                    {act.evidence_redacted_key && (
                      <img
                        src={client.getMaintenanceEvidenceUrl(act.action_id)}
                        alt={`Sanitized inspection evidence for ${act.action_id.slice(0, 8)}`}
                        className="gis-report-thumb"
                        loading="lazy"
                      />
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {(assessmentAvailable || (detail.assessments || []).length > 0 || (isStaff && jurisdictionActive)) && (
            <RoadAssessmentHistory assessments={detail.assessments || []} />
          )}
          <ReportHistoryPanel
            reports={reports}
            getPreviewUrl={(reportId) => client.getReportPreviewUrl(reportId)}
          />
        </>
      )}
    </aside>
  );
}
