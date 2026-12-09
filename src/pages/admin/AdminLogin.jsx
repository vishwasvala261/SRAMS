import React, { useEffect, useRef, useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { AdminUiIcon, SramsLogoIcon } from '../../components/Icons.jsx';
import { useAuth } from '../../context/AuthContext.jsx';
import { RouteLink, useRouter } from '../../router.jsx';

const ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9\-_/]{2,31}$/;

export function validateAdminLoginData(credentials) {
  const errors = {};
  const deptId = credentials.departmentId.trim();
  const adminId = credentials.administrationId.trim();
  const password = credentials.password;

  if (!deptId) {
    errors.departmentId = 'Department ID is required.';
  } else if (!ID_PATTERN.test(deptId)) {
    errors.departmentId = 'Enter a valid alphanumeric Department ID.';
  }

  if (!adminId) {
    errors.administrationId = 'Administration ID is required.';
  } else if (!ID_PATTERN.test(adminId)) {
    errors.administrationId = 'Enter a valid alphanumeric Administration ID.';
  }

  if (!password) {
    errors.password = 'Password is required.';
  }

  return errors;
}

export default function AdminLogin() {
  const { isAuthenticated, login } = useAuth();
  const { navigate } = useRouter();

  const [credentials, setCredentials] = useState({
    departmentId: '',
    administrationId: '',
    password: ''
  });
  const [errors, setErrors] = useState({});
  const [showPassword, setShowPassword] = useState(false);
  const [authAlert, setAuthAlert] = useState('');
  const [isVerifying, setIsVerifying] = useState(false);
  const submittingRef = useRef(false);

  useEffect(() => {
    if (isAuthenticated) {
      navigate('/admin/portal', { replace: true });
    }
  }, [isAuthenticated, navigate]);

  const handleChange = (field, value) => {
    setCredentials((prev) => ({
      ...prev,
      [field]: value
    }));

    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: '' }));
    }
    if (authAlert) {
      setAuthAlert('');
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submittingRef.current) {
      return;
    }

    const validationErrors = validateAdminLoginData(credentials);
    setErrors(validationErrors);

    if (Object.keys(validationErrors).length > 0) {
      setAuthAlert('');
      return;
    }

    submittingRef.current = true;
    setIsVerifying(true);
    setAuthAlert('');

    try {
      await login(credentials);
      setCredentials((prev) => ({ ...prev, password: '' }));
      navigate('/admin/portal', { replace: true });
    } catch (err) {
      if (err.fieldErrors && Object.keys(err.fieldErrors).length > 0) {
        setErrors(err.fieldErrors);
      }
      // Preserve Department ID & Administration ID; clear only password on failed sign-in
      setCredentials((prev) => ({ ...prev, password: '' }));
      setAuthAlert(
        err.message || 'Invalid login credentials. Please check your details and try again.'
      );
    } finally {
      submittingRef.current = false;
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
              <span>Administration</span>
              <span aria-hidden="true">/</span>
              <span aria-current="page">Administration Login</span>
            </nav>

            <div className="admin-banner-row">
              <div className="admin-banner-title-group">
                <div className="admin-emblem">
                  <AdminUiIcon name="lock" size={24} />
                </div>
                <div>
                  <span className="admin-module-tag">SRAMS Administration Portal</span>
                  <h1 className="admin-page-title">Administration Sign-In</h1>
                  <p className="admin-page-subtitle">
                    Authorized access for registered municipal road departments and public works
                    administrators.
                  </p>
                </div>
              </div>

              <div className="admin-banner-links">
                <span className="already-registered-label">New department?</span>
                <RouteLink to="/admin/register" className="btn btn-outline btn-sm">
                  Register Department
                </RouteLink>
              </div>
            </div>
          </div>
        </section>

        <section className="admin-content-section">
          <div className="container">
            <div className="row justify-content-center">
              <div className="col-12 col-sm-11 col-md-8 col-lg-6 col-xl-5">
                <div className="admin-login-card">
              <div className="admin-login-header">
                <h2>Department Administrator Sign-In</h2>
                <p>
                  Enter your issued Department ID, Administration ID, and account password to
                  access administrative operations.
                </p>
              </div>

              {authAlert && (
                <div className="login-alert-banner" role="alert" aria-live="assertive">
                  <AdminUiIcon name="alert" size={18} />
                  <span>{authAlert}</span>
                </div>
              )}

              <form className="admin-login-form" onSubmit={handleSubmit} noValidate>
                {/* Department ID */}
                <div className="form-field">
                  <label htmlFor="login-department-id" className="form-label">
                    Department ID <span className="required-mark">*</span>
                  </label>
                  <input
                    id="login-department-id"
                    name="departmentId"
                    type="text"
                    autoComplete="organization"
                    placeholder="Enter Department ID"
                    className={`form-control ${errors.departmentId ? 'has-error' : ''}`}
                    value={credentials.departmentId}
                    onChange={(e) => handleChange('departmentId', e.target.value)}
                    aria-invalid={Boolean(errors.departmentId)}
                    aria-describedby={errors.departmentId ? 'err-login-dept' : undefined}
                  />
                  {errors.departmentId && (
                    <p id="err-login-dept" className="field-error" role="alert">
                      <AdminUiIcon name="alert" size={14} />
                      <span>{errors.departmentId}</span>
                    </p>
                  )}
                </div>

                {/* Administration ID */}
                <div className="form-field">
                  <label htmlFor="login-administration-id" className="form-label">
                    Administration ID <span className="required-mark">*</span>
                  </label>
                  <input
                    id="login-administration-id"
                    name="administrationId"
                    type="text"
                    autoComplete="username"
                    placeholder="Enter Administration ID"
                    className={`form-control ${errors.administrationId ? 'has-error' : ''}`}
                    value={credentials.administrationId}
                    onChange={(e) => handleChange('administrationId', e.target.value)}
                    aria-invalid={Boolean(errors.administrationId)}
                    aria-describedby={errors.administrationId ? 'err-login-admin' : undefined}
                  />
                  {errors.administrationId && (
                    <p id="err-login-admin" className="field-error" role="alert">
                      <AdminUiIcon name="alert" size={14} />
                      <span>{errors.administrationId}</span>
                    </p>
                  )}
                </div>

                {/* Password */}
                <div className="form-field">
                  <label htmlFor="login-password" className="form-label">
                    Password <span className="required-mark">*</span>
                  </label>
                  <div className="password-input-wrap">
                    <input
                      id="login-password"
                      name="password"
                      type={showPassword ? 'text' : 'password'}
                      autoComplete="current-password"
                      placeholder="Enter account password"
                      className={`form-control has-toggle ${errors.password ? 'has-error' : ''}`}
                      value={credentials.password}
                      onChange={(e) => handleChange('password', e.target.value)}
                      aria-invalid={Boolean(errors.password)}
                      aria-describedby={errors.password ? 'err-login-password' : undefined}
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
                    <p id="err-login-password" className="field-error" role="alert">
                      <AdminUiIcon name="alert" size={14} />
                      <span>{errors.password}</span>
                    </p>
                  )}
                </div>

                <button
                  type="submit"
                  className="btn btn-primary login-submit-btn"
                  disabled={isVerifying}
                  aria-busy={isVerifying}
                >
                  {isVerifying ? (
                    <span className="inline-spinner inline-spinner-light" aria-hidden="true" />
                  ) : (
                    <AdminUiIcon name="shield" size={17} />
                  )}
                  <span>{isVerifying ? 'Verifying Credentials...' : 'Login'}</span>
                </button>
              </form>

              <div className="admin-login-footer">
                <span>Department not yet registered on SRAMS?</span>
                <RouteLink to="/admin/register" className="admin-login-link">
                  Complete Department Registration &rarr;
                </RouteLink>
              </div>
                </div>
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
              <strong>SRAMS</strong> &mdash; Municipal Administration Portal
            </span>
          </div>
          <div className="admin-footer-nav">
            <RouteLink to="/">Public Homepage</RouteLink>
            <RouteLink to="/admin/register">Department Registration</RouteLink>
          </div>
        </div>
      </footer>
    </div>
  );
}
