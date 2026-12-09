import React, { useState } from 'react';
import { RouteLink } from '../../router.jsx';
import { AdminUiIcon } from '../Icons.jsx';

export default function RegistrationSuccess({ result, submittedData, onReset }) {
  const { department: contact } = submittedData;
  const registered = result.department;
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    const lines = [
      `Department ID: ${registered.department_id}`,
      ...result.administrators.map((a) => `${a.role} (Administration ${a.admin_number}): ${a.administration_id}`)
    ];
    try {
      await navigator.clipboard.writeText(lines.join('\n'));
      setCopied(true);
      globalThis.setTimeout(() => setCopied(false), 2500);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="reg-success-card" role="status" aria-live="polite">
      <div className="reg-success-icon">
        <AdminUiIcon name="check" size={28} />
      </div>

      <span className="reg-success-eyebrow">Registration Confirmation</span>
      <h2 className="reg-success-title">Department Registered Successfully</h2>

      <p className="reg-success-message">
        {registered.department_name} has been registered on SRAMS. Please keep the Department ID and
        Administration IDs below in a safe place. They are required, together with the password you
        created, to sign in.
      </p>

      <div className="reg-credentials-card">
        <div className="reg-credentials-head">
          <span>Department Credentials</span>
          <button type="button" className="retry-inline-btn" onClick={handleCopy}>
            {copied ? 'Copied' : 'Copy IDs'}
          </button>
        </div>

        <div className="reg-department-id-row">
          <span className="reg-credential-label">Department ID</span>
          <strong className="reg-id-value reg-id-primary" data-testid="department-id">
            {registered.department_id}
          </strong>
        </div>

        <div className="table-responsive">
          <table className="reg-admin-table mb-0">
            <thead>
              <tr>
                <th scope="col">Account</th>
                <th scope="col">Role</th>
                <th scope="col">Administration ID</th>
              </tr>
            </thead>
            <tbody>
              {result.administrators.map((admin) => (
                <tr key={admin.administration_id}>
                  <td>Administration {admin.admin_number}</td>
                  <td>{admin.role}</td>
                  <td>
                    <span className="reg-id-value">{admin.administration_id}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <p className="reg-credentials-note">
          For security, your password is not displayed. All four administration accounts use the
          password created during registration.
        </p>
      </div>

      <div className="reg-success-summary">
        <div className="reg-success-summary-head">
          <span>Registered Organizational Details</span>
          <span className="pending-pill">Registered</span>
        </div>

        <dl className="row g-3 mb-0 p-3 reg-success-grid">
          <div className="col-12 col-sm-6">
            <dt>Governing Body</dt>
            <dd>{registered.governing_body}</dd>
          </div>
          <div className="col-12 col-sm-6">
            <dt>Authority Type</dt>
            <dd>{registered.governing_body_type}</dd>
          </div>
          <div className="col-12 col-sm-6">
            <dt>State &amp; District</dt>
            <dd>
              {registered.state} &mdash; {registered.district}
            </dd>
          </div>
          <div className="col-12 col-sm-6">
            <dt>Department Name</dt>
            <dd>{registered.department_name}</dd>
          </div>
          <div className="col-12 col-sm-6">
            <dt>Department Head Officer</dt>
            <dd>{contact.headOfficer}</dd>
          </div>
          <div className="col-12 col-sm-6">
            <dt>Official Contact</dt>
            <dd>
              {contact.officialEmail} ({contact.contactNumber})
            </dd>
          </div>
        </dl>
      </div>

      <div className="reg-success-actions d-flex flex-column flex-sm-row justify-content-center flex-wrap gap-2">
        <RouteLink to="/admin/login" className="btn btn-primary">
          Proceed to Administration Login
        </RouteLink>
        <button type="button" className="btn btn-outline" onClick={onReset}>
          Register Another Department
        </button>
        <RouteLink to="/" className="btn btn-outline">
          Return to SRAMS Homepage
        </RouteLink>
      </div>
    </div>
  );
}
