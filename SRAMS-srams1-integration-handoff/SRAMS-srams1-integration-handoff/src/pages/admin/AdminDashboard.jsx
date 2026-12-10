import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useRouter } from '../../router.jsx';
import DashboardSidebar from '../../components/admin/dashboard/DashboardSidebar.jsx';
import DashboardHeader from '../../components/admin/dashboard/DashboardHeader.jsx';
import DashboardMapWorkspace from '../../components/admin/dashboard/DashboardMapWorkspace.jsx';
import RepairPriorityPanel from '../../components/admin/dashboard/RepairPriorityPanel.jsx';
import RoadSummaryCards from '../../components/admin/dashboard/RoadSummaryCards.jsx';
import RoadDetailDrawer from '../../components/admin/dashboard/RoadDetailDrawer.jsx';
import { fetchDepartmentEngineers } from '../../services/engineerService.js';
import '../../styles/adminDashboard.css';

const CONDITION_LABEL = {
  green: 'Good',
  yellow: 'Fair',
  red: 'Poor',
  grey: 'Unassessed',
};

function mapMaintenancePriorityKey(rawPriority) {
  const norm = String(rawPriority || '').trim().toLowerCase();
  if (norm === 'critical' || norm === 'immediate') return 'immediate';
  if (norm === 'high') return 'high';
  if (norm === 'medium' || norm === 'moderate') return 'moderate';
  if (norm === 'low') return 'low';
  return null;
}

