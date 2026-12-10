import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export const OTHER_QUALIFICATION_OPTION = 'Other (Specify)';

export const CIVIL_ENGINEER_QUALIFICATIONS = [
  'Diploma in Civil Engineering',
  'B.E. in Civil Engineering',
  'B.Tech in Civil Engineering',
  'M.E. in Civil Engineering',
  'M.Tech in Civil Engineering',
  'M.E. in Structural Engineering',
  'M.Tech in Transportation Engineering',
  'M.Tech in Highway Engineering',
  'M.Tech in Geotechnical Engineering',
  'M.Tech in Environmental Engineering',
  'M.Tech in Construction Management',
  OTHER_QUALIFICATION_OPTION
];

export const INITIAL_ENGINEER_FORM = {
  fullName: '',
  dateOfBirth: '',
  mobileNumber: '',
  email: '',
  qualification: '',
  otherQualification: '',
  joiningDate: ''
};

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const NAME_DISALLOWED = /[0-9<>@#$%^&*=+{}\[\]|\\/_;~`]/;

function isValidMobile(raw) {
  const trimmed = raw.trim();
  if (!trimmed || !/^[+\d][\d\s\-]{8,16}$/.test(trimmed)) {
    return false;
  }
  const compact = trimmed.replace(/[\s\-]/g, '');
  return /^(?:\+91)?[6-9]\d{9}$/.test(compact);
}

function parseIsoDate(raw) {
  if (!raw || !/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
    return null;
  }
  const [year, month, day] = raw.split('-').map(Number);
  const dt = new Date(Date.UTC(year, month - 1, day));
  if (
    dt.getUTCFullYear() !== year ||
    dt.getUTCMonth() !== month - 1 ||
    dt.getUTCDate() !== day
  ) {
    return null;
  }
  return { year, month, day, timestamp: dt.getTime() };
}

function fullYearsBetween(earlier, later) {
  let years = later.year - earlier.year;
  if (later.month < earlier.month || (later.month === earlier.month && later.day < earlier.day)) {
    years -= 1;
  }
  return years;
}

export function validateEngineerForm(formData) {
  const errors = {};
  const now = new Date();
  const today = {
    year: now.getFullYear(),
    month: now.getMonth() + 1,
    day: now.getDate(),
    timestamp: Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())
  };

  const name = formData.fullName.trim();
  if (!name) {
    errors.fullName = 'Full Name is required.';
  } else if (name.length < 2 || name.length > 120) {
    errors.fullName = 'Full Name must be between 2 and 120 characters.';
  } else if (!/\p{L}/u.test(name) || NAME_DISALLOWED.test(name)) {
    errors.fullName = 'Please enter a valid full name using alphabetic characters.';
  }

  const dob = parseIsoDate(formData.dateOfBirth);
  if (!formData.dateOfBirth) {
    errors.dateOfBirth = 'Date of Birth is required.';
  } else if (!dob || dob.year < 1930) {
    errors.dateOfBirth = 'Please enter a valid Date of Birth.';
  } else if (dob.timestamp >= today.timestamp) {
    errors.dateOfBirth = 'Date of Birth must be in the past.';
  } else if (fullYearsBetween(dob, today) < 18) {
    errors.dateOfBirth = 'Engineer must be at least 18 years old.';
  }

  if (!formData.mobileNumber.trim()) {
    errors.mobileNumber = 'Mobile Number is required.';
  } else if (!isValidMobile(formData.mobileNumber)) {
    errors.mobileNumber = 'Please enter a valid 10-digit mobile number.';
  }

  const email = formData.email.trim();
  if (!email) {
    errors.email = 'Email Address is required.';
  } else if (email.length > 254 || !EMAIL_PATTERN.test(email)) {
    errors.email = 'Please enter a valid email address.';
  }

  if (!formData.qualification) {
    errors.qualification = 'Qualification is required.';
  } else if (!CIVIL_ENGINEER_QUALIFICATIONS.includes(formData.qualification)) {
    errors.qualification = 'Please select a valid qualification from the list.';
  } else if (formData.qualification === OTHER_QUALIFICATION_OPTION) {
    const other = formData.otherQualification.trim();
    if (!other) {
      errors.otherQualification = 'Please specify the qualification.';
    } else if (other.length < 2 || other.length > 150 || !/\p{L}/u.test(other)) {
      errors.otherQualification = 'Specified qualification must be between 2 and 150 characters.';
    } else if (/[<>]/.test(other)) {
      errors.otherQualification = 'Please enter a valid qualification title.';
    }
  }

  const joining = parseIsoDate(formData.joiningDate);
  const maxFutureTimestamp = today.timestamp + 366 * 24 * 60 * 60 * 1000;
  if (!formData.joiningDate) {
    errors.joiningDate = 'Joining Date is required.';
  } else if (!joining || joining.year < 1950) {
    errors.joiningDate = 'Please enter a valid Joining Date.';
  } else if (joining.timestamp > maxFutureTimestamp) {
    errors.joiningDate = 'Joining Date cannot be more than one year in the future.';
  } else if (dob && fullYearsBetween(dob, joining) < 18) {
    errors.joiningDate = 'Joining Date must be at least 18 years after Date of Birth.';
  }

  return errors;
}

