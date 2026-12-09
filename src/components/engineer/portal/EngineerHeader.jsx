import React, { useEffect, useRef, useState } from 'react';
import { AdminUiIcon, SramsLogoIcon } from '../../Icons.jsx';
import ThemeToggle from '../../ThemeToggle.jsx';
import NotificationDropdown from '../../admin/dashboard/NotificationDropdown.jsx';
import EngineerProfileDropdown from './EngineerProfileDropdown.jsx';

export default function EngineerHeader({
  title = 'Engineer Home',
  subtitle = 'SRAMS Civil Engineer Portal',
  engineer,
  notifications = [],
  isLoggingOut = false,
  onOpenMobileMenu,
  onSelectNotification,
  onOpenNotifications,
  onOpenProfile,
  onLogout
}) {
  const [openMenu, setOpenMenu] = useState(null); // 'notifications' | 'profile' | null
  const actionsRef = useRef(null);

  const unreadCount = notifications.filter((item) => Boolean(item?.unread)).length;

  useEffect(() => {
    if (!openMenu) return undefined;

    const handlePointerDown = (event) => {
      if (actionsRef.current && !actionsRef.current.contains(event.target)) {
        setOpenMenu(null);
      }
    };

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setOpenMenu(null);
      }
    };

    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [openMenu]);

  const toggleMenu = (menuName) => {
    setOpenMenu((current) => (current === menuName ? null : menuName));
  };

  return (
    <header className="srams-dashboard-header srams-eng-header">
      <div className="srams-header-left">
        <button
          type="button"
          className="srams-mobile-menu-trigger d-inline-flex d-md-none"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          data-testid="engineer-mobile-sidebar-trigger"
        >
          <AdminUiIcon name="menu" size={20} />
        </button>

        <div className="srams-eng-header-brand d-none d-sm-inline-flex d-md-none" aria-hidden="true">
          <SramsLogoIcon />
        </div>

        <div className="srams-header-titles">
          <div className="srams-eng-portal-kicker">
            <span>SRAMS &bull; Civil Engineer Portal</span>
          </div>
          <h1 className="srams-dashboard-title">{title}</h1>
          {subtitle && <p className="srams-dashboard-subtitle">{subtitle}</p>}
        </div>
      </div>

      <div className="srams-header-actions" ref={actionsRef}>
        <ThemeToggle variant="dashboard" />

        <div className="srams-header-action-wrap">
          <button
            type="button"
            className={`srams-header-icon-btn ${
              openMenu === 'notifications' ? 'is-active' : ''
            }`}
            onClick={() => toggleMenu('notifications')}
            aria-expanded={openMenu === 'notifications'}
            aria-haspopup="true"
            aria-label="Notifications"
            data-testid="engineer-notification-bell-btn"
          >
            <AdminUiIcon name="bell" size={19} />
            {unreadCount > 0 && (
              <span
                className="srams-bell-unread-indicator"
                aria-label={`${unreadCount} unread notifications`}
              />
            )}
          </button>

          <NotificationDropdown
            isOpen={openMenu === 'notifications'}
            notifications={notifications}
            onSelectNotification={onSelectNotification}
            onViewAll={onOpenNotifications}
            onClose={() => setOpenMenu(null)}
          />
        </div>

        <div className="srams-header-action-wrap">
          <button
            type="button"
            className={`srams-eng-header-profile-trigger ${
              openMenu === 'profile' ? 'is-active' : ''
            }`}
            onClick={() => toggleMenu('profile')}
            aria-expanded={openMenu === 'profile'}
            aria-haspopup="menu"
            aria-label="Engineer profile menu"
            data-testid="engineer-profile-menu-btn"
          >
            <span className="srams-eng-header-avatar" aria-hidden="true">
              <AdminUiIcon name="user" size={17} />
            </span>
            <span className="srams-eng-header-user-meta d-none d-lg-flex">
              <strong className="srams-eng-header-user-name">
                {engineer?.full_name || 'Civil Engineer'}
              </strong>
              <span className="srams-eng-header-user-id">
                {engineer?.engineer_id || 'Civil Engineer'}
              </span>
            </span>
            <span className="d-none d-lg-inline-flex" aria-hidden="true">
              <AdminUiIcon name="chevron-down" size={15} />
            </span>
          </button>

          <EngineerProfileDropdown
            isOpen={openMenu === 'profile'}
            engineer={engineer}
            isLoggingOut={isLoggingOut}
            onOpenProfile={onOpenProfile}
            onLogout={onLogout}
            onClose={() => setOpenMenu(null)}
          />
        </div>
      </div>
    </header>
  );
}
