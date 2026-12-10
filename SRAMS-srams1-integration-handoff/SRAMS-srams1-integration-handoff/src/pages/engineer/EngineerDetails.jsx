import React, { useCallback, useEffect, useState } from 'react';
import { AdminUiIcon } from '../../components/Icons.jsx';
import { useEngineerAuth } from '../../context/EngineerAuthContext.jsx';
import { useRouter } from '../../router.jsx';
import { fetchEngineerDetails } from '../../services/engineerAuthService.js';
import { formatDisplayDate } from '../../components/admin/engineers/EngineerListTable.jsx';
import EngineerPortalShell from '../../components/engineer/portal/EngineerPortalShell.jsx';

export default function EngineerDetails() {
  const { engineer: sessionEngineer, clearLocalSession } = useEngineerAuth();
  const { navigate } = useRouter();

  const [details, setDetails] = useState(sessionEngineer);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  const loadProfile = useCallback(async () => {
    setIsLoading(true);
    setLoadError('');
    try {
      const result = await fetchEngineerDetails();
      setDetails(result.engineer);
    } catch (err) {
      if (err?.status === 401 || err?.status === 403) {
        clearLocalSession();
        navigate('/engineer/login', { replace: true });
        return;
      }
      setLoadError(
        err?.message || 'Unable to load your profile details right now. Please try again.'
      );
    } finally {
      setIsLoading(false);
    }
  }, [clearLocalSession, navigate]);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  const activeEngineer = details || sessionEngineer;
  if (!activeEngineer) {
    return null;
  }

  return (
    <EngineerPortalShell
      activeItemId="my-profile"
      title="My Profile"
      subtitle="Verified personal and departmental service details."
    >
      <div className="srams-eng-dashboard-stack" data-testid="engineer-details-page">
        <div className="portal-welcome-bar mb-0">
          <div className="portal-welcome-icon" aria-hidden="true">
            <AdminUiIcon name="user" size={22} />
          </div>
          <div className="eng-welcome-copy flex-grow-1">
            <h2>{activeEngineer.full_name}</h2>
            <p>
              <strong>{activeEngineer.designation || 'Civil Engineer'}</strong> &bull;{' '}
              {activeEngineer.department_name}
            </p>
          </div>
          <div className="eng-id-banner-pill" data-testid="engineer-details-id">
            <span className="eng-id-banner-label">Engineer ID</span>
            <strong className="reg-id-value">{activeEngineer.engineer_id}</strong>
          </div>
        </div>

        {loadError && (
          <div className="login-alert-banner mb-0" role="alert">
            <AdminUiIcon name="alert" size={18} />
            <span>{loadError}</span>
          </div>
        )}

        {isLoading && !details ? (
          <div className="auth-checking-card" role="status" aria-live="polite">
            <span className="inline-spinner" aria-hidden="true" />
            <span>Loading engineer details...</span>
          </div>
        ) : (
          <div className="row g-3 g-lg-4">
            {/* Personal Details Card */}
            <div className="col-12 col-lg-6 d-flex">
              <section
                className="portal-card w-100 h-100"
                aria-labelledby="eng-personal-heading"
                data-testid="engineer-personal-details"
              >
                <div className="portal-card-head">
                  <h3 id="eng-personal-heading">Personal Details</h3>
                  <span className="portal-status-pill">Verified Profile</span>
                </div>

                <dl className="row g-3 mb-0 p-3 portal-dl">
                  <div className="col-12 col-sm-6">
                    <dt>Full Name</dt>
                    <dd data-testid="eng-detail-full-name">
                      {activeEngineer.full_name || 'Not available'}
                    </dd>
                  </div>
                  <div className="col-12 col-sm-6">
                    <dt>Engineer ID</dt>
                    <dd className="reg-id-value" data-testid="eng-detail-engineer-id">
                      {activeEngineer.engineer_id || 'Not available'}
                    </dd>
                  </div>
                  <div className="col-12 col-sm-6">
                    <dt>Date of Birth</dt>
                    <dd data-testid="eng-detail-dob">
                      {activeEngineer.date_of_birth
                        ? formatDisplayDate(activeEngineer.date_of_birth)
                        : 'Not available'}
                    </dd>
                  </div>
                  <div className="col-12 col-sm-6">
                    <dt>Mobile Number</dt>
                    <dd data-testid="eng-detail-mobile">
                      {activeEngineer.mobile_number || 'Not available'}
                    </dd>
                  </div>
                  <div className="col-12">
                    <dt>Email Address</dt>
                    <dd data-testid="eng-detail-email">
                      {activeEngineer.email || 'Not available'}
                    </dd>
                  </div>
                </dl>
              </section>
            </div>

            {/* Professional Details Card */}
            <div className="col-12 col-lg-6 d-flex">
              <section
                className="portal-card w-100 h-100"
                aria-labelledby="eng-professional-heading"
                data-testid="engineer-professional-details"
              >
                <div className="portal-card-head">
                  <h3 id="eng-professional-heading">Professional Details</h3>
                  <span className="portal-role-badge is-primary-role">
                    {activeEngineer.designation || 'Civil Engineer'}
                  </span>
                </div>

                <dl className="row g-3 mb-0 p-3 portal-dl">
                  <div className="col-12 col-sm-6">
                    <dt>Department Name</dt>
                    <dd data-testid="eng-detail-department-name">
                      {activeEngineer.department_name || 'Not available'}
                    </dd>
                  </div>
                  <div className="col-12 col-sm-6">
                    <dt>Department ID</dt>
                    <dd className="reg-id-value" data-testid="eng-detail-department-id">
                      {activeEngineer.department_id || 'Not available'}
                    </dd>
                  </div>
                  <div className="col-12 col-sm-6">
                    <dt>State</dt>
                    <dd data-testid="eng-detail-state">
                      {activeEngineer.state || 'Not available'}
                    </dd>
                  </div>
                  <div className="col-12 col-sm-6">
                    <dt>District</dt>
                    <dd data-testid="eng-detail-district">
                      {activeEngineer.district || 'Not available'}
                    </dd>
                  </div>
                  <div className="col-12 col-sm-6">
                    <dt>Designation</dt>
                    <dd data-testid="eng-detail-designation">
                      {activeEngineer.designation || 'Civil Engineer'}
                    </dd>
                  </div>
                  <div className="col-12 col-sm-6">
                    <dt>Joining Date</dt>
                    <dd data-testid="eng-detail-joining-date">
                      {activeEngineer.joining_date
                        ? formatDisplayDate(activeEngineer.joining_date)
                        : 'Not available'}
                    </dd>
                  </div>
                  <div className="col-12">
                    <dt>Qualification</dt>
                    <dd data-testid="eng-detail-qualification">
                      {activeEngineer.qualification || 'Not available'}
                    </dd>
                  </div>
                </dl>
              </section>
            </div>
          </div>
        )}
      </div>
    </EngineerPortalShell>
  );
}
