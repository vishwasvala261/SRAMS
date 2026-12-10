import React, { useEffect, useState } from 'react';
import { SramsGisWorkspace } from '../../react/index.js';
import {
  AUTH_ROLE_CAPABILITIES,
  defaultAuthClient,
} from '../../core/authClient.ts';

export default function DemoApp() {
  const [authSession, setAuthSession] = useState(null);
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [loginRole, setLoginRole] = useState('administration');
  const [credentials, setCredentials] = useState({
    departmentId: '',
    administrationId: '',
    engineerIdentifier: '',
    password: '',
  });
  const [authError, setAuthError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [activeRegionsCount, setActiveRegionsCount] = useState(0);
  const [engineers, setEngineers] = useState([]);

  useEffect(() => {
    defaultAuthClient
      .verifyCurrentSession()
      .then((verified) => setAuthSession(verified))
      .catch(() => setAuthSession(null));
  }, []);

  useEffect(() => {
    const p = authSession?.principal;
    if (p?.department_id && p?.role_type !== 'civil_engineer') {
      defaultAuthClient.listCivilEngineers().then(setEngineers).catch(() => setEngineers([]));
    } else {
      setEngineers([]);
    }
  }, [authSession?.principal]);

  const handleLogin = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setAuthError('');
    try {
      const session =
        loginRole === 'civil_engineer'
          ? await defaultAuthClient.loginCivilEngineer({
              identifier: credentials.engineerIdentifier,
              password: credentials.password,
            })
          : await defaultAuthClient.loginDepartmentAdmin({
              departmentId: credentials.departmentId,
              administrationId: credentials.administrationId,
              password: credentials.password,
            });
      setAuthSession(session);
      setCredentials((prev) => ({ ...prev, password: '' }));
      setShowAuthModal(false);
    } catch (err) {
      setAuthError(err.message || 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const principal = authSession?.principal || null;
  const principalLabel = principal
    ? principal.role_type === 'civil_engineer'
      ? principal.engineer_code
      : principal.administration_id
    : '';

  return (
    <div className="gis-demo-shell">
      <header className="gis-demo-header">
        <div className="gis-demo-container gis-demo-header-row">
          <div>
            <span className="gis-demo-tag">Independent srams-gis Product Demo (Port 5174)</span>
            <h1>SRAMS Pan-India GIS Module</h1>
            <p>
              Standalone GIS workspace backed directly by the SRAMS Flask + MySQL API without launching the main website. Active SRAMS municipalities: {activeRegionsCount}.
            </p>
          </div>
          <div className="gis-demo-actions">
            {principal ? (
              <button
                type="button"
                className="gis-btn gis-btn-outline gis-btn-sm"
                onClick={async () => {
                  await defaultAuthClient.logoutSession();
                  setAuthSession(null);
                }}
              >
                Sign Out ({principalLabel})
              </button>
            ) : (
              <button
                type="button"
                className="gis-btn gis-btn-primary gis-btn-sm"
                onClick={() => setShowAuthModal((v) => !v)}
              >
                {showAuthModal ? 'Close Staff Sign-In' : 'Staff Sign-In (Admin / Engineer)'}
              </button>
            )}
          </div>
        </div>

        {showAuthModal && !principal && (
          <div className="gis-demo-container">
            <form className="gis-demo-auth-box" onSubmit={handleLogin}>
              <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center' }}>
                <strong>Genuine SRAMS Staff Authentication</strong>
                <div style={{ display: 'flex', gap: '0.4rem' }}>
                  <button
                    type="button"
                    className={`gis-btn gis-btn-sm ${loginRole === 'administration' ? 'gis-btn-primary' : 'gis-btn-outline'}`}
                    onClick={() => {
                      setLoginRole('administration');
                      setAuthError('');
                    }}
                  >
                    Department Admin
                  </button>
                  <button
                    type="button"
                    className={`gis-btn gis-btn-sm ${loginRole === 'civil_engineer' ? 'gis-btn-teal' : 'gis-btn-outline'}`}
                    onClick={() => {
                      setLoginRole('civil_engineer');
                      setAuthError('');
                    }}
                  >
                    Civil Engineer
                  </button>
                </div>
              </div>
              <p className="gis-muted-note">
                Capabilities: Administration = {AUTH_ROLE_CAPABILITIES.ADMINISTRATION.status}; Civil Engineer = {AUTH_ROLE_CAPABILITIES.CIVIL_ENGINEER.status}; Citizen = {AUTH_ROLE_CAPABILITIES.CITIZEN.status}.
              </p>
              <div className="gis-demo-auth-fields">
                {loginRole === 'administration' ? (
                  <>
                    <input
                      type="text"
                      className="gis-input"
                      placeholder="Department ID"
                      value={credentials.departmentId}
                      onChange={(e) => setCredentials((p) => ({ ...p, departmentId: e.target.value }))}
                      required
                    />
                    <input
                      type="text"
                      className="gis-input"
                      placeholder="Administration ID"
                      value={credentials.administrationId}
                      onChange={(e) => setCredentials((p) => ({ ...p, administrationId: e.target.value }))}
                      required
                    />
                  </>
                ) : (
                  <input
                    type="text"
                    className="gis-input"
                    placeholder="Engineer Code (ENG-...) or Email"
                    value={credentials.engineerIdentifier}
                    onChange={(e) => setCredentials((p) => ({ ...p, engineerIdentifier: e.target.value }))}
                    required
                  />
                )}
                <input
                  type="password"
                  className="gis-input"
                  placeholder="Password"
                  value={credentials.password}
                  onChange={(e) => setCredentials((p) => ({ ...p, password: e.target.value }))}
                  required
                />
                <button type="submit" className="gis-btn gis-btn-primary gis-btn-sm" disabled={submitting}>
                  {submitting ? 'Verifying...' : 'Sign In'}
                </button>
              </div>
              {authError && <p className="gis-field-error">{authError}</p>}
            </form>
          </div>
        )}
      </header>

      <main className="gis-demo-main">
        <div className="gis-demo-container">
          <SramsGisWorkspace
            apiBaseUrl="/api/v1"
            getAuthToken={React.useCallback(() => defaultAuthClient.getStoredAuthToken(), [])}
            authPrincipal={principal}
            assignedEngineers={engineers}
            onSessionExpired={React.useCallback(() => {
              defaultAuthClient.clearAuthSession();
              setAuthSession(null);
            }, [])}
            onActiveRegionsChange={React.useCallback((regs) => setActiveRegionsCount(regs.length), [])}
          />
        </div>
      </main>
    </div>
  );
}
