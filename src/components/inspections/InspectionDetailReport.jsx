import React, { useCallback, useEffect, useState } from 'react';
import { AdminUiIcon } from '../Icons.jsx';
import {
  formatPhotoFileSize,
  getPriorityMeta
} from '../engineer/inspections/inspectionOptions.js';
import { formatIstTimestamp } from '../../utils/inspectionNavigation.js';

function PhotoGalleryItem({ photo, index, onOpen }) {
  const [status, setStatus] = useState('loading');

  return (
    <article className="srams-detail-photo-card" data-testid={`detail-photo-card-${index}`}>
      <button
        type="button"
        className={`srams-detail-photo-btn ${status === 'error' ? 'is-unavailable' : ''}`}
        disabled={status !== 'loaded'}
        onClick={() => status === 'loaded' && onOpen(index)}
        aria-label={`Open larger preview of photograph ${index + 1}: ${photo.original_filename}`}
        data-testid={`detail-photo-btn-${index}`}
      >
        <div className="srams-detail-photo-frame">
          {status === 'loading' && (
            <div className="srams-detail-photo-state" aria-live="polite">
              <span className="inline-spinner" aria-hidden="true" />
              <span>Loading photo...</span>
            </div>
          )}

          {status === 'error' ? (
            <div className="srams-detail-photo-state is-error" data-testid={`detail-photo-error-${index}`}>
              <AdminUiIcon name="alert" size={20} />
              <span>Photograph unavailable</span>
            </div>
          ) : (
            <img
              src={photo.url}
              alt={`Road inspection photograph ${index + 1}: ${photo.original_filename}`}
              className={`srams-detail-photo-img ${status === 'loaded' ? 'is-visible' : 'is-hidden'}`}
              loading="lazy"
              onLoad={() => setStatus('loaded')}
              onError={() => setStatus('error')}
            />
          )}

          <span className="srams-insp-photo-index">#{index + 1}</span>
          {status === 'loaded' && (
            <span className="srams-detail-photo-zoom-hint" aria-hidden="true">
              <AdminUiIcon name="eye" size={14} />
              <span>Preview</span>
            </span>
          )}
        </div>
      </button>

      <div className="srams-detail-photo-caption">
        <span className="srams-detail-photo-name" title={photo.original_filename}>
          {photo.original_filename}
        </span>
        <span className="srams-detail-photo-meta">
          {photo.width && photo.height ? `${photo.width} × ${photo.height} px • ` : ''}
          {formatPhotoFileSize(photo.file_size_bytes)}
        </span>
      </div>
    </article>
  );
}

