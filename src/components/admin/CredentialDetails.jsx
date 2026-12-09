import React, { useState } from 'react';
import { AdminUiIcon } from '../Icons.jsx';

export function evaluatePasswordStrength(password) {
  const checks = {
    minLength: password.length >= 8,
    mixedCase: /[a-z]/.test(password) && /[A-Z]/.test(password),
    hasNumber: /\d/.test(password),
    hasSymbol: /[^A-Za-z0-9]/.test(password)
  };

  if (!password) {
    return {
      score: 0,
      label: 'Not entered',
      tone: 'neutral',
      checks
    };
  }

  if (!checks.minLength) {
    return {
      score: 1,
      label: 'Weak (minimum 8 characters required)',
      tone: 'weak',
      checks
    };
  }

  const passedCount = Object.values(checks).filter(Boolean).length;

  if (passedCount === 4) {
    return { score: 4, label: 'Strong', tone: 'strong', checks };
  }
  if (passedCount === 3) {
    return { score: 3, label: 'Good', tone: 'good', checks };
  }
  return { score: 2, label: 'Fair', tone: 'fair', checks };
}

export default function CredentialDetails({
  data,
  jurisdiction,
  department,
  errors,
  onChange,
  onEditStep
}) {
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const strength = evaluatePasswordStrength(data.password);
  const hasConfirmInput = data.confirmPassword.length > 0;
  const passwordsMatch =
    data.password.length >= 8 &&
    hasConfirmInput &&
    data.password === data.confirmPassword;
  const liveMismatch =
    hasConfirmInput && data.password !== data.confirmPassword;

  return (
    <div className="reg-step-panel">
      <div className="reg-panel-header">
        <div>
          <span className="reg-panel-eyebrow">Step 3 of 3 &mdash; Security &amp; Review</span>
          <h2 className="reg-panel-title">Create Credentials</h2>
          <p className="reg-panel-desc">
            Define an administrator password for your department account and review your registration
            summary before final submission.
          </p>
        </div>
      </div>

      <div className="row g-3 g-md-4">
        {/* Create Password */}
        <div className="col-12 col-md-6 form-field">
          <label htmlFor="reg-password" className="form-label">
            Create Password <span className="required-mark">*</span>
          </label>
          <div className="password-input-wrap">
            <input
              id="reg-password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              placeholder="Minimum 8 characters"
              className={`form-control has-toggle ${errors.password ? 'has-error' : ''}`}
              value={data.password}
              onChange={(e) => onChange('password', e.target.value)}
              aria-invalid={Boolean(errors.password)}
              aria-describedby="password-strength-status"
            />
            <button
              type="button"
              className="password-toggle-btn"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
            >
              <AdminUiIcon name={showPassword ? 'eye-off' : 'eye'} size={18} />
              <span>{showPassword ? 'Hide' : 'Show'}</span>
            </button>
          </div>
          {errors.password && (
            <p className="field-error" role="alert">
              <AdminUiIcon name="alert" size={14} />
              <span>{errors.password}</span>
            </p>
          )}
        </div>

        {/* Confirm Password */}
        <div className="col-12 col-md-6 form-field">
          <label htmlFor="reg-confirm-password" className="form-label">
            Confirm Password <span className="required-mark">*</span>
          </label>
          <div className="password-input-wrap">
            <input
              id="reg-confirm-password"
              name="confirmPassword"
              type={showConfirmPassword ? 'text' : 'password'}
              autoComplete="new-password"
              placeholder="Re-enter password"
              className={`form-control has-toggle ${
                errors.confirmPassword || liveMismatch ? 'has-error' : ''
              }`}
              value={data.confirmPassword}
              onChange={(e) => onChange('confirmPassword', e.target.value)}
              aria-invalid={Boolean(errors.confirmPassword || liveMismatch)}
            />
            <button
              type="button"
              className="password-toggle-btn"
              onClick={() => setShowConfirmPassword((prev) => !prev)}
              aria-label={showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'}
            >
              <AdminUiIcon name={showConfirmPassword ? 'eye-off' : 'eye'} size={18} />
              <span>{showConfirmPassword ? 'Hide' : 'Show'}</span>
            </button>
          </div>

          {errors.confirmPassword ? (
            <p className="field-error" role="alert">
              <AdminUiIcon name="alert" size={14} />
              <span>{errors.confirmPassword}</span>
            </p>
          ) : liveMismatch ? (
            <p className="field-error" role="alert">
              <AdminUiIcon name="alert" size={14} />
              <span>Passwords do not match yet.</span>
            </p>
          ) : passwordsMatch ? (
            <p className="field-valid" role="status">
              <AdminUiIcon name="check" size={14} />
              <span>Passwords match.</span>
            </p>
          ) : (
            <span className="field-hint">Must match the password entered above.</span>
          )}
        </div>
      </div>

      {/* Password Strength Meter & Criteria */}
      <div id="password-strength-status" className="strength-box" aria-live="polite">
        <div className="strength-header">
          <span className="strength-title">Password Strength</span>
          <span className={`strength-badge tone-${strength.tone}`}>{strength.label}</span>
        </div>

        <div className="strength-bars" aria-hidden="true">
          {[1, 2, 3, 4].map((segment) => (
            <span
              key={segment}
              className={`strength-bar ${
                strength.score >= segment ? `filled tone-${strength.tone}` : ''
              }`}
            />
          ))}
        </div>

        <ul className="row row-cols-1 row-cols-sm-2 g-2 list-unstyled mb-0 strength-criteria">
          <li className={`col ${strength.checks.minLength ? 'is-met' : ''}`}>
            <AdminUiIcon name="check" size={14} />
            <span>At least 8 characters (required)</span>
          </li>
          <li className={`col ${strength.checks.mixedCase ? 'is-met' : ''}`}>
            <AdminUiIcon name="check" size={14} />
            <span>Uppercase &amp; lowercase letters</span>
          </li>
          <li className={`col ${strength.checks.hasNumber ? 'is-met' : ''}`}>
            <AdminUiIcon name="check" size={14} />
            <span>At least one number (0&ndash;9)</span>
          </li>
          <li className={`col ${strength.checks.hasSymbol ? 'is-met' : ''}`}>
            <AdminUiIcon name="check" size={14} />
            <span>At least one special character</span>
          </li>
        </ul>
      </div>

      {/* Final Review Summary before Submit */}
      <div className="review-summary-card">
        <div className="review-summary-header">
          <h3>Final Review Summary</h3>
          <span>Verify department details prior to submission</span>
        </div>

        <div className="row g-0 review-columns">
          <div className="col-12 col-md-6 review-block">
            <div className="review-block-head">
              <strong>Jurisdiction</strong>
              <button
                type="button"
                className="link-inline-btn"
                onClick={() => onEditStep(1)}
              >
                Edit
              </button>
            </div>
            <dl className="review-dl">
              <div>
                <dt>State / District</dt>
                <dd>
                  {jurisdiction.state} / {jurisdiction.district}
                </dd>
              </div>
              <div>
                <dt>Governing Body</dt>
                <dd>
                  {jurisdiction.governingBodyName} (
                  {jurisdiction.governingBodyTypeLabel || jurisdiction.governingBodyType})
                </dd>
              </div>
            </dl>
          </div>

          <div className="col-12 col-md-6 review-block">
            <div className="review-block-head">
              <strong>Department Profile</strong>
              <button
                type="button"
                className="link-inline-btn"
                onClick={() => onEditStep(2)}
              >
                Edit
              </button>
            </div>
            <dl className="review-dl">
              <div>
                <dt>Department</dt>
                <dd>{department.departmentName}</dd>
              </div>
              <div>
                <dt>Head Officer</dt>
                <dd>{department.headOfficer}</dd>
              </div>
              <div>
                <dt>Official Contact</dt>
                <dd>{department.officialEmail} &bull; {department.contactNumber}</dd>
              </div>
            </dl>
          </div>
        </div>
      </div>
    </div>
  );
}
