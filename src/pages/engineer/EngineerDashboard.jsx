import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AdminUiIcon } from '../../components/Icons.jsx';
import { useEngineerAuth } from '../../context/EngineerAuthContext.jsx';
import { useRouter } from '../../router.jsx';
import EngineerPortalShell from '../../components/engineer/portal/EngineerPortalShell.jsx';
import EngineerWorkOverview from '../../components/engineer/portal/EngineerWorkOverview.jsx';
import EngineerQuickActions from '../../components/engineer/portal/EngineerQuickActions.jsx';
import UpcomingInspectionsPanel from '../../components/engineer/portal/UpcomingInspectionsPanel.jsx';
import RecentActivityPanel from '../../components/engineer/portal/RecentActivityPanel.jsx';
import NotificationsPreviewPanel from '../../components/engineer/portal/NotificationsPreviewPanel.jsx';
import {
  listEngineerAssignments,
  startEngineerAssignment
} from '../../services/assignmentService.js';
import { listEngineerInspections } from '../../services/inspectionService.js';
import { listEngineerNotifications } from '../../services/notificationService.js';

export default function EngineerDashboard() {
  const { engineer } = useEngineerAuth();
  const { navigate } = useRouter();

  const [assignments, setAssignments] = useState([]);
  const [reports, setReports] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [startingId, setStartingId] = useState('');
  const [actionError, setActionError] = useState('');

  const loadDashboardData = useCallback(async () => {
    const [asgnRes, inspRes, notifRes] = await Promise.allSettled([
      listEngineerAssignments(),
      listEngineerInspections(),
      listEngineerNotifications()
    ]);

    if (asgnRes.status === 'fulfilled' && Array.isArray(asgnRes.value)) {
      setAssignments(asgnRes.value);
    }
    if (inspRes.status === 'fulfilled' && Array.isArray(inspRes.value)) {
      setReports(inspRes.value);
    }
    if (notifRes.status === 'fulfilled' && Array.isArray(notifRes.value?.notifications)) {
      setNotifications(notifRes.value.notifications);
    }
  }, []);

  useEffect(() => {
    if (engineer?.engineer_id) {
      loadDashboardData();
    }
  }, [engineer?.engineer_id, loadDashboardData]);

  const activeAssignments = useMemo(
    () => assignments.filter((a) => a.status === 'Pending'),
    [assignments]
  );

  const stats = useMemo(
    () => ({
      assignedInspections: assignments.length,
      pendingInspections: activeAssignments.length,
      submittedReports: reports.filter((r) => r.status === 'SUBMITTED').length
    }),
    [assignments.length, activeAssignments.length, reports]
  );

  const recentActivities = useMemo(() => {
    const items = [];
    notifications.slice(0, 4).forEach((note) => {
      items.push({
        id: note.notification_id,
        title: note.title,
        detail: note.message,
        timestamp: note.timestamp
      });
    });
    return items;
  }, [notifications]);

  const handleStartAssignment = async (item) => {
    if (!item?.assignment_id || startingId) return;
    setStartingId(item.assignment_id);
    setActionError('');
    try {
      const started = await startEngineerAssignment(item.assignment_id);
      const query = started.active_draft_id
        ? `?assignment=${encodeURIComponent(started.assignment_id)}&draft=${encodeURIComponent(
            started.active_draft_id
          )}`
        : `?assignment=${encodeURIComponent(started.assignment_id)}`;
      navigate(`/engineer/inspections/form${query}`);
    } catch (err) {
      setActionError(err?.message || 'Unable to start this inspection right now.');
    } finally {
      setStartingId('');
    }
  };

  if (!engineer) {
    return null;
  }

  return (
    <EngineerPortalShell
      activeItemId="home"
      title="Engineer Home Dashboard"
      subtitle="Field operations workspace for your assigned department."
    >
      <div className="srams-eng-dashboard-stack" data-testid="engineer-dashboard-page">
        {/* Welcome Banner */}
        <section
          className="srams-eng-welcome-card"
          aria-labelledby="eng-dashboard-welcome-heading"
          data-testid="engineer-welcome-section"
        >
          <div className="srams-eng-welcome-left">
            <div className="portal-welcome-icon" aria-hidden="true">
              <AdminUiIcon name="engineers" size={22} />
            </div>
            <div className="srams-eng-welcome-copy">
              <div className="srams-eng-welcome-badges">
                <span className="portal-role-badge is-primary-role">
                  {engineer.designation || 'Civil Engineer'}
                </span>
                {engineer.engineer_id && (
                  <span className="srams-eng-id-chip" data-testid="dashboard-engineer-id">
                    {engineer.engineer_id}
                  </span>
                )}
              </div>
              <h2 id="eng-dashboard-welcome-heading">Welcome, {engineer.full_name}</h2>
              <p className="srams-eng-welcome-dept">
                {engineer.department_name}
                {engineer.district || engineer.state
                  ? ` • ${[engineer.district, engineer.state].filter(Boolean).join(', ')}`
                  : ''}
              </p>
              <p className="srams-eng-welcome-sub">Here is your field operations overview.</p>
            </div>
          </div>

          <div className="srams-eng-welcome-actions">
            <button
              type="button"
              className="btn btn-outline btn-sm"
              onClick={() => navigate('/engineer/profile')}
              data-testid="welcome-view-profile-btn"
            >
              <AdminUiIcon name="user" size={16} />
              <span>My Profile</span>
            </button>
          </div>
        </section>

        {actionError && (
          <div className="form-alert is-error" role="alert">
            <AdminUiIcon name="alert" size={18} />
            <span>{actionError}</span>
          </div>
        )}

        {/* Work Overview Cards */}
        <EngineerWorkOverview stats={stats} />

        {/* Quick Actions */}
        <EngineerQuickActions
          onNewInspection={() => navigate('/engineer/inspections/new')}
          onViewInspections={() => navigate('/engineer/inspections')}
        />

        {/* Upcoming & Pending Inspections (Full Width) */}
        <UpcomingInspectionsPanel
          inspections={activeAssignments}
          startingId={startingId}
          onStartInspection={handleStartAssignment}
          onViewAll={() => navigate('/engineer/inspections')}
        />

        {/* Recent Activity & Notifications (Equal Two-Column Row) */}
        <div className="srams-eng-secondary-panels-grid">
          <RecentActivityPanel activities={recentActivities} />
          <NotificationsPreviewPanel
            notifications={notifications}
            onViewAll={() => navigate('/engineer/notifications')}
          />
        </div>
      </div>
    </EngineerPortalShell>
  );
}
