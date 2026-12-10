import React, { useEffect, useRef, useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { AdminUiIcon, SramsLogoIcon } from '../../components/Icons.jsx';
import { useEngineerAuth } from '../../context/EngineerAuthContext.jsx';
import { RouteLink, useRouter } from '../../router.jsx';

const ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9\-_/]{2,31}$/;

export function validateEngineerLoginData(credentials) {
  const errors = {};
  const deptId = credentials.departmentId.trim();
  const engId = credentials.engineerId.trim();
  const password = credentials.password;

  if (!deptId) {
    errors.departmentId = 'Department ID is required.';
  } else if (!ID_PATTERN.test(deptId)) {
    errors.departmentId = 'Enter a valid alphanumeric Department ID.';
  }

  if (!engId) {
    errors.engineerId = 'Engineer ID is required.';
  } else if (!ID_PATTERN.test(engId)) {
    errors.engineerId = 'Enter a valid alphanumeric Engineer ID.';
  }

  if (!password) {
    errors.password = 'Password is required.';
  }

  return errors;
}

export default function EngineerLogin() {
  const { isAuthenticated, login } = useEngineerAuth();
  const { navigate } = useRouter();

  const [credentials, setCredentials] = useState({
    departmentId: '',
    engineerId: '',
    password: ''
  });
  const [errors, setErrors] = useState({});
  const [showPassword, setShowPassword] = useState(false);
  const [authAlert, setAuthAlert] = useState('');
  const [isVerifying, setIsVerifying] = useState(false);
  const submittingRef = useRef(false);

  useEffect(() => {
    if (isAuthenticated) {
      navigate('/engineer/dashboard', { replace: true });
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

    const validationErrors = validateEngineerLoginData(credentials);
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
      navigate('/engineer/dashboard', { replace: true });
    } catch (err) {
      if (err?.fieldErrors && Object.keys(err.fieldErrors).length > 0) {
        setErrors(err.fieldErrors);
      }
      // Preserve Department ID & Engineer ID; clear only password on failed sign-in
      setCredentials((prev) => ({ ...prev, password: '' }));
      setAuthAlert(err?.message || 'Invalid Department ID, Engineer ID, or Password.');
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
              <span>Civil Engineer</span>
              <span aria-hidden="true">/</span>
              <span aria-current="page">Engineer Login</span>
            </nav>

            <div className="admin-banner-row">
              <div className="admin-banner-title-group">
                <div className="admin-emblem">
                  <AdminUiIcon name="engineers" size={24} />
                </div>
                <div>
                  <span className="admin-module-tag">SRAMS Civil Engineer Portal</span>
                  <h1 className="admin-page-title">Civil Engineer Sign-In</h1>
                  <p className="admin-page-subtitle">
                    Authorized access for municipal Civil Engineers registered under an active
                    engineering department.
                  </p>
                </div>
              </div>

              <div className="admin-banner-links">
                <RouteLink to="/#login-as" className="btn btn-outline btn-sm">
                  Switch Role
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
                    <h2>Civil Engineer Authentication</h2>
                    <p>
                      Enter your Department ID, issued Engineer ID, and account password to access
                      your official engineer profile.
                    </p>
                  </div>

                  {authAlert && (
                    <div
                      className="login-alert-banner"
                      role="alert"
                      aria-live="assertive"
                      data-testid="engineer-login-alert"
                    >
                      <AdminUiIcon name="alert" size={18} />
                      <span>{authAlert}</span>
                    </div>
                  )}

                  <form className="admin-login-form" onSubmit={handleSubmit} noValidate>
                    {/* 1. Department ID */}
                    <div className="form-field">
                      <label htmlFor="eng-login-department-id" className="form-label">
                        Department ID <span className="required-mark">*</span>
                      </label>
                      <input
                        id="eng-login-department-id"
                        name="departmentId"
                        type="text"
                        autoComplete="organization"
                        placeholder="Enter Department ID"
                        className={`form-control ${errors.departmentId ? 'has-error' : ''}`}
                        value={credentials.departmentId}
                        onChange={(e) => handleChange('departmentId', e.target.value)}
                        aria-invalid={Boolean(errors.departmentId)}
                        aria-describedby={
                          errors.departmentId ? 'err-eng-login-dept' : undefined
                        }
                        required
                      />
                      {errors.departmentId && (
                        <p id="err-eng-login-dept" className="field-error" role="alert">
                          <AdminUiIcon name="alert" size={14} />
                          <span>{errors.departmentId}</span>
                        </p>
                      )}
                    </div>

                    {/* 2. Engineer ID */}
                    <div className="form-field">
                      <label htmlFor="eng-login-engineer-id" className="form-label">
                        Engineer ID <span className="required-mark">*</span>
                      </label>
                      <input
                        id="eng-login-engineer-id"
                        name="engineerId"
                        type="text"
                        autoComplete="username"
                        placeholder="Enter Engineer ID"
                        className={`form-control ${errors.engineerId ? 'has-error' : ''}`}
                        value={credentials.engineerId}
                        onChange={(e) => handleChange('engineerId', e.target.value)}
                        aria-invalid={Boolean(errors.engineerId)}
                        aria-describedby={
                          errors.engineerId ? 'err-eng-login-id' : undefined
                        }
                        required
                      />
                      {errors.engineerId && (
                        <p id="err-eng-login-id" className="field-error" role="alert">
                          <AdminUiIcon name="alert" size={14} />
                          <span>{errors.engineerId}</span>
                        </p>
                      )}
                    </div>

                    {/* 3. Password */}
                    <div className="form-field">
                      <label htmlFor="eng-login-password" className="form-label">
                        Password <span className="required-mark">*</span>
                      </label>
                      <div className="password-input-wrap">
                        <input
                          id="eng-login-password"
                          name="password"
                          type={showPassword ? 'text' : 'password'}
                          autoComplete="current-password"
                          placeholder="Enter account password"
                          className={`form-control has-toggle ${
                            errors.password ? 'has-error' : ''
                          }`}
                          value={credentials.password}
                          onChange={(e) => handleChange('password', e.target.value)}
                          aria-invalid={Boolean(errors.password)}
                          aria-describedby={
                            errors.password ? 'err-eng-login-password' : undefined
                          }
                          required
                        />
                        <button
                          type="button"
                          className="password-toggle-btn"
                          onClick={() => setShowPassword((prev) => !prev)}
                          aria-label={showPassword ? 'Hide password' : 'Show password'}
                          data-testid="engineer-password-toggle"
                        >
                          <AdminUiIcon name={showPassword ? 'eye-off' : 'eye'} size={18} />
                          <span>{showPassword ? 'Hide' : 'Show'}</span>
                        </button>
                      </div>
                      {errors.password && (
                        <p id="err-eng-login-password" className="field-error" role="alert">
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
                      data-testid="engineer-login-submit"
                    >
                      {isVerifying ? (
                        <span
                          className="inline-spinner inline-spinner-light"
                          aria-hidden="true"
                        />
                      ) : (
                        <AdminUiIcon name="shield" size={17} />
                      )}
                      <span>{isVerifying ? 'Verifying Credentials...' : 'Login'}</span>
                    </button>
                  </form>

                  <div className="admin-login-footer">
                    <span>Need your Engineer ID or password?</span>
                    <span className="text-muted">Contact your Primary Administrator</span>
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
              <strong>SRAMS</strong> &mdash; Municipal Civil Engineer Portal
            </span>
          </div>
          <div className="admin-footer-nav">
            <RouteLink to="/">Public Homepage</RouteLink>
            <RouteLink to="/admin/login">Administration Login</RouteLink>
          </div>
        </div>
      </footer>
    </div>
  );
}
