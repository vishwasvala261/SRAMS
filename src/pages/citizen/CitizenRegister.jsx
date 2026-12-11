import React, { useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { RouteLink, useRouter } from '../../router.jsx';
import { useCitizenAuth } from '../../context/CitizenAuthContext.jsx';

export default function CitizenRegister() {
  const { navigate } = useRouter();
  const { register } = useCitizenAuth();

  const [form, setForm] = useState({
    full_name: '',
    email: '',
    mobile_number: '',
    password: '',
    confirm_password: ''
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});

  const update = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setFieldErrors((prev) => {
      if (!prev[key]) return prev;
      const next = { ...prev };
      delete next[key];
      return next;
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setFieldErrors({});
    if (form.password !== form.confirm_password) {
      setFieldErrors({ confirm_password: 'Passwords do not match.' });
      return;
    }
    setSubmitting(true);
    try {
      await register({
        full_name: form.full_name,
        email: form.email,
        mobile_number: form.mobile_number,
        password: form.password
      });
      navigate('/citizen/dashboard', { replace: true });
    } catch (err) {
      if (err?.fieldErrors && Object.keys(err.fieldErrors).length > 0) {
        setFieldErrors(err.fieldErrors);
      }
      setError(err?.message || 'Unable to register right now.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="app-shell admin-page-shell">
      <Navbar />
      <main className="admin-main">
        <section className="admin-content-section">
          <div className="container" style={{ maxWidth: '540px', margin: '0 auto' }}>
            <div className="admin-card" style={{ padding: '2rem' }}>
              <h1 style={{ fontSize: '1.5rem', marginBottom: '0.35rem' }}>Citizen Registration</h1>
              <p style={{ color: 'var(--text-secondary)', marginBottom: '1.25rem' }}>
                Create a registered citizen account to submit and track road complaints.
              </p>

              {error && (
                <div className="form-alert is-error" role="alert" style={{ marginBottom: '1rem' }}>
                  <span>{error}</span>
                </div>
              )}

              <form onSubmit={handleSubmit} noValidate>
                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-reg-name">Full Name</label>
                  <input
                    id="cit-reg-name"
                    type="text"
                    className={`form-control ${fieldErrors.full_name ? 'is-invalid' : ''}`}
                    value={form.full_name}
                    onChange={(e) => update('full_name', e.target.value)}
                    required
                  />
                  {fieldErrors.full_name && <div className="invalid-feedback">{fieldErrors.full_name}</div>}
                </div>

                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-reg-email">Email Address</label>
                  <input
                    id="cit-reg-email"
                    type="email"
                    className={`form-control ${fieldErrors.email ? 'is-invalid' : ''}`}
                    value={form.email}
                    onChange={(e) => update('email', e.target.value)}
                    required
                  />
                  {fieldErrors.email && <div className="invalid-feedback">{fieldErrors.email}</div>}
                </div>

                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-reg-mobile">Mobile Number</label>
                  <input
                    id="cit-reg-mobile"
                    type="tel"
                    className={`form-control ${fieldErrors.mobile_number ? 'is-invalid' : ''}`}
                    value={form.mobile_number}
                    onChange={(e) => update('mobile_number', e.target.value)}
                    required
                  />
                  {fieldErrors.mobile_number && <div className="invalid-feedback">{fieldErrors.mobile_number}</div>}
                </div>

                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-reg-pw">Password (min 8 characters)</label>
                  <input
                    id="cit-reg-pw"
                    type="password"
                    className={`form-control ${fieldErrors.password ? 'is-invalid' : ''}`}
                    value={form.password}
                    onChange={(e) => update('password', e.target.value)}
                    required
                  />
                  {fieldErrors.password && <div className="invalid-feedback">{fieldErrors.password}</div>}
                </div>

                <div className="mb-4">
                  <label className="form-label" htmlFor="cit-reg-cpw">Confirm Password</label>
                  <input
                    id="cit-reg-cpw"
                    type="password"
                    className={`form-control ${fieldErrors.confirm_password ? 'is-invalid' : ''}`}
                    value={form.confirm_password}
                    onChange={(e) => update('confirm_password', e.target.value)}
                    required
                  />
                  {fieldErrors.confirm_password && <div className="invalid-feedback">{fieldErrors.confirm_password}</div>}
                </div>

                <button
                  type="submit"
                  className="btn btn-primary w-100"
                  disabled={submitting}
                >
                  {submitting ? 'Creating Account...' : 'Register Citizen Account'}
                </button>
              </form>

              <p style={{ marginTop: '1.25rem', textAlign: 'center', fontSize: '0.92rem' }}>
                Already registered? <RouteLink to="/citizen/login">Sign in here</RouteLink>
              </p>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
