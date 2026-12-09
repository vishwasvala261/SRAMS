import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useRouter } from '../../router.jsx';
import DashboardSidebar from '../../components/admin/dashboard/DashboardSidebar.jsx';
import DashboardHeader from '../../components/admin/dashboard/DashboardHeader.jsx';
import { AdminUiIcon } from '../../components/Icons.jsx';
import AddEngineerForm, {
  INITIAL_ENGINEER_FORM,
  OTHER_QUALIFICATION_OPTION,
  validateEngineerForm
} from '../../components/admin/engineers/AddEngineerForm.jsx';
import EngineerCreationSuccess from '../../components/admin/engineers/EngineerCreationSuccess.jsx';
import EngineerListTable from '../../components/admin/engineers/EngineerListTable.jsx';
import {
  createCivilEngineer,
  fetchDepartmentEngineers
} from '../../services/engineerService.js';
import '../../styles/adminDashboard.css';

export default function EngineerManagement() {
  const { user, logout } = useAuth();
  const { navigate } = useRouter();

  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isSigningOut, setIsSigningOut] = useState(false);

  // Views: 'list' | 'create' | 'success'
  const [activeView, setActiveView] = useState('list');
  const [engineers, setEngineers] = useState([]);
  const [isLoadingEngineers, setIsLoadingEngineers] = useState(true);
  const [loadError, setLoadError] = useState('');

  const [formData, setFormData] = useState(INITIAL_ENGINEER_FORM);
  const [formErrors, setFormErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [creationResult, setCreationResult] = useState(null);
  const submittingRef = useRef(false);

  const isPrimaryAdmin = Boolean(user?.role === 'Primary Admin' && user?.admin_number === 1);

  const loadEngineers = useCallback(async () => {
    setIsLoadingEngineers(true);
    setLoadError('');
    try {
      const items = await fetchDepartmentEngineers();
      setEngineers(items);
    } catch (err) {
      setLoadError(
        err?.message || 'Unable to load engineers right now. Please try again.'
      );
    } finally {
      setIsLoadingEngineers(false);
    }
  }, []);

  useEffect(() => {
    if (user?.department_id) {
      loadEngineers();
    }
  }, [user?.department_id, loadEngineers]);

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

  const clearCreationState = () => {
    setCreationResult(null);
    setFormData(INITIAL_ENGINEER_FORM);
    setFormErrors({});
    setSubmitError('');
  };

  const handleNavigateModule = (item) => {
    if (item?.id === 'engineer-management') {
      clearCreationState();
      setActiveView('list');
      return;
    }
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
      clearCreationState();
      await logout();
      navigate('/admin/login', { replace: true });
    } finally {
      setIsSigningOut(false);
    }
  };

  const handleOpenCreateForm = () => {
    if (!isPrimaryAdmin) return;
    clearCreationState();
    setActiveView('create');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleCancelCreate = () => {
    clearCreationState();
    setActiveView('list');
  };

  const handleFieldChange = (field, value) => {
    setSubmitError('');
    setFormData((prev) => {
      const next = { ...prev, [field]: value };
      if (field === 'qualification' && value !== OTHER_QUALIFICATION_OPTION) {
        next.otherQualification = '';
      }
      return next;
    });
    setFormErrors((prev) => {
      if (!prev[field] && !(field === 'qualification' && prev.otherQualification)) {
        return prev;
      }
      const nextErrors = { ...prev, [field]: '' };
      if (field === 'qualification') {
        nextErrors.otherQualification = '';
      }
      return nextErrors;
    });
  };

  const handleSubmitEngineer = async (event) => {
    event.preventDefault();
    if (submittingRef.current || !isPrimaryAdmin) {
      return;
    }

    const validationErrors = validateEngineerForm(formData);
    setFormErrors(validationErrors);
    if (Object.keys(validationErrors).length > 0) {
      return;
    }

    submittingRef.current = true;
    setIsSubmitting(true);
    setSubmitError('');

    try {
      const created = await createCivilEngineer(formData);
      setCreationResult(created);
      setFormData(INITIAL_ENGINEER_FORM);
      setFormErrors({});
      setEngineers((prev) => [
        created.engineer,
        ...prev.filter((item) => item.engineer_id !== created.engineer.engineer_id)
      ]);
      setActiveView('success');
      loadEngineers();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      if (err?.fieldErrors && Object.keys(err.fieldErrors).length > 0) {
        setFormErrors(err.fieldErrors);
      }
      setSubmitError(
        err?.message || 'Unable to create the account right now. Please try again.'
      );
    } finally {
      submittingRef.current = false;
      setIsSubmitting(false);
    }
  };

  const handleReturnToListFromSuccess = () => {
    clearCreationState();
    setActiveView('list');
    loadEngineers();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="srams-dashboard-shell" data-testid="engineer-management-shell">
      <DashboardSidebar
        user={user}
        activeItemId="engineer-management"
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
          title="Engineer Management"
          subtitle="Manage Civil Engineers associated with your department."
          user={user}
          notifications={[]}
          isSigningOut={isSigningOut}
          onOpenMobileMenu={() => setIsMobileSidebarOpen(true)}
          onOpenProfile={handleOpenProfile}
          onOpenAccountSettings={handleOpenAccountSettings}
          onLogout={handleLogout}
        />

        <main className="srams-dashboard-content srams-eng-workspace">
          {activeView === 'list' && (
            <>
              <div className="srams-eng-toolbar">
                <div className="srams-eng-toolbar-info">
                  <span className="srams-eng-dept-tag">
                    <AdminUiIcon name="department" size={15} />
                    <span>
                      {user.department_name} &bull; {user.district}, {user.state}
                    </span>
                  </span>
                </div>

                <div className="srams-eng-toolbar-actions">
                  {isPrimaryAdmin ? (
                    <button
                      type="button"
                      className="btn btn-teal srams-add-engineer-btn"
                      onClick={handleOpenCreateForm}
                      data-testid="add-new-engineer-btn"
                    >
                      <span>+ Add New Civil Engineer</span>
                    </button>
                  ) : (
                    <span
                      className="srams-eng-readonly-badge"
                      data-testid="non-primary-admin-notice"
                    >
                      <AdminUiIcon name="lock" size={14} />
                      <span>Only the Primary Administrator can add Civil Engineer accounts</span>
                    </span>
                  )}
                </div>
              </div>

              <EngineerListTable
                engineers={engineers}
                isLoading={isLoadingEngineers}
                loadError={loadError}
                isPrimaryAdmin={isPrimaryAdmin}
                onRetry={loadEngineers}
                onAddEngineer={handleOpenCreateForm}
              />
            </>
          )}

          {activeView === 'create' && isPrimaryAdmin && (
            <AddEngineerForm
              user={user}
              formData={formData}
              errors={formErrors}
              submitError={submitError}
              isSubmitting={isSubmitting}
              onChange={handleFieldChange}
              onSubmit={handleSubmitEngineer}
              onCancel={handleCancelCreate}
            />
          )}

          {activeView === 'success' && creationResult && (
            <EngineerCreationSuccess
              result={creationResult}
              departmentName={user.department_name}
              onViewList={handleReturnToListFromSuccess}
              onAddAnother={handleOpenCreateForm}
            />
          )}
        </main>
      </div>
    </div>
  );
}
