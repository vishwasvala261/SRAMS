import React, { useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { AdminUiIcon, SramsLogoIcon } from '../../components/Icons.jsx';
import { useAuth } from '../../context/AuthContext.jsx';
import { RouteLink, useRouter } from '../../router.jsx';

export default function AdminPortal() {
  const { user, logout } = useAuth();
  const { navigate } = useRouter();
  const [isSigningOut, setIsSigningOut] = useState(false);

  if (!user) {
    return null;
  }

  const isPrimaryAdmin = user.role === 'Primary Admin';

  const handleLogout = async () => {
    if (isSigningOut) return;
    setIsSigningOut(true);
    try {
      await logout();
      navigate('/admin/login', { replace: true });
    } finally {
      setIsSigningOut(false);
    }
  };

  return (
    <div className="app-shell admin-page-shell">
      <Navbar />

      <main className="admin-main">
        <section className="admin-banner">
          <div className="container">
            <nav className="breadcrumb" aria-label="Breadcrumb">
              <RouteLink to="/">Home</RouteLink>
              <span aria-hidden="true">/</span>
              <span>Administration</span>
              <span aria-hidden="true">/</span>
              <span aria-current="page">Administration Portal</span>
            </nav>

            <div className="admin-banner-row">
              <div className="admin-banner-title-group">
                <div className="admin-emblem">
                  <AdminUiIcon name="department" size={26} />
                </div>
                <div>
                  <span className="admin-module-tag">Authenticated Administration Workspace</span>
                  <h1 className="admin-page-title">{user.department_name}</h1>
                  <p className="admin-page-subtitle">
                    {user.governing_body} &bull; {user.district}, {user.state}
                  </p>
                </div>
              </div>

              <div className="admin-banner-links">
                <span
                  className={`portal-role-badge ${
                    isPrimaryAdmin ? 'is-primary-role' : 'is-standard-role'
                  }`}
                >
                  {user.role}
                </span>
                <button
                  type="button"
                  className="btn btn-outline btn-sm"
                  onClick={handleLogout}
                  disabled={isSigningOut}
                >
                  {isSigningOut ? 'Signing Out...' : 'Sign Out'}
                </button>
              </div>
            </div>
          </div>
        </section>

        <section className="admin-content-section">
          <div className="container">
            <div className="portal-welcome-bar">
              <div className="portal-welcome-icon">
                <AdminUiIcon name="shield" size={22} />
              </div>
              <div>
                <h2>Welcome to the SRAMS Administration Portal</h2>
                <p>
                  Signed in as <strong>Administration {user.admin_number}</strong> ({user.role}) for{' '}
                  <strong>{user.department_name}</strong>.
                </p>
              </div>
            </div>

            <div className="row g-3 g-lg-4">
              {/* Authenticated Administrator Account Card */}
              <div className="col-12 col-lg-6 d-flex">
                <section
                  className="portal-card w-100 h-100"
                  aria-labelledby="portal-account-heading"
                >
                  <div className="portal-card-head">
                    <h3 id="portal-account-heading">Administrator Account</h3>
                    <span className="portal-status-pill">Active Session</span>
                  </div>

                  <dl className="row g-3 mb-0 p-3 portal-dl">
                    <div className="col-12 col-sm-6">
                      <dt>Administration ID</dt>
                      <dd className="reg-id-value" data-testid="portal-admin-id">
                        {user.administration_id}
                      </dd>
                    </div>
                    <div className="col-12 col-sm-6">
                      <dt>Role</dt>
                      <dd>{user.role}</dd>
                    </div>
                    <div className="col-12 col-sm-6">
                      <dt>Account Slot</dt>
                      <dd>Administration {user.admin_number} of 4</dd>
                    </div>
                    <div className="col-12 col-sm-6">
                      <dt>Department Head Officer</dt>
                      <dd>{user.department_head}</dd>
                    </div>
                  </dl>
                </section>
              </div>

              {/* Registered Department Profile Card */}
              <div className="col-12 col-lg-6 d-flex">
                <section className="portal-card w-100 h-100" aria-labelledby="portal-dept-heading">
                  <div className="portal-card-head">
                    <h3 id="portal-dept-heading">Department Profile</h3>
                    <span className="reg-id-value" data-testid="portal-dept-id">
                      {user.department_id}
                    </span>
                  </div>

                  <dl className="row g-3 mb-0 p-3 portal-dl">
                    <div className="col-12 col-sm-6">
                      <dt>Department Name</dt>
                      <dd>{user.department_name}</dd>
                    </div>
                    <div className="col-12 col-sm-6">
                      <dt>Governing Body</dt>
                      <dd>
                        {user.governing_body} ({user.governing_body_type})
                      </dd>
                    </div>
                    <div className="col-12 col-sm-6">
                      <dt>Jurisdiction</dt>
                      <dd>
                        {user.district}, {user.state}
                      </dd>
                    </div>
                    <div className="col-12 col-sm-6">
                      <dt>Official Email</dt>
                      <dd>{user.official_email}</dd>
                    </div>
                  </dl>
                </section>
              </div>
            </div>

            <div className="portal-dashboard-cta">
              <div className="portal-dashboard-cta-copy">
                <h3>Road Condition &amp; Maintenance Priority Dashboard</h3>
                <p>
                  Access the main municipal operations workspace to monitor jurisdiction road
                  conditions and maintenance priorities.
                </p>
              </div>
              <button
                type="button"
                className="btn btn-primary btn-lg portal-open-dashboard-btn"
                onClick={() => navigate('/admin/dashboard')}
                data-testid="open-dashboard-btn"
              >
                <AdminUiIcon name="dashboard" size={19} />
                <span>Open Dashboard</span>
                <AdminUiIcon name="arrow-right" size={18} />
              </button>
            </div>
          </div>
        </section>
      </main>

      <footer className="admin-compact-footer">
        <div className="container admin-compact-footer-inner">
          <div className="admin-footer-brand">
            <SramsLogoIcon />
            <span>
              <strong>SRAMS</strong> &mdash; Municipal Administration Portal
            </span>
          </div>
          <div className="admin-footer-nav">
            <RouteLink to="/">Public Homepage</RouteLink>
          </div>
        </div>
      </footer>
    </div>
  );
}
