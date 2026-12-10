import React from 'react';
import { RoleIcon } from './Icons.jsx';
import { RouteLink } from '../router.jsx';

const USER_ROLES = [
  {
    id: 'admin',
    code: 'PORTAL 01',
    title: 'Administration',
    shortLabel: 'Administration',
    description:
      'Manage road infrastructure records, monitor system activity and oversee maintenance operations.',
    responsibilities: [
      'Road network registry & ward allocation',
      'System activity & workflow oversight',
      'Maintenance budget & work-order review'
    ]
  },
  {
    id: 'engineer',
    code: 'PORTAL 02',
    title: 'Municipal Civil Engineers',
    shortLabel: 'Civil Engineer',
    description:
      'Inspect roads, analyze AI-generated damage reports and manage maintenance activities.',
    responsibilities: [
      'Field inspection & survey data logging',
      'AI defect verification & health scoring',
      'Repair scheduling & technical execution'
    ]
  },
  {
    id: 'citizen',
    code: 'PORTAL 03',
    title: 'Citizens',
    shortLabel: 'Citizen',
    description:
      'Report road-related issues, submit photographs and track complaint status.',
    responsibilities: [
      'Submit geotagged road damage reports',
      'Upload site photographs for review',
      'Track complaint resolution updates'
    ]
  }
];

export default function RoleSection({ selectedRole, onSelectRole }) {
  const activeRoleObj = USER_ROLES.find((role) => role.id === selectedRole);

  return (
    <section id="login-as" className="section role-section">
      <div className="container">
        <div className="section-header">
          <span className="section-eyebrow">Unified Access Point</span>
          <h2 className="section-title">Select Your Platform Role</h2>
          <p className="section-description">
            SRAMS provides a single entry portal tailored for administrative oversight,
            field engineering workflows, and public issue reporting. Choose your user category below.
          </p>
        </div>

        <div className="row row-cols-1 row-cols-md-2 row-cols-lg-3 g-4 justify-content-center">
          {USER_ROLES.map((role) => {
            const isSelected = selectedRole === role.id;
            const isAdmin = role.id === 'admin';

            return (
              <div key={role.id} className="col d-flex">
                <article
                  className={`role-card w-100 h-100 ${isSelected ? 'is-selected' : ''}`}
                  aria-current={isSelected ? 'true' : undefined}
                >
                  <div className="role-card-top">
                    <div className="role-icon-box">
                      <RoleIcon role={role.id} />
                    </div>
                    <span className="role-code">{role.code}</span>
                  </div>

                  <h3 className="role-title">{role.title}</h3>
                  <p className="role-description">{role.description}</p>

                  <ul className="role-list">
                    {role.responsibilities.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>

                  {isAdmin ? (
                    <div className="role-card-actions mt-auto">
                      <RouteLink to="/admin/login" className="btn btn-primary role-btn">
                        Login as Administration
                      </RouteLink>
                      <RouteLink to="/admin/register" className="btn btn-outline role-btn">
                        Register Department
                      </RouteLink>
                    </div>
                  ) : role.id === 'engineer' ? (
                    <RouteLink to="/engineer/login" className="btn btn-primary role-btn mt-auto">
                      Login as {role.shortLabel}
                    </RouteLink>
                  ) : (
                    <button
                      type="button"
                      className={`btn role-btn mt-auto ${isSelected ? 'btn-teal' : 'btn-primary'}`}
                      onClick={() => onSelectRole(role)}
                    >
                      {isSelected ? `Selected: ${role.shortLabel}` : `Login as ${role.shortLabel}`}
                    </button>
                  )}
                </article>
              </div>
            );
          })}
        </div>

        {activeRoleObj && (
          <div className="role-selection-banner" role="status" aria-live="polite">
            <div className="banner-indicator" />
            <div className="banner-content">
              <strong>{activeRoleObj.title} portal selected.</strong>{' '}
              <span>
                Access to the <em>{activeRoleObj.title}</em> workspace requires authorized account
                verification. Please select your designated portal option to continue.
              </span>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