function PhotoLightboxModal({ photos, activeIndex, onClose, onNavigate }) {
  const photo = photos[activeIndex];
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    setImgError(false);
  }, [activeIndex]);

  useEffect(() => {
    const handleKey = (event) => {
      if (event.key === 'Escape') onClose();
      if (event.key === 'ArrowLeft' && activeIndex > 0) onNavigate(activeIndex - 1);
      if (event.key === 'ArrowRight' && activeIndex < photos.length - 1) onNavigate(activeIndex + 1);
    };
    document.addEventListener('keydown', handleKey);
    return () => document.removeEventListener('keydown', handleKey);
  }, [activeIndex, photos.length, onClose, onNavigate]);

  if (!photo) return null;

  return (
    <div
      className="srams-modal-backdrop srams-lightbox-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="lightbox-photo-title"
      onClick={onClose}
      data-testid="inspection-photo-lightbox"
    >
      <div
        className="srams-modal-panel srams-lightbox-panel"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="srams-lightbox-head">
          <div>
            <span className="srams-insp-section-tag">
              Photograph {activeIndex + 1} of {photos.length}
            </span>
            <h3 id="lightbox-photo-title">{photo.original_filename}</h3>
          </div>
          <button
            type="button"
            className="srams-asgn-modal-close"
            onClick={onClose}
            aria-label="Close photograph preview"
            data-testid="lightbox-close-btn"
          >
            <AdminUiIcon name="close" size={18} />
          </button>
        </div>

        <div className="srams-lightbox-stage">
          {imgError ? (
            <div className="srams-detail-photo-state is-error">
              <AdminUiIcon name="alert" size={24} />
              <span>This photograph could not be loaded.</span>
            </div>
          ) : (
            <img
              src={photo.url}
              alt={`Full preview ${activeIndex + 1}: ${photo.original_filename}`}
              className="srams-lightbox-img"
              onError={() => setImgError(true)}
            />
          )}
        </div>

        <div className="srams-lightbox-foot">
          <div className="srams-lightbox-meta">
            {photo.width && photo.height ? `${photo.width} × ${photo.height} px • ` : ''}
            {formatPhotoFileSize(photo.file_size_bytes)}
            {photo.uploaded_at ? ` • Uploaded ${formatIstTimestamp(photo.uploaded_at)}` : ''}
          </div>
          <div className="srams-lightbox-nav">
            <button
              type="button"
              className="btn btn-outline btn-sm"
              disabled={activeIndex <= 0}
              onClick={() => onNavigate(activeIndex - 1)}
              data-testid="lightbox-prev-btn"
            >
              <AdminUiIcon name="arrow-left" size={14} />
              <span>Previous</span>
            </button>
            <button
              type="button"
              className="btn btn-outline btn-sm"
              disabled={activeIndex >= photos.length - 1}
              onClick={() => onNavigate(activeIndex + 1)}
              data-testid="lightbox-next-btn"
            >
              <span>Next</span>
              <AdminUiIcon name="arrow-right" size={14} />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function SectionCard({
  tag,
  title,
  icon,
  originLabel,
  originType = 'submitted',
  fullWidth = false,
  testId,
  children
}) {
  return (
    <section
      className={`srams-workspace-card srams-detail-section-card ${
        fullWidth ? 'srams-detail-span-full' : ''
      }`}
      data-testid={testId}
    >
      <header className="srams-detail-section-head">
        <div className="srams-detail-section-title-group">
          <div className="srams-detail-section-icon" aria-hidden="true">
            <AdminUiIcon name={icon} size={18} />
          </div>
          <div>
            <span className="srams-insp-section-tag">{tag}</span>
            <h3>{title}</h3>
          </div>
        </div>
        {originLabel && (
          <span
            className={`srams-detail-origin-pill ${
              originType === 'system' ? 'is-system' : 'is-submitted'
            }`}
          >
            {originLabel}
          </span>
        )}
      </header>
      <div className="srams-detail-section-body">{children}</div>
    </section>
  );
}

export default function InspectionDetailReport({
  inspection,
  loading = false,
  error = '',
  backLabel = 'Back to Inspections',
  onBack,
  onRetry
}) {
  const [lightboxIndex, setLightboxIndex] = useState(null);

  const handleCloseLightbox = useCallback(() => {
    setLightboxIndex(null);
  }, []);

  if (loading) {
    return (
      <div className="srams-detail-container" data-testid="inspection-detail-loading">
        <div className="srams-detail-topbar">
          <button
            type="button"
            className="srams-insp-back-link"
            onClick={onBack}
            data-testid="inspection-detail-back-btn"
          >
            <AdminUiIcon name="arrow-left" size={15} />
            <span>{backLabel}</span>
          </button>
        </div>
        <div className="srams-workspace-card srams-detail-state-card" role="status">
          <span className="inline-spinner" aria-hidden="true" />
          <p>Loading complete inspection report...</p>
        </div>
      </div>
    );
  }

  if (error || !inspection) {
    return (
      <div className="srams-detail-container" data-testid="inspection-detail-error">
        <div className="srams-detail-topbar">
          <button
            type="button"
            className="srams-insp-back-link"
            onClick={onBack}
            data-testid="inspection-detail-back-btn"
          >
            <AdminUiIcon name="arrow-left" size={15} />
            <span>{backLabel}</span>
          </button>
        </div>
        <div className="srams-workspace-card srams-detail-state-card" role="alert">
          <div className="srams-map-empty-icon" aria-hidden="true">
            <AdminUiIcon name="alert" size={24} />
          </div>
          <h3>Inspection Report Unavailable</h3>
          <p>{error || 'The requested inspection record could not be loaded.'}</p>
          <div className="srams-detail-error-actions">
            {onRetry && (
              <button type="button" className="btn btn-outline btn-sm" onClick={onRetry}>
                Retry
              </button>
            )}
            <button type="button" className="btn btn-teal btn-sm" onClick={onBack}>
              {backLabel}
            </button>
          </div>
        </div>
      </div>
    );
  }

  const photos = Array.isArray(inspection.photographs) ? inspection.photographs : [];
  const priorityMeta = getPriorityMeta(inspection.recommended_priority);
  const assignment = inspection.assignment || null;
  const hasAssignment = Boolean(assignment || inspection.assignment_id);
  const isDraft = inspection.status === 'DRAFT';
  const damageTypes = Array.isArray(inspection.damage_types) ? inspection.damage_types : [];
  const safetyHazards = Array.isArray(inspection.safety_hazards) ? inspection.safety_hazards : [];

  return (
    <div className="srams-detail-container" data-testid="inspection-detail-page">
      {/* Top Action Bar */}
      <div className="srams-detail-topbar">
        <button
          type="button"
          className="srams-insp-back-link"
          onClick={onBack}
          data-testid="inspection-detail-back-btn"
        >
          <AdminUiIcon name="arrow-left" size={15} />
          <span>{backLabel}</span>
        </button>

        <div className="srams-detail-topbar-meta">
          <span className="srams-detail-type-pill">
            {hasAssignment
              ? `Scheduled Inspection (${assignment?.assignment_id || inspection.assignment_id})`
              : 'Independent Inspection'}
          </span>
        </div>
      </div>

      {/* Report Hero Card */}
      <section className="srams-workspace-card srams-detail-hero" data-testid="detail-hero-card">
        <div className="srams-detail-hero-main">
          <div className="srams-detail-hero-kicker">
            <span className="srams-insp-section-tag">SRAMS Official Inspection Record</span>
            <span
              className={`srams-insp-status-pill ${isDraft ? 'is-draft' : 'is-submitted'}`}
              data-testid="detail-inspection-status"
            >
              {isDraft ? 'Draft' : 'Submitted'}
            </span>
          </div>
          <h2 className="srams-detail-hero-title">
            <span className="srams-wiz-mono" data-testid="detail-inspection-id">
              {inspection.inspection_id}
            </span>
            {inspection.road_id && (
              <span className="srams-detail-hero-road">
                &mdash; {inspection.road_id}
                {inspection.road_name ? ` (${inspection.road_name})` : ''}
              </span>
            )}
          </h2>
          <p className="srams-detail-hero-sub">
            Recorded on {inspection.inspection_date} at {inspection.inspection_time} IST
            {inspection.submitted_at
              ? ` • Final report submitted ${formatIstTimestamp(inspection.submitted_at)}`
              : ''}
          </p>
        </div>

        <div className="srams-detail-hero-priority">
          <span className="srams-detail-hero-priority-label">Engineer Recommended Priority</span>
          {priorityMeta ? (
            <span
              className="srams-insp-priority-badge srams-detail-priority-lg"
              style={{
                backgroundColor: priorityMeta.bg,
                color: priorityMeta.fg,
                borderColor: priorityMeta.fg
              }}
              data-testid="detail-recommended-priority-badge"
            >
              {priorityMeta.title}
            </span>
          ) : (
            <span className="srams-detail-val-muted" data-testid="detail-recommended-priority-badge">
              {inspection.recommended_priority || 'Not specified'}
            </span>
          )}
        </div>
      </section>

      {/* Sections Grid */}
      <div className="srams-detail-sections-grid">
        {/* A. Inspection Information */}
        <SectionCard
          tag="Section A"
          title="Inspection Information"
          icon="clipboard"
          originLabel="System Recorded"
          originType="system"
          testId="detail-section-a"
        >
          <dl className="srams-detail-dl">
            <div>
              <dt>Inspection ID</dt>
              <dd className="srams-wiz-mono">{inspection.inspection_id}</dd>
            </div>
            <div>
              <dt>Inspection Status</dt>
              <dd>
                <span className={`srams-insp-status-pill ${isDraft ? 'is-draft' : 'is-submitted'}`}>
                  {isDraft ? 'Draft' : 'Submitted'}
                </span>
              </dd>
            </div>
            <div>
              <dt>Inspection Date &amp; Time</dt>
              <dd>
                {inspection.inspection_date || '—'} at {inspection.inspection_time || '—'} IST
              </dd>
            </div>
            <div>
              <dt>Submitted Timestamp</dt>
              <dd>{inspection.submitted_at ? formatIstTimestamp(inspection.submitted_at) : 'Not yet submitted'}</dd>
            </div>
            <div>
              <dt>Civil Engineer</dt>
              <dd>
                {inspection.engineer_name || '—'}{' '}
                <span className="srams-wiz-mono srams-detail-inline-id">
                  ({inspection.engineer_id || '—'})
                </span>
              </dd>
            </div>
            <div>
              <dt>Department</dt>
              <dd>
                {inspection.department_name || '—'}{' '}
                {inspection.department_id && (
                  <span className="srams-wiz-mono srams-detail-inline-id">
                    ({inspection.department_id})
                  </span>
                )}
              </dd>
            </div>
          </dl>
        </SectionCard>

        {/* B. Road Information */}
        <SectionCard
          tag="Section B"
          title="Road Information"
          icon="road"
          originLabel="Engineer Submitted"
          originType="submitted"
          testId="detail-section-b"
        >
          <dl className="srams-detail-dl">
            <div>
              <dt>Road ID</dt>
              <dd className="srams-wiz-mono">{inspection.road_id || 'Not specified'}</dd>
            </div>
            <div>
              <dt>Road Name</dt>
              <dd>{inspection.road_name || 'Not specified'}</dd>
            </div>
            <div className="srams-detail-dl-full">
              <dt>Road Location</dt>
              <dd>{inspection.road_location || 'Not specified'}</dd>
            </div>
            {inspection.additional_location_details && (
              <div className="srams-detail-dl-full">
                <dt>Additional Location Details</dt>
                <dd>{inspection.additional_location_details}</dd>
              </div>
            )}
          </dl>
        </SectionCard>

        {/* C. Photographic Evidence (Full Width) */}
        <SectionCard
          tag="Section C"
          title={`Photographic Evidence (${photos.length} ${
            photos.length === 1 ? 'Photograph' : 'Photographs'
          })`}
          icon="camera"
          originLabel="Engineer Submitted"
          originType="submitted"
          fullWidth
          testId="detail-section-c"
        >
          {photos.length === 0 ? (
            <p className="srams-detail-val-muted">No photographs attached to this inspection.</p>
          ) : (
            <div className="srams-detail-photo-grid" data-testid="detail-photo-gallery">
              {photos.map((photo, index) => (
                <PhotoGalleryItem
                  key={photo.photo_id}
                  photo={photo}
                  index={index}
                  onOpen={(idx) => setLightboxIndex(idx)}
                />
              ))}
            </div>
          )}
        </SectionCard>

        {/* D. Damage Assessment */}
        <SectionCard
          tag="Section D"
          title="Damage Assessment"
          icon="alert"
          originLabel="Engineer Submitted"
          originType="submitted"
          testId="detail-section-d"
        >
          <dl className="srams-detail-dl">
            <div>
              <dt>Damage Present</dt>
              <dd>
                <span
                  className={`srams-detail-bool-pill ${
                    inspection.is_damage_present ? 'is-yes' : 'is-no'
                  }`}
                >
                  {inspection.is_damage_present === true
                    ? 'Yes — Damage Observed'
                    : inspection.is_damage_present === false
                    ? 'No — Intact Surface'
                    : 'Not specified'}
                </span>
              </dd>
            </div>
            <div>
              <dt>Overall Severity</dt>
              <dd>
                {inspection.is_damage_present
                  ? inspection.damage_severity || 'Not specified'
                  : 'Not Applicable'}
              </dd>
            </div>
            <div className="srams-detail-dl-full">
              <dt>Selected Damage Types</dt>
              <dd>
                {inspection.is_damage_present && damageTypes.length > 0 ? (
                  <div className="srams-detail-tags">
                    {damageTypes.map((dt) => (
                      <span key={dt} className="srams-detail-tag">
                        {dt}
                      </span>
                    ))}
                  </div>
                ) : (
                  <span className="srams-detail-val-muted">
                    {inspection.is_damage_present ? 'None selected' : 'Not Applicable'}
                  </span>
                )}
              </dd>
            </div>
            {(inspection.other_damage_type || damageTypes.includes('Other')) && (
              <div className="srams-detail-dl-full">
                <dt>Other Damage Description</dt>
                <dd>{inspection.other_damage_type || 'Not specified'}</dd>
              </div>
            )}
            <div className="srams-detail-dl-full">
              <dt>Damage Remarks</dt>
              <dd className={!inspection.damage_remarks ? 'srams-detail-val-muted' : ''}>
                {inspection.damage_remarks || 'No remarks provided.'}
              </dd>
            </div>
          </dl>
        </SectionCard>

        {/* E. Safety Assessment */}
        <SectionCard
          tag="Section E"
          title="Safety Assessment"
          icon="shield"
          originLabel="Engineer Submitted"
          originType="submitted"
          testId="detail-section-e"
        >
          <dl className="srams-detail-dl">
            <div>
              <dt>Safety Status</dt>
              <dd>
                {inspection.safety_condition ? (
                  <span
                    className={`srams-insp-safety-badge ${
                      inspection.safety_condition === 'Unsafe' ? 'is-unsafe' : 'is-safe'
                    }`}
                  >
                    {inspection.safety_condition}
                  </span>
                ) : (
                  <span className="srams-detail-val-muted">Not specified</span>
                )}
              </dd>
            </div>
            <div className="srams-detail-dl-full">
              <dt>Selected Safety Hazards</dt>
              <dd>
                {inspection.safety_condition === 'Unsafe' && safetyHazards.length > 0 ? (
                  <div className="srams-detail-tags">
                    {safetyHazards.map((hz) => (
                      <span key={hz} className="srams-detail-tag is-hazard">
                        {hz}
                      </span>
                    ))}
                  </div>
                ) : (
                  <span className="srams-detail-val-muted">
                    {inspection.safety_condition === 'Safe'
                      ? 'No active hazards reported'
                      : 'None selected'}
                  </span>
                )}
              </dd>
            </div>
            {(inspection.other_safety_hazard || safetyHazards.includes('Other')) && (
              <div className="srams-detail-dl-full">
                <dt>Other Hazard Description</dt>
                <dd>{inspection.other_safety_hazard || 'Not specified'}</dd>
              </div>
            )}
            <div className="srams-detail-dl-full">
              <dt>Safety Remarks</dt>
              <dd className={!inspection.safety_remarks ? 'srams-detail-val-muted' : ''}>
                {inspection.safety_remarks || 'No remarks provided.'}
              </dd>
            </div>
          </dl>
        </SectionCard>

        {/* F. Maintenance Planning */}
        <SectionCard
          tag="Section F"
          title="Maintenance Planning"
          icon="maintenance"
          originLabel="Engineer Submitted"
          originType="submitted"
          testId="detail-section-f"
        >
          <dl className="srams-detail-dl">
            <div>
              <dt>Proposed Maintenance Action</dt>
              <dd>{inspection.proposed_maintenance_action || 'Not specified'}</dd>
            </div>
            <div>
              <dt>Proposed Maintenance Deadline</dt>
              <dd>
                {inspection.proposed_maintenance_action === 'No Maintenance Required'
                  ? 'Not Applicable'
                  : inspection.proposed_maintenance_deadline || 'Not specified'}
              </dd>
            </div>
            {(inspection.other_maintenance_action ||
              inspection.proposed_maintenance_action === 'Other (Specify)') && (
              <div className="srams-detail-dl-full">
                <dt>Other Maintenance Description</dt>
                <dd>{inspection.other_maintenance_action || 'Not specified'}</dd>
              </div>
            )}
            <div className="srams-detail-dl-full">
              <dt>Maintenance Remarks</dt>
              <dd className={!inspection.maintenance_remarks ? 'srams-detail-val-muted' : ''}>
                {inspection.maintenance_remarks || 'No remarks provided.'}
              </dd>
            </div>
          </dl>
        </SectionCard>

        {/* G. Recommended Priority */}
        <SectionCard
          tag="Section G"
          title="Recommended Priority"
          icon="urgent"
          originLabel="Engineer Submitted"
          originType="submitted"
          testId="detail-section-g"
        >
          <dl className="srams-detail-dl">
            <div className="srams-detail-dl-full">
              <dt>Engineer-Recommended Priority</dt>
              <dd>
                {priorityMeta ? (
                  <div className="srams-detail-priority-box">
                    <span
                      className="srams-insp-priority-badge"
                      style={{
                        backgroundColor: priorityMeta.bg,
                        color: priorityMeta.fg,
                        borderColor: priorityMeta.fg
                      }}
                    >
                      {priorityMeta.title}
                    </span>
                    <span className="srams-detail-priority-desc">{priorityMeta.description}</span>
                  </div>
                ) : (
                  inspection.recommended_priority || 'Not specified'
                )}
              </dd>
            </div>
            <div className="srams-detail-dl-full">
              <dt>Priority Justification</dt>
              <dd className={!inspection.priority_justification ? 'srams-detail-val-muted' : ''}>
                {inspection.priority_justification || 'No justification provided.'}
              </dd>
            </div>
          </dl>
        </SectionCard>

        {/* H. Assignment Information (Only rendered when applicable — never fabricated for independent inspections) */}
        {hasAssignment && (
          <SectionCard
            tag="Section H"
            title="Assignment Information"
            icon="calendar"
            originLabel="System Recorded"
            originType="system"
            fullWidth
            testId="detail-section-h"
          >
            <dl className="srams-detail-dl srams-detail-dl-4">
              <div>
                <dt>Assignment ID</dt>
                <dd className="srams-wiz-mono">
                  {assignment?.assignment_id || inspection.assignment_id}
                </dd>
              </div>
              <div>
                <dt>Assigned Deadline</dt>
                <dd>{assignment?.deadline_display || '—'}</dd>
              </div>
              <div>
                <dt>Assignment Status</dt>
                <dd>
                  {assignment?.status ? (
                    <span
                      className={`srams-asgn-status-pill ${
                        assignment.status === 'Completed' ? 'is-completed' : 'is-pending'
                      }`}
                    >
                      {assignment.status}
                    </span>
                  ) : (
                    '—'
                  )}
                </dd>
              </div>
              <div>
                <dt>Deadline Status</dt>
                <dd>
                  {assignment?.deadline_status ? (
                    <span
                      className={`srams-asgn-deadline-pill ${
                        assignment.deadline_status === 'Missed'
                          ? 'is-missed'
                          : assignment.deadline_status === 'On Time'
                          ? 'is-ontime'
                          : 'is-upcoming'
                      }`}
                    >
                      {assignment.deadline_status}
                    </span>
                  ) : (
                    '—'
                  )}
                </dd>
              </div>
            </dl>
          </SectionCard>
        )}
      </div>

      {lightboxIndex !== null && (
        <PhotoLightboxModal
          photos={photos}
          activeIndex={lightboxIndex}
          onClose={handleCloseLightbox}
          onNavigate={setLightboxIndex}
        />
      )}
    </div>
  );
}
