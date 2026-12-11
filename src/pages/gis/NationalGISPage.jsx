import React, { useCallback, useEffect, useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { AdminUiIcon, SramsLogoIcon } from '../../components/Icons.jsx';
import { RouteLink } from '../../router.jsx';
import {
  clearAuthSession,
  fetchAuthenticatedAdmin,
  getActiveCsrfToken,
  getStoredAuthToken,
  listCivilEngineers,
  logoutAdministrator,
  logoutSession,
  verifyCurrentSession,
} from '../../services/authService.js';
import {
  fetchAuthenticatedEngineer,
  getActiveEngineerCsrfToken,
  logoutEngineer,
} from '../../services/engineerAuthService.js';
import { fetchDepartmentEngineers } from '../../services/engineerService.js';
import '../../../srams-gis/react/styles.css';
import { SramsGisWorkspace } from '../../../srams-gis/react/index.js';

export default function NationalGISPage() {
  const [authSession, setAuthSession] = useState(null);
  const [allActiveRegions, setAllActiveRegions] = useState([]);
  const [engineers, setEngineers] = useState([]);
  const [focusSegmentRequest, setFocusSegmentRequest] = useState(() => {
    if (typeof window === 'undefined') return null;
    const raw = new URLSearchParams(window.location.search).get('segment_id');
    const cleaned = raw ? raw.trim() : '';
    return cleaned ? { segmentId: cleaned } : null;
  });

  const handleSessionExpired = useCallback(() => {
    clearAuthSession();
    setAuthSession(null);
  }, []);

  const handleActiveRegionsChange = useCallback((regions) => {
    setAllActiveRegions(regions);
  }, []);

  const getUnifiedCsrfToken = useCallback(
    () => getActiveCsrfToken() || getActiveEngineerCsrfToken(),
    []
  );

  useEffect(() => {
    let active = true;
    (async () => {
      const bearerSession = await verifyCurrentSession().catch(() => null);
      if (bearerSession?.principal) {
        if (active) setAuthSession(bearerSession);
        return;
      }
      // Hydrate portal cookie sessions (/admin/login or /engineer/login) so staff auth is shared cleanly.
      await Promise.all([
        fetchAuthenticatedAdmin().catch(() => null),
        fetchAuthenticatedEngineer().catch(() => null),
      ]);
      const res = await fetch('/api/v1/gis/principal', {
        method: 'GET',
        credentials: 'include',
        headers: { Accept: 'application/json' },
      }).catch(() => null);
      if (!active) return;
      if (res && res.ok) {
        const body = await res.json().catch(() => null);
        if (body?.success && body?.data?.principal) {
          setAuthSession({
            token: null,
            auth_transport: 'cookie_session',
            principal: body.data.principal,
          });
          return;
        }
      }
      setAuthSession(null);
    })();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const p = authSession?.principal;
    if (!p?.department_id || p?.role_type === 'civil_engineer') {
      setEngineers([]);
      return;
    }
    if (authSession?.auth_transport === 'cookie_session') {
      fetchDepartmentEngineers()
        .then((items) => {
          setEngineers(
            (Array.isArray(items) ? items : []).map((eng) => ({
              ...eng,
              engineer_code: eng.engineer_code || eng.engineer_id,
            }))
          );
        })
        .catch(() => setEngineers([]));
      return;
    }
    listCivilEngineers().then(setEngineers).catch(() => setEngineers([]));
  }, [authSession]);

  const handleSignOut = async () => {
    const roleType = authSession?.principal?.role_type;
    if (authSession?.auth_transport === 'cookie_session') {
      if (roleType === 'civil_engineer') {
        await logoutEngineer().catch(() => {});
      } else {
        await logoutAdministrator().catch(() => {});
      }
    } else {
      await logoutSession().catch(() => {});
    }
    clearAuthSession();
    setAuthSession(null);
  };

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
                    onClick={handleSignOut}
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
              getCsrfToken={getUnifiedCsrfToken}
              credentials="include"
              authPrincipal={authSession?.principal || null}
              assignedEngineers={engineers}
              focusSegmentRequest={focusSegmentRequest}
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
