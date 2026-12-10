import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';
import { MIN_INSPECTION_PHOTOS, getPriorityMeta } from './inspectionOptions.js';

export default function InspectionReviewScreen({
  initContext,
  inspectionId = '',
  form,
  photos = [],
  errorMessage = '',
  onEditSection
}) {
  const priorityMeta = getPriorityMeta(form.recommended_priority);
  const missingPhotos = photos.length < MIN_INSPECTION_PHOTOS;

  return (
    <div className="srams-insp-review-stack" data-testid="inspection-review-screen">
      {inspectionId && (
        <div className="srams-wiz-review-ref-row">
          <span>Active Draft Reference</span>
          <strong className="srams-insp-draft-chip">{inspectionId}</strong>
        </div>
      )}

      {missingPhotos && (
        <div
          className="form-alert is-error srams-wiz-review-alert"
          role="alert"
          data-testid="review-missing-photos-alert"
        >
          <AdminUiIcon name="alert" size={18} />
          <div className="srams-wiz-review-alert-body">
            <span>
              At least {MIN_INSPECTION_PHOTOS} road photographs are required before submission (
              {photos.length}/{MIN_INSPECTION_PHOTOS} uploaded).
            </span>
            {onEditSection && (
              <button
                type="button"
                className="srams-wiz-inline-edit-link"
                onClick={() => onEditSection(2)}
                data-testid="review-fix-photos-btn"
              >
                Upload Photographs in Section C
              </button>
            )}
          </div>
        </div>
      )}

      {errorMessage && (
        <div className="form-alert is-error" role="alert">
          <AdminUiIcon name="alert" size={18} />
          <span>{errorMessage}</span>
        </div>
      )}

      <div className="srams-insp-review-grid">
        {/* Section A */}
        <article className="srams-wiz-summary-card" data-testid="review-card-a">
          <div className="srams-wiz-summary-head">
            <div>
              <span className="srams-insp-section-tag">Section A</span>
              <h4>Inspection Information</h4>
            </div>
            {onEditSection && (
              <button
                type="button"
                className="srams-wiz-edit-btn"
                onClick={() => onEditSection(0)}
                data-testid="review-edit-a-btn"
              >
                <AdminUiIcon name="eye" size={14} />
                <span>View</span>
              </button>
            )}
          </div>
          <dl className="srams-insp-dl">
            <div>
              <dt>Inspection Date &amp; Time</dt>
              <dd>
                {initContext?.inspection_date || '—'} at {initContext?.inspection_time || '—'}
              </dd>
            </div>
            <div>
              <dt>Civil Engineer</dt>
              <dd>
                {initContext?.engineer_name || '—'} ({initContext?.engineer_id || '—'})
              </dd>
            </div>
            <div>
              <dt>Department</dt>
              <dd>{initContext?.department_name || '—'}</dd>
            </div>
          </dl>
        </article>

        {/* Section B */}
        <article className="srams-wiz-summary-card" data-testid="review-card-b">
          <div className="srams-wiz-summary-head">
            <div>
              <span className="srams-insp-section-tag">Section B</span>
              <h4>Road Information</h4>
            </div>
            {onEditSection && (
              <button
                type="button"
                className="srams-wiz-edit-btn"
                onClick={() => onEditSection(1)}
                data-testid="review-edit-b-btn"
              >
                <AdminUiIcon name="edit" size={14} />
                <span>Edit</span>
              </button>
            )}
          </div>
          <dl className="srams-insp-dl">
            <div>
              <dt>Road ID</dt>
              <dd>{form.road_id || 'Not entered'}</dd>
            </div>
            <div>
              <dt>Road Name</dt>
              <dd>{form.road_name || 'Not specified'}</dd>
            </div>
            <div>
              <dt>Road Location</dt>
              <dd>{form.road_location || 'Not entered'}</dd>
            </div>
            {form.additional_location_details && (
              <div>
                <dt>Additional Details</dt>
                <dd>{form.additional_location_details}</dd>
              </div>
            )}
          </dl>
        </article>

        {/* Section D */}
        <article className="srams-wiz-summary-card" data-testid="review-card-d">
          <div className="srams-wiz-summary-head">
            <div>
              <span className="srams-insp-section-tag">Section D</span>
              <h4>Damage Assessment</h4>
            </div>
            {onEditSection && (
              <button
                type="button"
                className="srams-wiz-edit-btn"
                onClick={() => onEditSection(3)}
                data-testid="review-edit-d-btn"
              >
                <AdminUiIcon name="edit" size={14} />
                <span>Edit</span>
              </button>
            )}
          </div>
          <dl className="srams-insp-dl">
            <div>
              <dt>Damage Present</dt>
              <dd>
                {form.is_damage_present === true
                  ? 'Yes'
                  : form.is_damage_present === false
                  ? 'No'
                  : 'Not selected'}
              </dd>
            </div>
            {form.is_damage_present && (
              <>
                <div>
                  <dt>Damage Types</dt>
                  <dd>
                    {form.damage_types?.join(', ') || 'None'}
                    {form.damage_types?.includes('Other') && form.other_damage_type
                      ? ` (${form.other_damage_type})`
                      : ''}
                  </dd>
                </div>
                <div>
                  <dt>Overall Severity</dt>
                  <dd>{form.damage_severity || 'Not selected'}</dd>
                </div>
              </>
            )}
            <div>
              <dt>Damage Remarks</dt>
              <dd>{form.damage_remarks || 'None'}</dd>
            </div>
          </dl>
        </article>

        {/* Section E */}
        <article className="srams-wiz-summary-card" data-testid="review-card-e">
          <div className="srams-wiz-summary-head">
            <div>
              <span className="srams-insp-section-tag">Section E</span>
              <h4>Safety Assessment</h4>
            </div>
            {onEditSection && (
              <button
                type="button"
                className="srams-wiz-edit-btn"
                onClick={() => onEditSection(4)}
                data-testid="review-edit-e-btn"
              >
                <AdminUiIcon name="edit" size={14} />
                <span>Edit</span>
              </button>
            )}
          </div>
          <dl className="srams-insp-dl">
            <div>
              <dt>Road Safety Condition</dt>
              <dd>
                {form.safety_condition ? (
                  <span
                    className={`srams-insp-safety-badge ${
                      form.safety_condition === 'Unsafe' ? 'is-unsafe' : 'is-safe'
                    }`}
                  >
                    {form.safety_condition}
                  </span>
                ) : (
                  'Not selected'
                )}
              </dd>
            </div>
            {form.safety_condition === 'Unsafe' && (
              <div>
                <dt>Safety Hazards</dt>
                <dd>
                  {form.safety_hazards?.join(', ') || 'None'}
                  {form.safety_hazards?.includes('Other') && form.other_safety_hazard
                    ? ` (${form.other_safety_hazard})`
                    : ''}
                </dd>
              </div>
            )}
            <div>
              <dt>Safety Remarks</dt>
              <dd>{form.safety_remarks || 'None'}</dd>
            </div>
          </dl>
        </article>

        {/* Section F */}
        <article className="srams-wiz-summary-card" data-testid="review-card-f">
          <div className="srams-wiz-summary-head">
            <div>
              <span className="srams-insp-section-tag">Section F</span>
              <h4>Maintenance Planning</h4>
            </div>
            {onEditSection && (
              <button
                type="button"
                className="srams-wiz-edit-btn"
                onClick={() => onEditSection(5)}
                data-testid="review-edit-f-btn"
              >
                <AdminUiIcon name="edit" size={14} />
                <span>Edit</span>
              </button>
            )}
          </div>
          <dl className="srams-insp-dl">
            <div>
              <dt>Proposed Action</dt>
              <dd>
                {form.proposed_maintenance_action || 'Not selected'}
                {form.proposed_maintenance_action === 'Other (Specify)' &&
                form.other_maintenance_action
                  ? ` — ${form.other_maintenance_action}`
                  : ''}
              </dd>
            </div>
            <div>
              <dt>Proposed Deadline</dt>
              <dd>
                {form.proposed_maintenance_action === 'No Maintenance Required'
                  ? 'Not Applicable'
                  : form.proposed_maintenance_deadline || 'Not set'}
              </dd>
            </div>
            <div>
              <dt>Maintenance Remarks</dt>
              <dd>{form.maintenance_remarks || 'None'}</dd>
            </div>
          </dl>
        </article>

        {/* Section G */}
        <article className="srams-wiz-summary-card" data-testid="review-card-g">
          <div className="srams-wiz-summary-head">
            <div>
              <span className="srams-insp-section-tag">Section G</span>
              <h4>Recommended Priority &amp; Urgency</h4>
            </div>
            {onEditSection && (
              <button
                type="button"
                className="srams-wiz-edit-btn"
                onClick={() => onEditSection(6)}
                data-testid="review-edit-g-btn"
              >
                <AdminUiIcon name="edit" size={14} />
                <span>Edit</span>
              </button>
            )}
          </div>
          <dl className="srams-insp-dl">
            <div>
              <dt>Recommended Priority</dt>
              <dd>
                {priorityMeta ? (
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
                ) : (
                  form.recommended_priority || 'Not selected'
                )}
              </dd>
            </div>
            <div>
              <dt>Priority Justification</dt>
              <dd>{form.priority_justification || 'Not entered'}</dd>
            </div>
          </dl>
          <p className="srams-insp-note-muted">
            Recorded as engineer recommendation only; final SRAMS priority is calculated separately.
          </p>
        </article>
      </div>

      {/* Section C Photos Summary */}
      <article className="srams-wiz-summary-card" data-testid="review-card-c">
        <div className="srams-wiz-summary-head">
          <div>
            <span className="srams-insp-section-tag">Section C</span>
            <h4>
              Photographic Evidence ({photos.length}/{MIN_INSPECTION_PHOTOS} uploaded)
            </h4>
          </div>
          {onEditSection && (
            <button
              type="button"
              className="srams-wiz-edit-btn"
              onClick={() => onEditSection(2)}
              data-testid="review-edit-c-btn"
            >
              <AdminUiIcon name="edit" size={14} />
              <span>Edit</span>
            </button>
          )}
        </div>
        {photos.length === 0 ? (
          <p className="srams-insp-note-muted">No photographs uploaded yet.</p>
        ) : (
          <div className="srams-insp-review-photo-strip">
            {photos.map((photo, index) => (
              <div key={photo.photo_id} className="srams-insp-review-thumb">
                <img
                  src={photo.url}
                  alt={`Review photograph ${index + 1}: ${photo.original_filename}`}
                />
                <span>#{index + 1}</span>
              </div>
            ))}
          </div>
        )}
      </article>
    </div>
  );
}
