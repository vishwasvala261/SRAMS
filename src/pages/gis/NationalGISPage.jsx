import React, { useCallback, useEffect, useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { AdminUiIcon, SramsLogoIcon } from '../../components/Icons.jsx';
import { RouteLink } from '../../router.jsx';
import {
  clearAuthSession,
  getStoredAuthToken,
  listCivilEngineers,
  logoutSession,
  verifyCurrentSession,
} from '../../services/authService.js';
import '../../../srams-gis/react/styles.css';
import { SramsGisWorkspace } from '../../../srams-gis/react/index.js';

export default function NationalGISPage() {
  const [authSession, setAuthSession] = useState(null);
  const [allActiveRegions, setAllActiveRegions] = useState([]);
  const [engineers, setEngineers] = useState([]);

  const handleSessionExpired = useCallback(() => {
    clearAuthSession();
    setAuthSession(null);
  }, []);

  const handleActiveRegionsChange = useCallback((regions) => {
    setAllActiveRegions(regions);
  }, []);

  useEffect(() => {
    verifyCurrentSession()
      .then((verified) => setAuthSession(verified))
      .catch(() => setAuthSession(null));
  }, []);

  useEffect(() => {
    const p = authSession?.principal;
    if (p?.department_id && p?.role_type !== 'civil_engineer') {
      listCivilEngineers().then(setEngineers).catch(() => setEngineers([]));
    } else {
      setEngineers([]);
    }
  }, [authSession?.principal]);

  return (
    <div className="app-shell gis-page-shell">
      <Navbar />

      <main className="gis-main">
        <section className="admin-banner gis-banner">
          <div className="container">
            <nav className="breadcrumb" aria-label="Breadcrumb">
              <RouteLink to="/">Home</RouteLink>
              <span aria-hidden="true">/</span>
              <span aria-current="page">National GIS Platform</span>
            </nav>

            <div className="admin-banner-row">
              <div className="admin-banner-title-group">
                <div className="admin-emblem">
                  <AdminUiIcon name="department" size={24} />
                </div>
                <div>
                  <span className="admin-module-tag">
                    Pan-India Geographic Coverage &bull; Regional SRAMS Intelligence
                  </span>
                  <h1 className="admin-page-title">SRAMS National Road Asset GIS</h1>
                  <p className="admin-page-subtitle">
                    Navigate all mapped Indian States, Union Territories, Districts, and
                    Municipalities. SRAMS road intelligence and health grading activate per onboarded
                    municipality
                    {allActiveRegions.length
                      ? ` (${allActiveRegions.map((r) => r.region_name).join(', ')})`
                      : ''}
                    .
                  </p>
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                {authSession?.principal ? (
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    onClick={async () => {
                      await logoutSession();
                      setAuthSession(null);
                    }}
                  >
                    Sign Out (
                    {authSession.principal.role_type === 'civil_engineer'
                      ? authSession.principal.engineer_code
                      : authSession.principal.administration_id}
                    )
                  </button>
                ) : (
                  <>
                    <RouteLink to="/admin/login" className="btn btn-outline btn-sm">
                      Admin Sign-In
                    </RouteLink>
                    <RouteLink to="/engineer/login" className="btn btn-outline btn-sm">
                      Civil Engineer Sign-In
                    </RouteLink>
                  </>
                )}
              </div>
            </div>
          </div>
        </section>

        <section className="gis-workspace-section">
          <div className="container">
            <SramsGisWorkspace
              apiBaseUrl="/api/v1"
              getAuthToken={getStoredAuthToken}
              authPrincipal={authSession?.principal || null}
              assignedEngineers={engineers}
              onSessionExpired={handleSessionExpired}
              onActiveRegionsChange={handleActiveRegionsChange}
            />
          </div>
        </section>
      </main>

      <footer className="admin-compact-footer">
        <div className="container admin-compact-footer-inner">
          <div className="admin-footer-brand">
            <SramsLogoIcon />
            <span>
              <strong>SRAMS</strong> &mdash; Pan-India National GIS Architecture
            </span>
          </div>
          <div className="admin-footer-nav">
            <RouteLink to="/">Public Homepage</RouteLink>
            <RouteLink to="/admin/register">Department Registration</RouteLink>
            <RouteLink to="/admin/login">Administration Login</RouteLink>
          </div>
        </div>
      </footer>
    </div>
  );
}
