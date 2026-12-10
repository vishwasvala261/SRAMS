import React, { useState } from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function EngineerCreationSuccess({
  result,
  departmentName,
  onViewList,
  onAddAnother
}) {
  const [copiedField, setCopiedField] = useState(null); // 'id' | 'password' | null

  const { engineer, credentials } = result;
  const resolvedDepartmentName = engineer.department_name || departmentName || '';

  const copyValue = async (value, key) => {
    if (!value) return;
    try {
      await navigator.clipboard.writeText(value);
      setCopiedField(key);
      globalThis.setTimeout(() => {
        setCopiedField((current) => (current === key ? null : current));
      }, 2400);
    } catch {
      setCopiedField(null);
    }
  };

  return (
    <section
      className="srams-eng-success-card"
      role="status"
      aria-live="polite"
      data-testid="engineer-creation-success"
    >
      <div className="reg-success-icon">
        <AdminUiIcon name="check" size={28} />
      </div>

      <span className="reg-success-eyebrow">Credential Issuance Confirmation</span>
      <h2 className="reg-success-title">Civil Engineer Account Created Successfully</h2>

      <div className="srams-eng-security-banner" role="note">
        <AdminUiIcon name="lock" size={19} />
        <div>
          <strong>One-Time Temporary Password Notice:</strong> The temporary password below is
          displayed only once and cannot be viewed again. Please share these credentials securely
          with the engineer through an authorized channel.
        </div>
      </div>

      <div className="reg-credentials-card srams-eng-credentials-box">
        <div className="reg-credentials-head">
          <span>Issued Engineer Login Credentials</span>
          <span className="portal-status-pill">Active Account</span>
        </div>

        <div className="srams-eng-credential-row">
          <div className="srams-eng-credential-meta">
            <span className="reg-credential-label">Engineer ID</span>
            <strong className="reg-id-value reg-id-primary" data-testid="created-engineer-id">
              {credentials.engineer_id}
            </strong>
          </div>
          <button
            type="button"
            className="btn btn-outline btn-sm srams-copy-btn"
            onClick={() => copyValue(credentials.engineer_id, 'id')}
            data-testid="copy-engineer-id-btn"
          >
            <AdminUiIcon name={copiedField === 'id' ? 'check' : 'copy'} size={15} />
            <span>{copiedField === 'id' ? 'Copied' : 'Copy Engineer ID'}</span>
          </button>
        </div>

        <div className="srams-eng-credential-row">
          <div className="srams-eng-credential-meta">
            <span className="reg-credential-label">Temporary Password</span>
            <strong
              className="reg-id-value srams-temp-password-value"
              data-testid="created-temp-password"
            >
              {credentials.temporary_password}
            </strong>
          </div>
          <button
            type="button"
            className="btn btn-outline btn-sm srams-copy-btn"
            onClick={() => copyValue(credentials.temporary_password, 'password')}
            data-testid="copy-temp-password-btn"
          >
            <AdminUiIcon name={copiedField === 'password' ? 'check' : 'copy'} size={15} />
            <span>{copiedField === 'password' ? 'Copied' : 'Copy Password'}</span>
          </button>
        </div>
      </div>

      <div className="reg-success-summary">
        <div className="reg-success-summary-head">
          <span>Registered Civil Engineer Summary</span>
          <span className="pending-pill">Verified</span>
        </div>

        <dl className="row g-3 mb-0 p-3 reg-success-grid">
          <div className="col-12 col-sm-6">
            <dt>Engineer Name</dt>
            <dd>{engineer.full_name}</dd>
          </div>
          <div className="col-12 col-sm-6">
            <dt>Engineer ID</dt>
            <dd className="reg-id-value">{credentials.engineer_id}</dd>
          </div>
          <div className="col-12 col-sm-6">
            <dt>Department Name</dt>
            <dd>{resolvedDepartmentName}</dd>
          </div>
          <div className="col-12 col-sm-6">
            <dt>Mobile Number</dt>
            <dd>{engineer.mobile_number}</dd>
          </div>
          <div className="col-12 col-sm-6">
            <dt>Email Address</dt>
            <dd>{engineer.email}</dd>
          </div>
          <div className="col-12 col-sm-6">
            <dt>Qualification</dt>
            <dd>{engineer.qualification}</dd>
          </div>
        </dl>
      </div>

      <div className="reg-success-actions">
        <button
          type="button"
          className="btn btn-primary"
          onClick={onViewList}
          data-testid="return-to-engineer-list-btn"
        >
          <AdminUiIcon name="engineers" size={17} />
          <span>View Engineer List</span>
        </button>

        <button
          type="button"
          className="btn btn-outline"
          onClick={onAddAnother}
          data-testid="add-another-engineer-btn"
        >
          <AdminUiIcon name="plus" size={17} />
          <span>Add Another Civil Engineer</span>
        </button>
      </div>
    </section>
  );
}