export default function AdminDashboard() {
  const { user, logout, clearLocalSession } = useAuth();
  const { navigate } = useRouter();

  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isPriorityCollapsed, setIsPriorityCollapsed] = useState(false);
  const [isDetailDrawerOpen, setIsDetailDrawerOpen] = useState(false);
  const [isSigningOut, setIsSigningOut] = useState(false);

  const [gisPrincipal, setGisPrincipal] = useState(null);
  const [assignedEngineers, setAssignedEngineers] = useState([]);
  const [gisSummary, setGisSummary] = useState(null);
  const [maintenanceItems, setMaintenanceItems] = useState([]);
  const [selectedSegmentDetail, setSelectedSegmentDetail] = useState(null);
  const [selectedSegmentReports, setSelectedSegmentReports] = useState([]);
  const [focusSegmentRequest, setFocusSegmentRequest] = useState(null);

  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth >= 768) {
        setIsMobileSidebarOpen(false);
      }
    };

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setIsMobileSidebarOpen(false);
      }
    };

    window.addEventListener('resize', handleResize);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      window.removeEventListener('resize', handleResize);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, []);

  useEffect(() => {
    if (!user?.department_id) {
      setGisPrincipal(null);
      setAssignedEngineers([]);
      return undefined;
    }

    let active = true;

    fetch('/api/v1/gis/principal', {
      method: 'GET',
      credentials: 'include',
      headers: { Accept: 'application/json' },
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((body) => {
        if (active && body?.success && body?.data?.principal) {
          setGisPrincipal(body.data.principal);
        }
      })
      .catch(() => {});

    fetchDepartmentEngineers()
      .then((items) => {
        if (!active || !Array.isArray(items)) return;
        setAssignedEngineers(
          items.map((eng) => ({
            ...eng,
            engineer_code: eng.engineer_code || eng.engineer_id,
          }))
        );
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, [user?.department_id, user?.administration_id]);

  const handleSegmentSelect = useCallback((detailData, reportsData) => {
    setSelectedSegmentDetail(detailData || null);
    setSelectedSegmentReports(Array.isArray(reportsData) ? reportsData : []);
    if (detailData?.segment) {
      setIsDetailDrawerOpen(true);
    }
  }, []);

  const handleMaintenanceLoaded = useCallback((res) => {
    setMaintenanceItems(Array.isArray(res?.items) ? res.items : []);
  }, []);

  const handleSelectPriorityRecord = useCallback((record) => {
    if (!record?.segmentId) return;
    setFocusSegmentRequest({ segmentId: record.segmentId, nonce: Date.now() });
    setIsDetailDrawerOpen(true);
  }, []);

  const priorityRecords = useMemo(() => {
    return maintenanceItems.map((item) => {
      const prioKey = mapMaintenancePriorityKey(item.new_priority || item.maintenance_priority);
      const condKey = String(item.segment_condition || item.new_condition || 'grey').toLowerCase();
      return {
        id: item.action_id || item.segment_id,
        segmentId: item.segment_id,
        roadName:
          item.road_name ||
          item.road_ref ||
          `Segment ${String(item.segment_id || '').slice(0, 8)}`,
        priority: prioKey || 'low',
        condition: CONDITION_LABEL[condKey] || 'Unassessed',
      };
    });
  }, [maintenanceItems]);

  const countsByPriority = useMemo(() => {
    if (maintenanceItems.length === 0) {
      return undefined;
    }
    const counts = { immediate: 0, high: 0, moderate: 0, low: 0 };
    maintenanceItems.forEach((item) => {
      const mapped = mapMaintenancePriorityKey(item.new_priority || item.maintenance_priority);
      if (mapped && Object.prototype.hasOwnProperty.call(counts, mapped)) {
        counts[mapped] += 1;
      }
    });
    return counts;
  }, [maintenanceItems]);

  const handleSessionExpired = useCallback(() => {
    clearLocalSession();
    navigate('/admin/login', { replace: true });
  }, [clearLocalSession, navigate]);

  if (!user) {
    return null;
  }

  const handleNavigateModule = (item) => {
    if (item?.path) {
      navigate(item.path);
    }
  };

  const handleOpenProfile = () => {
    navigate('/admin/portal');
  };

  const handleOpenAccountSettings = () => {
    navigate('/admin/portal#portal-account-heading');
  };

  const handleLogout = async () => {
    if (isSigningOut) return;
    setIsSigningOut(true);
    try {
      await logout();
      navigate('/admin/login', { replace: true });
    } finally {
      setIsSigningOut(false);
    }
  };

  return (
    <div className="srams-dashboard-shell" data-testid="admin-dashboard-shell">
      <DashboardSidebar
        user={user}
        activeItemId="dashboard"
        isCollapsed={isSidebarCollapsed}
        isMobileOpen={isMobileSidebarOpen}
        onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        onNavigateItem={handleNavigateModule}
        onOpenProfile={handleOpenProfile}
        onOpenAccountSettings={handleOpenAccountSettings}
      />

      <div className="srams-dashboard-main-column">
        <DashboardHeader
          title="Road Asset GIS &amp; Maintenance Operations"
          subtitle="Explore India-wide GIS road coverage, monitor active SRAMS jurisdictions, and coordinate road maintenance."
          user={user}
          isSigningOut={isSigningOut}
          onOpenMobileMenu={() => setIsMobileSidebarOpen(true)}
          onOpenProfile={handleOpenProfile}
          onOpenAccountSettings={handleOpenAccountSettings}
          onLogout={handleLogout}
        />

        <main className="srams-dashboard-content">
          <div
            className={`srams-primary-workspace-grid srams-gis-primary-grid ${
              isPriorityCollapsed ? 'is-priority-collapsed' : ''
            }`}
          >
            <DashboardMapWorkspace
              user={user}
              gisPrincipal={gisPrincipal}
              assignedEngineers={assignedEngineers}
              isPriorityCollapsed={isPriorityCollapsed}
              onTogglePriorityPanel={() => setIsPriorityCollapsed((prev) => !prev)}
              onSummaryLoaded={setGisSummary}
              onMaintenanceLoaded={handleMaintenanceLoaded}
              onSegmentSelect={handleSegmentSelect}
              focusSegmentRequest={focusSegmentRequest}
              onSessionExpired={handleSessionExpired}
            />
            <RepairPriorityPanel
              records={priorityRecords}
              onSelectRecord={handleSelectPriorityRecord}
              isCollapsed={isPriorityCollapsed}
              onToggleCollapse={() => setIsPriorityCollapsed(true)}
              authorizedJurisdiction={gisPrincipal?.governing_body_name || user?.governing_body || ''}
            />
          </div>

          <RoadSummaryCards countsByPriority={countsByPriority} gisSummary={gisSummary} />
        </main>
      </div>

      <RoadDetailDrawer
        isOpen={isDetailDrawerOpen}
        onClose={() => setIsDetailDrawerOpen(false)}
        detail={selectedSegmentDetail}
        reports={selectedSegmentReports}
        onScheduleInspection={() => navigate('/admin/inspections/new')}
      />
    </div>
  );
}
