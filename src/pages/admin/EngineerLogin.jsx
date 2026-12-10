import React, { useEffect, useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { AdminUiIcon, SramsLogoIcon } from '../../components/Icons.jsx';
import { RouteLink } from '../../router.jsx';
import {
  loginCivilEngineer,
  logoutSession,
  verifyCurrentSession,
} from '../../services/authService.js';

export function validateEngineerLoginData(credentials) {
  const errors = {};
  const identifier = String(credentials.identifier || '').trim();
  const password = String(credentials.password || '');

  if (!identifier) {
    errors.identifier = 'Engineer Code (ENG-...) or Email is required.';
  } else if (identifier.length < 3) {
    errors.identifier = 'Enter a valid Engineer Code or registered email address.';
  }

  if (!password) {
    errors.password = 'Password is required.';
  } else if (password.length < 8) {
    errors.password = 'Password must be at least 8 characters long.';
  }

  return errors;
}

export default function EngineerLogin() {
  const [credentials, setCredentials] = useState({ identifier: '', password: '' });
  const [errors, setErrors] = useState({});
  const [showPassword, setShowPassword] = useState(false);
  const [authAlert, setAuthAlert] = useState('');
  const [isVerifying, setIsVerifying] = useState(false);
  const [activeSession, setActiveSession] = useState(null);

  useEffect(() => {
    verifyCurrentSession('', 'civil_engineer')
      .then((verified) => {
        if (verified?.principal?.role_type === 'civil_engineer') {
          setActiveSession(verified);
        }
      })
      .catch(() => setActiveSession(null));
  }, []);

  const handleChange = (field, value) => {
    setCredentials((prev) => ({ ...prev, [field]: value }));
    if (errors[field]) setErrors((prev) => ({ ...prev, [field]: '' }));
    if (authAlert) setAuthAlert('');
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const validationErrors = validateEngineerLoginData(credentials);
    setErrors(validationErrors);
    if (Object.keys(validationErrors).length > 0) {
      setAuthAlert('');
      return;
    }

    setIsVerifying(true);
    setAuthAlert('');
    try {
      const sessionObj = await loginCivilEngineer(credentials);
      setActiveSession(sessionObj);
      setCredentials((prev) => ({ ...prev, password: '' }));
    } catch (err) {
      setAuthAlert(
        err.message || 'Unable to verify Civil Engineer credentials. Check with your municipal administrator.'
      );
    } finally {
      setIsVerifying(false);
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
              <span>Field Engineering</span>
              <span aria-hidden="true">/</span>
              <span aria-current="page">Civil Engineer Sign-In</span>
            </nav>

            <div className="admin-banner-row">
              <div className="admin-banner-title-group">
                <div className="admin-emblem">
                  <AdminUiIcon name="lock" size={24} />
                </div>
                <div>
                  <span className="admin-module-tag">SRAMS Field Engineering Portal</span>
                  <h1 className="admin-page-title">Municipal Civil Engineer Sign-In</h1>
                  <p className="admin-page-subtitle">
                    Inspect assigned road corridors, verify defect reports, and log field repair
                    updates within your department&apos;s jurisdiction.
                  </p>
                </div>
              </div>

              <div className="admin-banner-links">
                <span className="already-registered-label">Department Admin?</span>
                <RouteLink to="/admin/login" className="btn btn-outline btn-sm">
                  Administration Login
                </RouteLink>
              </div>
            </div>
          </div>
        </section>

        <section className="admin-content-section">
          <div className="container admin-login-container">
            <div className="admin-login-card">
              <div className="admin-login-header">
                <h2>Civil Engineer Authentication</h2>
                <p>
                  Enter your provisioned Engineer Code (e.g. ENG-MHPN000001-001) or work email
                  and password.
                </p>
              </div>

              {authAlert && (
                <div className="login-alert-banner" role="alert" aria-live="assertive">
                  <AdminUiIcon name="alert" size={18} />
                  <span>{authAlert}</span>
                </div>
              )}

              {activeSession?.principal ? (
                <div className="admin-session-card" role="status" aria-live="polite">
                  <div className="admin-session-badge">Authenticated Municipal Civil Engineer</div>
                  <dl className="gis-inspect-dl" style={{ marginTop: '0.75rem' }}>
                    <div>
                      <dt>Engineer Code</dt>
                      <dd>{activeSession.principal.engineer_code}</dd>
                    </div>
                    <div>
                      <dt>Name &amp; Designation</dt>
                      <dd>
                        {activeSession.principal.full_name} ({activeSession.principal.designation})
                      </dd>
                    </div>
                    <div>
                      <dt>Department ID</dt>
                      <dd>{activeSession.principal.department_id}</dd>
                    </div>
                    <div>
                      <dt>Verified Jurisdiction</dt>
                      <dd>
                        {activeSession.principal.governing_body_name} ({activeSession.principal.state_name})
                      </dd>
                    </div>
                    <div>
                      <dt>Authorized GIS Scope</dt>
                      <dd>
                        {activeSession.principal.scope_level} (
                        {activeSession.principal.authorized_region_ids?.length || 0} region IDs)
                      </dd>
                    </div>
                  </dl>
                  <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap', marginTop: '0.85rem' }}>
                    <RouteLink to="/gis" className="btn btn-primary">
                      Open Field Inspection GIS Workspace
                    </RouteLink>
                    <button
                      type="button"
                      className="btn btn-outline"
                      onClick={async () => {
                        await logoutSession();
                        setActiveSession(null);
                      }}
                    >
                      Sign Out
                    </button>
                  </div>
                </div>
              ) : (
                <form className="admin-login-form" onSubmit={handleSubmit} noValidate>
                  <div className="form-field">
                    <label htmlFor="eng-identifier" className="form-label">
                      Engineer Code or Email <span className="required-mark">*</span>
                    </label>
                    <input
                      id="eng-identifier"
                      name="identifier"
                      type="text"
                      autoComplete="username"
                      placeholder="ENG-... or engineer@municipality.gov.in"
                      className={`form-control ${errors.identifier ? 'has-error' : ''}`}
                      value={credentials.identifier}
                      onChange={(e) => handleChange('identifier', e.target.value)}
                      aria-invalid={Boolean(errors.identifier)}
                    />
                    {errors.identifier && (
                      <p className="field-error" role="alert">
                        <AdminUiIcon name="alert" size={14} />
                        <span>{errors.identifier}</span>
                      </p>
                    )}
                  </div>

                  <div className="form-field">
                    <label htmlFor="eng-password" className="form-label">
                      Password <span className="required-mark">*</span>
                    </label>
                    <div className="password-input-wrap">
                      <input
                        id="eng-password"
                        name="password"
                        type={showPassword ? 'text' : 'password'}
                        autoComplete="current-password"
                        placeholder="Enter account password"
                        className={`form-control has-toggle ${errors.password ? 'has-error' : ''}`}
                        value={credentials.password}
                        onChange={(e) => handleChange('password', e.target.value)}
                        aria-invalid={Boolean(errors.password)}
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

                  <button
                    type="submit"
                    className="btn btn-primary login-submit-btn"
                    disabled={isVerifying}
                  >
                    <AdminUiIcon name="shield" size={17} />
                    <span>{isVerifying ? 'Verifying Engineer Credentials...' : 'Login as Civil Engineer'}</span>
                  </button>
                </form>
              )}

              <div className="admin-login-footer">
                <span>Need an engineer account?</span>
                <RouteLink to="/admin/login" className="admin-login-link">
                  Provision via Department Admin &rarr;
                </RouteLink>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="admin-compact-footer">
        <div className="container admin-compact-footer-inner">
          <div className="admin-footer-brand">
            <SramsLogoIcon />
            <span>
              <strong>SRAMS</strong> &mdash; Field Civil Engineering Portal
            </span>
          </div>
          <div className="admin-footer-nav">
            <RouteLink to="/">Public Homepage</RouteLink>
            <RouteLink to="/gis">National GIS</RouteLink>
          </div>
        </div>
      </footer>
    </div>
  );
}
