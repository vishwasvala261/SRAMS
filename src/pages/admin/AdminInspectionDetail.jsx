import React, { useCallback, useEffect, useState } from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useRouter } from '../../router.jsx';
import DashboardSidebar from '../../components/admin/dashboard/DashboardSidebar.jsx';
import DashboardHeader from '../../components/admin/dashboard/DashboardHeader.jsx';
import InspectionDetailReport from '../../components/inspections/InspectionDetailReport.jsx';
import { fetchAdminInspection } from '../../services/inspectionService.js';
import { getInspectionReturnPath } from '../../utils/inspectionNavigation.js';
import '../../styles/adminDashboard.css';

export default function AdminInspectionDetail({ inspectionId }) {
  const { user, logout } = useAuth();
  const { navigate } = useRouter();

  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isSigningOut, setIsSigningOut] = useState(false);

  const [inspection, setInspection] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadInspection = useCallback(async () => {
    if (!inspectionId) return;
    setLoading(true);
    setError('');
    try {
      const record = await fetchAdminInspection(inspectionId);
      setInspection(record);
    } catch (err) {
      setInspection(null);
      setError(err?.message || 'Unable to load inspection details right now.');
    } finally {
      setLoading(false);
    }
  }, [inspectionId]);

  useEffect(() => {
    if (user?.department_id) {
      loadInspection();
    }
  }, [user?.department_id, loadInspection]);

  if (!user) return null;

  const handleBack = () => {
    navigate(getInspectionReturnPath('admin', '/admin/inspections'));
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
    <div className="srams-dashboard-shell" data-testid="admin-inspection-detail-shell">
      <DashboardSidebar
        user={user}
        activeItemId="inspections"
        isCollapsed={isSidebarCollapsed}
        isMobileOpen={isMobileSidebarOpen}
        onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        onNavigateItem={(item) => item?.path && navigate(item.path)}
        onOpenProfile={() => navigate('/admin/portal')}
        onOpenAccountSettings={() => navigate('/admin/portal#portal-account-heading')}
      />

      <div className="srams-dashboard-main-column">
        <DashboardHeader
          title="Inspection Report Details"
          subtitle="Complete submitted field inspection record, photographic evidence, and assessment summary."
          user={user}
          isSigningOut={isSigningOut}
          onOpenMobileMenu={() => setIsMobileSidebarOpen(true)}
          onOpenProfile={() => navigate('/admin/portal')}
          onOpenAccountSettings={() => navigate('/admin/portal#portal-account-heading')}
          onLogout={handleLogout}
        />

        <main className="srams-dashboard-content srams-asgn-workspace">
          <InspectionDetailReport
            inspection={inspection}
            loading={loading}
            error={error}
            backLabel="Back to Inspection Management"
            onBack={handleBack}
            onRetry={loadInspection}
          />
        </main>
      </div>
    </div>
  );
}
