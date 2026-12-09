import React from 'react';
import { AdminUiIcon, SramsLogoIcon } from '../../Icons.jsx';
import DepartmentInfo from './DepartmentInfo.jsx';
import NavigationMenu, { DASHBOARD_NAVIGATION_ITEMS } from './NavigationMenu.jsx';

export function getAdministratorDisplayName(user) {
  if (!user) return 'Administrator';
  if (user.admin_name) return user.admin_name;
  if (user.admin_number === 1 && user.department_head) {
    return user.department_head;
  }
  if (user.admin_number) {
    return `Administration ${user.admin_number}`;
  }
  return user.administration_id || 'Administrator';
}

export default function DashboardSidebar({
  user,
  activeItemId = 'dashboard',
  navigationItems = DASHBOARD_NAVIGATION_ITEMS,
  isCollapsed = false,
  isMobileOpen = false,
  onToggleCollapse,
  onCloseMobile,
  onNavigateItem,
  onOpenProfile,
  onOpenAccountSettings
}) {
  const adminDisplayName = getAdministratorDisplayName(user);
  const adminRole = user?.role || 'Administrator';
  const showCollapsed = Boolean(isCollapsed && !isMobileOpen);

  const handleNavSelection = (item) => {
    if (onNavigateItem) {
      onNavigateItem(item);
    }
    if (onCloseMobile) {
      onCloseMobile();
    }
  };

  const handleProfileClick = () => {
    if (onOpenProfile) {
      onOpenProfile();
    }
    if (onCloseMobile) {
      onCloseMobile();
    }
  };

  const handleSettingsClick = () => {
    if (onOpenAccountSettings) {
      onOpenAccountSettings();
    }
    if (onCloseMobile) {
      onCloseMobile();
    }
  };

  return (
    <>
      {isMobileOpen && (
        <div
          className="srams-sidebar-backdrop"
          onClick={onCloseMobile}
          aria-hidden="true"
          data-testid="sidebar-mobile-backdrop"
        />
      )}

      <aside
        id="srams-dashboard-sidebar"
        className={`srams-sidebar ${showCollapsed ? 'is-collapsed' : 'is-expanded'} ${
          isMobileOpen ? 'is-mobile-open' : ''
        }`}
        aria-label="Administration Sidebar"
      >
        {/* Top Brand Section */}
        <div className="srams-sidebar-top">
          <div className="srams-sidebar-brand">
            <div className="srams-sidebar-logo">
              <SramsLogoIcon />
            </div>
            {!showCollapsed && (
              <div className="srams-sidebar-brand-text">
                <span className="srams-sidebar-brand-name">SRAMS</span>
                <span className="srams-sidebar-brand-desc">Road Infrastructure Management</span>
              </div>
            )}
          </div>

          <button
            type="button"
            className="srams-sidebar-collapse-btn d-none d-md-inline-flex"
            onClick={onToggleCollapse}
            aria-expanded={!showCollapsed}
            aria-label={showCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={showCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            data-testid="sidebar-collapse-toggle"
          >
            <AdminUiIcon
              name={showCollapsed ? 'sidebar-expand' : 'sidebar-collapse'}
              size={18}
            />
          </button>

          <button
            type="button"
            className="srams-sidebar-close-btn d-inline-flex d-md-none"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            data-testid="sidebar-mobile-close"
          >
            <AdminUiIcon name="close" size={18} />
          </button>
        </div>

        {/* Scrollable Middle Area: Department Info + Navigation */}
        <div className="srams-sidebar-scroll">
          <DepartmentInfo user={user} isCollapsed={showCollapsed} />

          <NavigationMenu
            items={navigationItems}
            activeItemId={activeItemId}
            isCollapsed={showCollapsed}
            onSelectItem={handleNavSelection}
          />
        </div>

        {/* Bottom Section: Administrator Profile & Account Entry */}
        <div className="srams-sidebar-bottom">
          <button
            type="button"
            className="srams-sidebar-account-btn"
            onClick={handleProfileClick}
            title={showCollapsed ? `${adminDisplayName} (${adminRole})` : 'View Administrator Profile'}
            aria-label={
              showCollapsed
                ? `Administrator profile: ${adminDisplayName}, ${adminRole}`
                : undefined
            }
          >
            <span className="srams-sidebar-avatar" aria-hidden="true">
              <AdminUiIcon name="user" size={17} />
            </span>
            {!showCollapsed && (
              <span className="srams-sidebar-account-meta">
                <strong className="srams-sidebar-account-name">{adminDisplayName}</strong>
                <span className="srams-sidebar-account-role">{adminRole}</span>
              </span>
            )}
          </button>

          <button
            type="button"
            className="srams-sidebar-settings-btn"
            onClick={handleSettingsClick}
            title={showCollapsed ? 'Account & Settings' : undefined}
            aria-label={showCollapsed ? 'Account & Settings' : undefined}
          >
            <span className="srams-nav-icon">
              <AdminUiIcon name="settings" size={17} />
            </span>
            {!showCollapsed && <span className="srams-nav-label">Account &amp; Settings</span>}
          </button>
        </div>
      </aside>
    </>
  );
}
