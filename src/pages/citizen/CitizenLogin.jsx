import React, { useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { RouteLink, useRouter } from '../../router.jsx';
import { useCitizenAuth } from '../../context/CitizenAuthContext.jsx';

export default function CitizenLogin() {
  const { navigate } = useRouter();
  const { login } = useCitizenAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login({ email, password });
      navigate('/citizen/dashboard', { replace: true });
    } catch (err) {
      setError(err?.message || 'Invalid email or password.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="app-shell admin-page-shell">
      <Navbar />
      <main className="admin-main">
        <section className="admin-content-section">
          <div className="container" style={{ maxWidth: '460px', margin: '0 auto' }}>
            <div className="admin-card" style={{ padding: '2rem' }}>
              <h1 style={{ fontSize: '1.5rem', marginBottom: '0.35rem' }}>Citizen Sign In</h1>
              <p style={{ color: 'var(--text-secondary)', marginBottom: '1.25rem' }}>
                Sign in with your registered citizen account to submit and track road complaints.
              </p>

              {error && (
                <div className="form-alert is-error" role="alert" style={{ marginBottom: '1rem' }}>
                  <span>{error}</span>
                </div>
              )}

              <form onSubmit={handleSubmit} noValidate>
                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-login-email">Email Address</label>
                  <input
                    id="cit-login-email"
                    type="email"
                    className="form-control"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </div>

                <div className="mb-4">
                  <label className="form-label" htmlFor="cit-login-pw">Password</label>
                  <input
                    id="cit-login-pw"
                    type="password"
                    className="form-control"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                </div>

                <button
                  type="submit"
                  className="btn btn-primary w-100"
                  disabled={submitting}
                >
                  {submitting ? 'Signing In...' : 'Sign In'}
                </button>
              </form>

              <p style={{ marginTop: '1.25rem', textAlign: 'center', fontSize: '0.92rem' }}>
                New to SRAMS? <RouteLink to="/citizen/register">Create a Citizen Account</RouteLink>
              </p>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
