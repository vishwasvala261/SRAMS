import React, { useCallback, useEffect, useReducer, useState } from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useRouter } from '../../router.jsx';
import DashboardSidebar from '../../components/admin/dashboard/DashboardSidebar.jsx';
import DashboardHeader from '../../components/admin/dashboard/DashboardHeader.jsx';
import DashboardMapWorkspace from '../../components/admin/dashboard/DashboardMapWorkspace.jsx';
import RepairPriorityPanel from '../../components/admin/dashboard/RepairPriorityPanel.jsx';
import RoadSummaryCards from '../../components/admin/dashboard/RoadSummaryCards.jsx';
import RoadDetailDrawer from '../../components/admin/dashboard/RoadDetailDrawer.jsx';
import { fetchRoadSegmentDetail, sramsGisClient } from '../../services/gisService.js';
import { getStoredAuthToken } from '../../services/authService.js';
import {
  createTileRuntimeState,
  reduceTileRuntimeEvent,
  resolveTileProviderConfig,
} from '../../../srams-gis/core/tileProvider.ts';
import '../../styles/adminDashboard.css';

export default function AdminDashboard() {
  const { user, logout } = useAuth();
  const { navigate } = useRouter();

  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isDetailDrawerOpen, setIsDetailDrawerOpen] = useState(false);
  const [isSigningOut, setIsSigningOut] = useState(false);

  const [gisContext, setGisContext] = useState(null);
  const [gisLoading, setGisLoading] = useState(true);
  const [gisError, setGisError] = useState('');
  const [selectedSegmentFeature, setSelectedSegmentFeature] = useState(null);
  const [tileState, dispatchTile] = useReducer(
    reduceTileRuntimeEvent,
    null,
    () => createTileRuntimeState(resolveTileProviderConfig())
  );

  useEffect(() => {
    let active = true;
    const token = getStoredAuthToken();
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    setGisLoading(true);
    fetch('/api/v1/gis/principal', { credentials: 'include', headers })
      .then((res) => res.json().then((body) => ({ ok: res.ok, body })))
      .then(({ ok, body }) => {
        if (!active) return;
        if (ok && body?.success && body?.data?.gis_context) {
          setGisContext(body.data.gis_context);
          setGisError('');
        } else {
          setGisContext({ gis_configured: false, initial_viewport: null });
          setGisError(body?.error?.message || '');
        }
      })
      .catch(() => {
        if (!active) return;
        setGisContext({ gis_configured: false, initial_viewport: null });
        setGisError('Unable to load department GIS configuration.');
      })
      .finally(() => {
        if (active) setGisLoading(false);
      });
    return () => {
      active = false;
    };
  }, [user?.department_id]);

  const handleSelectSegment = useCallback(async (segmentId) => {
    if (!segmentId) return;
    try {
      const detail = await fetchRoadSegmentDetail(segmentId);
      if (detail?.segment) {
        setSelectedSegmentFeature(detail.segment);
        setIsDetailDrawerOpen(true);
      }
    } catch {
      // ignore transient segment fetch error
    }
  }, []);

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
          title="Road Condition & Maintenance Priority Dashboard"
          subtitle="Monitor road conditions and maintenance priorities across your jurisdiction."
          user={user}
          notifications={[]}
          isSigningOut={isSigningOut}
          onOpenMobileMenu={() => setIsMobileSidebarOpen(true)}
          onOpenProfile={handleOpenProfile}
          onOpenAccountSettings={handleOpenAccountSettings}
          onLogout={handleLogout}
        />

        <main className="srams-dashboard-content">
          <div className="srams-primary-workspace-grid">
            <DashboardMapWorkspace
              gisClient={sramsGisClient}
              gisContext={gisContext}
              gisLoading={gisLoading}
              gisError={gisError}
              tileState={tileState}
              selectedSegmentFeature={selectedSegmentFeature}
              onSelectSegment={handleSelectSegment}
              onTileLoad={() => dispatchTile({ type: 'TILE_LOAD' })}
              onTileError={(err) => dispatchTile({ type: 'TILE_ERROR', error: err })}
            />
            <RepairPriorityPanel records={[]} />
          </div>

          <RoadSummaryCards />
        </main>
      </div>

      <RoadDetailDrawer
        isOpen={isDetailDrawerOpen}
        onClose={() => setIsDetailDrawerOpen(false)}
      />
    </div>
  );
}
