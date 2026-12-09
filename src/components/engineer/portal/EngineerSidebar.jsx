import React from 'react';
import { AdminUiIcon, SramsLogoIcon } from '../../Icons.jsx';

export const ENGINEER_MAIN_MENU_ITEMS = [
  {
    id: 'home',
    label: 'Home',
    icon: 'home',
    path: '/engineer/dashboard'
  },
  {
    id: 'new-inspection',
    label: 'New Inspection',
    icon: 'plus',
    path: '/engineer/inspections/new'
  },
  {
    id: 'my-inspections',
    label: 'My Inspections',
    icon: 'clipboard',
    path: '/engineer/inspections'
  },
  {
    id: 'road-assessment',
    label: 'Road Condition Assessment',
    icon: 'road',
    path: '/engineer/assessment'
  },
  {
    id: 'inspection-reports',
    label: 'Inspection Reports',
    icon: 'file-text',
    path: '/engineer/reports'
  },
  {
    id: 'citizen-complaints',
    label: 'Citizen Complaints Around Me',
    icon: 'complaints',
    path: '/engineer/complaints'
  },
  {
    id: 'maintenance-tracking',
    label: 'Maintenance Tracking',
    icon: 'maintenance',
    path: '/engineer/maintenance'
  },
  {
    id: 'notifications',
    label: 'Notifications',
    icon: 'bell',
    path: '/engineer/notifications'
  }
];

export const ENGINEER_ACCOUNT_ITEMS = [
  {
    id: 'my-profile',
    label: 'My Profile',
    icon: 'user',
    path: '/engineer/profile'
  }
];

export default function EngineerSidebar({
  engineer,
  activeItemId = 'home',
  isCollapsed = false,
  isMobileOpen = false,
  isLoggingOut = false,
  onToggleCollapse,
  onCloseMobile,
  onNavigateItem,
  onLogout
}) {
  const showCollapsed = Boolean(isCollapsed && !isMobileOpen);
  const locationText = [engineer?.district, engineer?.state].filter(Boolean).join(', ');
  const summaryTitle = [engineer?.department_name, engineer?.engineer_id, locationText]
    .filter(Boolean)
    .join(' • ');

  const handleNavClick = (item) => {
    if (onNavigateItem) {
      onNavigateItem(item);
    }
    if (onCloseMobile) {
      onCloseMobile();
    }
  };

  const handleLogoutClick = () => {
    if (onCloseMobile) {
      onCloseMobile();
    }
    if (onLogout) {
      onLogout();
    }
  };

  return (
    <>
      {isMobileOpen && (
        <div
          className="srams-sidebar-backdrop"
          onClick={onCloseMobile}
          aria-hidden="true"
          data-testid="engineer-sidebar-backdrop"
        />
      )}

      <aside
        id="srams-engineer-sidebar"
        className={`srams-sidebar ${showCollapsed ? 'is-collapsed' : 'is-expanded'} ${
          isMobileOpen ? 'is-mobile-open' : ''
        }`}
        aria-label="Engineer Portal Sidebar"
      >
        {/* Top Brand Header */}
        <div className="srams-sidebar-top">
          <div className="srams-sidebar-brand">
            <div className="srams-sidebar-logo">
              <SramsLogoIcon />
            </div>
            {!showCollapsed && (
              <div className="srams-sidebar-brand-text">
                <span className="srams-sidebar-brand-name">SRAMS</span>
                <span className="srams-sidebar-brand-desc">Civil Engineer Portal</span>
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
            data-testid="engineer-sidebar-collapse-toggle"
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
            data-testid="engineer-sidebar-mobile-close"
          >
            <AdminUiIcon name="close" size={18} />
          </button>
        </div>

        {/* Scrollable Body: Department Info + Main Menu */}
        <div className="srams-sidebar-scroll">
          {showCollapsed ? (
            <div
              className="srams-dept-info is-collapsed"
              title={summaryTitle}
              aria-label={`Department: ${summaryTitle}`}
            >
              <div className="srams-dept-collapsed-badge">
                <AdminUiIcon name="department" size={18} />
              </div>
            </div>
          ) : (
            <section className="srams-dept-info" aria-label="Assigned Department Information">
              <div className="srams-dept-header">
                <span className="srams-dept-icon" aria-hidden="true">
                  <AdminUiIcon name="department" size={16} />
                </span>
                <span className="srams-dept-kicker">Assigned Department</span>
              </div>
              <p className="srams-dept-name" title={engineer?.department_name}>
                {engineer?.department_name || 'Municipal Engineering Department'}
              </p>
              <div className="srams-dept-meta">
                {engineer?.engineer_id && (
                  <span className="srams-dept-id" data-testid="sidebar-engineer-id">
                    {engineer.engineer_id}
                  </span>
                )}
                {locationText && (
                  <span className="srams-dept-location">{locationText}</span>
                )}
              </div>
            </section>
          )}

          <nav className="srams-sidebar-nav" aria-label="Engineer Operations">
            {!showCollapsed && <span className="srams-nav-section-label">Main Menu</span>}
            <ul className="srams-nav-list">
              {ENGINEER_MAIN_MENU_ITEMS.map((item) => {
                const isActive = item.id === activeItemId;
                return (
                  <li key={item.id} className="srams-nav-item">
                    <button
                      type="button"
                      className={`srams-nav-button ${isActive ? 'is-active' : ''}`}
                      aria-current={isActive ? 'page' : undefined}
                      aria-label={showCollapsed ? item.label : undefined}
                      title={showCollapsed ? item.label : undefined}
                      onClick={() => handleNavClick(item)}
                      data-testid={`eng-nav-${item.id}`}
                    >
                      <span className="srams-nav-icon">
                        <AdminUiIcon name={item.icon} size={19} />
                      </span>
                      {!showCollapsed && <span className="srams-nav-label">{item.label}</span>}
                    </button>
                  </li>
                );
              })}
            </ul>
          </nav>
        </div>

        {/* Bottom Account Section: My Profile & Logout */}
        <div className="srams-sidebar-bottom">
          {!showCollapsed && <span className="srams-nav-section-label">Account</span>}

          {ENGINEER_ACCOUNT_ITEMS.map((item) => {
            const isActive = item.id === activeItemId;
            return (
              <button
                key={item.id}
                type="button"
                className={`srams-nav-button ${isActive ? 'is-active' : ''}`}
                aria-current={isActive ? 'page' : undefined}
                aria-label={showCollapsed ? item.label : undefined}
                title={showCollapsed ? item.label : undefined}
                onClick={() => handleNavClick(item)}
                data-testid={`eng-nav-${item.id}`}
              >
                <span className="srams-nav-icon">
                  <AdminUiIcon name={item.icon} size={18} />
                </span>
                {!showCollapsed && <span className="srams-nav-label">{item.label}</span>}
              </button>
            );
          })}

          <button
            type="button"
            className="srams-sidebar-settings-btn srams-eng-sidebar-logout"
            onClick={handleLogoutClick}
            disabled={isLoggingOut}
            aria-label={showCollapsed ? 'Logout' : undefined}
            title={showCollapsed ? 'Logout' : undefined}
            data-testid="eng-nav-logout"
          >
            <span className="srams-nav-icon">
              <AdminUiIcon name="logout" size={18} />
            </span>
            {!showCollapsed && (
              <span className="srams-nav-label">
                {isLoggingOut ? 'Logging Out...' : 'Logout'}
              </span>
            )}
          </button>
        </div>
      </aside>
    </>
  );
}
