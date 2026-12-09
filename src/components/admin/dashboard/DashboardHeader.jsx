import React, { useEffect, useRef, useState } from 'react';
import { AdminUiIcon } from '../../Icons.jsx';
import NotificationDropdown from './NotificationDropdown.jsx';
import AdminProfileDropdown from './AdminProfileDropdown.jsx';

export default function DashboardHeader({
  title = 'Road Condition & Maintenance Priority Dashboard',
  subtitle = 'Monitor road conditions and maintenance priorities across your jurisdiction.',
  user,
  notifications = [],
  isSigningOut = false,
  onOpenMobileMenu,
  onOpenProfile,
  onOpenAccountSettings,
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
    <header className="srams-dashboard-header">
      <div className="srams-header-left">
        <button
          type="button"
          className="srams-mobile-menu-trigger d-inline-flex d-md-none"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          data-testid="mobile-sidebar-trigger"
        >
          <AdminUiIcon name="menu" size={20} />
        </button>

        <div className="srams-header-titles">
          <h1 className="srams-dashboard-title">{title}</h1>
          <p className="srams-dashboard-subtitle">{subtitle}</p>
        </div>
      </div>

      <div className="srams-header-actions" ref={actionsRef}>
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
            data-testid="notification-bell-btn"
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
            onClose={() => setOpenMenu(null)}
          />
        </div>

        <div className="srams-header-action-wrap">
          <button
            type="button"
            className={`srams-header-icon-btn srams-header-profile-btn ${
              openMenu === 'profile' ? 'is-active' : ''
            }`}
            onClick={() => toggleMenu('profile')}
            aria-expanded={openMenu === 'profile'}
            aria-haspopup="menu"
            aria-label="Administrator profile menu"
            data-testid="profile-menu-btn"
          >
            <AdminUiIcon name="user" size={19} />
          </button>

          <AdminProfileDropdown
            isOpen={openMenu === 'profile'}
            user={user}
            isSigningOut={isSigningOut}
            onOpenProfile={onOpenProfile}
            onOpenAccountSettings={onOpenAccountSettings}
            onLogout={onLogout}
            onClose={() => setOpenMenu(null)}
          />
        </div>
      </div>
    </header>
  );
}
