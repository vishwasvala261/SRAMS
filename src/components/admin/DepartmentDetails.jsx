import React from 'react';
import { AdminUiIcon } from '../Icons.jsx';

export default function DepartmentDetails({ data, errors, onChange }) {
  return (
    <div className="reg-step-panel">
      <div className="reg-panel-header">
        <div>
          <span className="reg-panel-eyebrow">Step 2 of 3 &mdash; Organizational Profile</span>
          <h2 className="reg-panel-title">Department Details</h2>
          <p className="reg-panel-desc">
            Provide the operational unit name, designated nodal head officer, and official
            communication details for administrative correspondence.
          </p>
        </div>
      </div>

      <div className="row g-3 g-md-4">
        {/* Department Name */}
        <div className="col-12 form-field">
          <label htmlFor="reg-dept-name" className="form-label">
            Department Name <span className="required-mark">*</span>
          </label>
          <input
            id="reg-dept-name"
            name="departmentName"
            type="text"
            autoComplete="organization"
            placeholder="Enter official department or division name"
            className={`form-control ${errors.departmentName ? 'has-error' : ''}`}
            value={data.departmentName}
            onChange={(e) => onChange('departmentName', e.target.value)}
            aria-invalid={Boolean(errors.departmentName)}
            aria-describedby={errors.departmentName ? 'err-dept-name' : undefined}
          />
          {errors.departmentName ? (
            <p id="err-dept-name" className="field-error" role="alert">
              <AdminUiIcon name="alert" size={14} />
              <span>{errors.departmentName}</span>
            </p>
          ) : (
            <span className="field-hint">
              Full registered name of the road engineering or maintenance department.
            </span>
          )}
        </div>

        {/* Department Head Officer */}
        <div className="col-12 col-md-6 form-field">
          <label htmlFor="reg-head-officer" className="form-label">
            Department Head Officer <span className="required-mark">*</span>
          </label>
          <input
            id="reg-head-officer"
            name="headOfficer"
            type="text"
            autoComplete="name"
            placeholder="Enter full name of head officer"
            className={`form-control ${errors.headOfficer ? 'has-error' : ''}`}
            value={data.headOfficer}
            onChange={(e) => onChange('headOfficer', e.target.value)}
            aria-invalid={Boolean(errors.headOfficer)}
            aria-describedby={errors.headOfficer ? 'err-head-officer' : undefined}
          />
          {errors.headOfficer ? (
            <p id="err-head-officer" className="field-error" role="alert">
              <AdminUiIcon name="alert" size={14} />
              <span>{errors.headOfficer}</span>
            </p>
          ) : (
            <span className="field-hint">Designated Executive Engineer or Nodal Administrator.</span>
          )}
        </div>

        {/* Department Contact Number */}
        <div className="col-12 col-md-6 form-field">
          <label htmlFor="reg-contact-number" className="form-label">
            Department Contact Number <span className="required-mark">*</span>
          </label>
          <input
            id="reg-contact-number"
            name="contactNumber"
            type="tel"
            autoComplete="tel"
            placeholder="Enter 10-digit mobile or STD landline"
            className={`form-control ${errors.contactNumber ? 'has-error' : ''}`}
            value={data.contactNumber}
            onChange={(e) => onChange('contactNumber', e.target.value)}
            aria-invalid={Boolean(errors.contactNumber)}
            aria-describedby={errors.contactNumber ? 'err-contact-number' : undefined}
          />
          {errors.contactNumber ? (
            <p id="err-contact-number" className="field-error" role="alert">
              <AdminUiIcon name="alert" size={14} />
              <span>{errors.contactNumber}</span>
            </p>
          ) : (
            <span className="field-hint">
              Official telephone or nodal mobile number (10-digit mobile or STD format).
            </span>
          )}
        </div>

        {/* Official Email Address */}
        <div className="col-12 form-field">
          <label htmlFor="reg-official-email" className="form-label">
            Official Email Address <span className="required-mark">*</span>
          </label>
          <input
            id="reg-official-email"
            name="officialEmail"
            type="email"
            autoComplete="email"
            placeholder="Enter official department email address"
            className={`form-control ${errors.officialEmail ? 'has-error' : ''}`}
            value={data.officialEmail}
            onChange={(e) => onChange('officialEmail', e.target.value)}
            aria-invalid={Boolean(errors.officialEmail)}
            aria-describedby={errors.officialEmail ? 'err-official-email' : undefined}
          />
          {errors.officialEmail ? (
            <p id="err-official-email" className="field-error" role="alert">
              <AdminUiIcon name="alert" size={14} />
              <span>{errors.officialEmail}</span>
            </p>
          ) : (
            <span className="field-hint">
              Used for official verification correspondence and administrative notifications.
            </span>
          )}
        </div>
      </div>

      <div className="reg-info-callout">
        <AdminUiIcon name="info" size={18} />
        <p>
          <strong>Official Correspondence:</strong> Ensure the department email address and contact
          number belong to an authorized administrative office for timely credential issuance and
          system alerts.
        </p>
      </div>
    </div>
  );
}