export default function AddEngineerForm({
  user,
  formData,
  errors,
  submitError,
  isSubmitting,
  onChange,
  onSubmit,
  onCancel
}) {
  const isOtherSelected = formData.qualification === OTHER_QUALIFICATION_OPTION;

  return (
    <section
      className="srams-eng-form-card"
      aria-labelledby="add-engineer-heading"
      data-testid="add-engineer-form-section"
    >
      <div className="srams-eng-form-header">
        <div>
          <span className="reg-panel-eyebrow">Civil Engineer Onboarding</span>
          <h2 id="add-engineer-heading" className="srams-eng-form-title">
            Personal and Professional Details
          </h2>
          <p className="srams-eng-form-desc">
            Enter the engineer&apos;s official details. A unique Engineer ID and one-time temporary
            password will be generated automatically upon verification.
          </p>
        </div>

        <button
          type="button"
          className="btn btn-outline btn-sm"
          onClick={onCancel}
          disabled={isSubmitting}
        >
          <AdminUiIcon name="arrow-left" size={16} />
          <span>Back to Engineer List</span>
        </button>
      </div>

      <form className="srams-eng-form-body" onSubmit={onSubmit} noValidate>
        {submitError && (
          <div className="login-alert-banner mb-4" role="alert" aria-live="assertive">
            <AdminUiIcon name="alert" size={18} />
            <span>{submitError}</span>
          </div>
        )}

        <div className="row g-3 g-md-4">
          {/* 1. Full Name */}
          <div className="col-12 col-md-6 form-field">
            <label htmlFor="eng-full-name" className="form-label">
              Full Name <span className="required-mark">*</span>
            </label>
            <input
              id="eng-full-name"
              name="fullName"
              type="text"
              autoComplete="name"
              placeholder="Enter engineer's full name"
              className={`form-control ${errors.fullName ? 'has-error' : ''}`}
              value={formData.fullName}
              onChange={(e) => onChange('fullName', e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.fullName)}
              aria-describedby={errors.fullName ? 'err-eng-full-name' : undefined}
              required
            />
            {errors.fullName ? (
              <p id="err-eng-full-name" className="field-error" role="alert">
                <AdminUiIcon name="alert" size={14} />
                <span>{errors.fullName}</span>
              </p>
            ) : (
              <span className="field-hint">Full legal name as recorded in department service records.</span>
            )}
          </div>

          {/* 2. Date of Birth */}
          <div className="col-12 col-md-6 form-field">
            <label htmlFor="eng-dob" className="form-label">
              Date of Birth <span className="required-mark">*</span>
            </label>
            <input
              id="eng-dob"
              name="dateOfBirth"
              type="date"
              className={`form-control ${errors.dateOfBirth ? 'has-error' : ''}`}
              value={formData.dateOfBirth}
              onChange={(e) => onChange('dateOfBirth', e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.dateOfBirth)}
              aria-describedby={errors.dateOfBirth ? 'err-eng-dob' : undefined}
              required
            />
            {errors.dateOfBirth ? (
              <p id="err-eng-dob" className="field-error" role="alert">
                <AdminUiIcon name="alert" size={14} />
                <span>{errors.dateOfBirth}</span>
              </p>
            ) : (
              <span className="field-hint">Must be at least 18 years prior to the joining date.</span>
            )}
          </div>

          {/* 3. Mobile Number */}
          <div className="col-12 col-md-6 form-field">
            <label htmlFor="eng-mobile" className="form-label">
              Mobile Number <span className="required-mark">*</span>
            </label>
            <input
              id="eng-mobile"
              name="mobileNumber"
              type="tel"
              autoComplete="tel"
              placeholder="e.g., 9876543210 or +91 9876543210"
              className={`form-control ${errors.mobileNumber ? 'has-error' : ''}`}
              value={formData.mobileNumber}
              onChange={(e) => onChange('mobileNumber', e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.mobileNumber)}
              aria-describedby={errors.mobileNumber ? 'err-eng-mobile' : undefined}
              required
            />
            {errors.mobileNumber ? (
              <p id="err-eng-mobile" className="field-error" role="alert">
                <AdminUiIcon name="alert" size={14} />
                <span>{errors.mobileNumber}</span>
              </p>
            ) : (
              <span className="field-hint">10-digit active mobile number (optional +91 prefix).</span>
            )}
          </div>

          {/* 4. Email Address */}
          <div className="col-12 col-md-6 form-field">
            <label htmlFor="eng-email" className="form-label">
              Email Address <span className="required-mark">*</span>
            </label>
            <input
              id="eng-email"
              name="email"
              type="email"
              autoComplete="email"
              placeholder="Enter engineer's email address"
              className={`form-control ${errors.email ? 'has-error' : ''}`}
              value={formData.email}
              onChange={(e) => onChange('email', e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.email)}
              aria-describedby={errors.email ? 'err-eng-email' : undefined}
              required
            />
            {errors.email ? (
              <p id="err-eng-email" className="field-error" role="alert">
                <AdminUiIcon name="alert" size={14} />
                <span>{errors.email}</span>
              </p>
            ) : (
              <span className="field-hint">Official or registered professional email address.</span>
            )}
          </div>

          {/* 5. Qualification */}
          <div className="col-12 col-md-6 form-field">
            <label htmlFor="eng-qualification" className="form-label">
              Qualification <span className="required-mark">*</span>
            </label>
            <select
              id="eng-qualification"
              name="qualification"
              className={`form-control ${errors.qualification ? 'has-error' : ''}`}
              value={formData.qualification}
              onChange={(e) => onChange('qualification', e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.qualification)}
              aria-describedby={errors.qualification ? 'err-eng-qualification' : undefined}
              required
            >
              <option value="">Select academic qualification</option>
              {CIVIL_ENGINEER_QUALIFICATIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
            {errors.qualification ? (
              <p id="err-eng-qualification" className="field-error" role="alert">
                <AdminUiIcon name="alert" size={14} />
                <span>{errors.qualification}</span>
              </p>
            ) : (
              <span className="field-hint">Highest relevant Civil Engineering qualification.</span>
            )}
          </div>

          {/* 6. Joining Date */}
          <div className="col-12 col-md-6 form-field">
            <label htmlFor="eng-joining-date" className="form-label">
              Joining Date <span className="required-mark">*</span>
            </label>
            <input
              id="eng-joining-date"
              name="joiningDate"
              type="date"
              className={`form-control ${errors.joiningDate ? 'has-error' : ''}`}
              value={formData.joiningDate}
              onChange={(e) => onChange('joiningDate', e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.joiningDate)}
              aria-describedby={errors.joiningDate ? 'err-eng-joining-date' : undefined}
              required
            />
            {errors.joiningDate ? (
              <p id="err-eng-joining-date" className="field-error" role="alert">
                <AdminUiIcon name="alert" size={14} />
                <span>{errors.joiningDate}</span>
              </p>
            ) : (
              <span className="field-hint">Official date of joining your engineering department.</span>
            )}
          </div>

          {/* Conditional Specify Qualification field */}
          {isOtherSelected && (
            <div className="col-12 form-field">
              <label htmlFor="eng-other-qualification" className="form-label">
                Specify Qualification <span className="required-mark">*</span>
              </label>
              <input
                id="eng-other-qualification"
                name="otherQualification"
                type="text"
                placeholder="Enter specific civil engineering degree or specialization"
                className={`form-control ${errors.otherQualification ? 'has-error' : ''}`}
                value={formData.otherQualification}
                onChange={(e) => onChange('otherQualification', e.target.value)}
                disabled={isSubmitting}
                aria-invalid={Boolean(errors.otherQualification)}
                aria-describedby={
                  errors.otherQualification ? 'err-eng-other-qualification' : undefined
                }
                required
              />
              {errors.otherQualification ? (
                <p id="err-eng-other-qualification" className="field-error" role="alert">
                  <AdminUiIcon name="alert" size={14} />
                  <span>{errors.otherQualification}</span>
                </p>
              ) : (
                <span className="field-hint">
                  Enter the complete degree title (for example, Ph.D. in Structural Engineering).
                </span>
              )}
            </div>
          )}
        </div>

        <div className="reg-info-callout">
          <AdminUiIcon name="department" size={18} />
          <p>
            <strong>Automatic Department Association:</strong> This account will be automatically
            registered under <strong>{user.department_name}</strong> (
            <code>{user.department_id}</code> &bull; {user.district}, {user.state}).
          </p>
        </div>

        <div className="srams-eng-form-footer">
          <button
            type="button"
            className="btn btn-outline"
            onClick={onCancel}
            disabled={isSubmitting}
          >
            Cancel
          </button>

          <button
            type="submit"
            className="btn btn-teal"
            disabled={isSubmitting}
            aria-busy={isSubmitting}
            data-testid="submit-create-engineer-btn"
          >
            {isSubmitting ? (
              <span className="inline-spinner inline-spinner-light" aria-hidden="true" />
            ) : (
              <AdminUiIcon name="shield" size={17} />
            )}
            <span>
              {isSubmitting ? 'Creating Engineer Account...' : 'Create Civil Engineer Account'}
            </span>
          </button>
        </div>
      </form>
    </section>
  );
}
