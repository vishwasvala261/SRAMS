import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';
import { getAdministratorDisplayName } from './DashboardSidebar.jsx';

export default function AdminProfileDropdown({
  isOpen = false,
  user,
  isSigningOut = false,
  onOpenProfile,
  onOpenAccountSettings,
  onLogout,
  onClose
}) {
  if (!isOpen || !user) {
    return null;
  }

  const adminName = getAdministratorDisplayName(user);
  const adminRole = user.role || 'Administrator';

  const handleAction = (callback) => {
    if (onClose) {
      onClose();
    }
    if (callback) {
      callback();
    }
  };

  return (
    <div
      className="srams-header-dropdown srams-profile-dropdown"
      role="menu"
      aria-label="Administrator account menu"
      data-testid="admin-profile-dropdown"
    >
      <div className="srams-profile-summary">
        <div className="srams-profile-summary-avatar" aria-hidden="true">
          <AdminUiIcon name="user" size={18} />
        </div>
        <div className="srams-profile-summary-text">
          <strong className="srams-profile-name" data-testid="profile-dropdown-name">
            {adminName}
          </strong>
          <span className="srams-profile-role" data-testid="profile-dropdown-role">
            {adminRole}
          </span>
          {user.administration_id && (
            <span className="srams-profile-id">{user.administration_id}</span>
          )}
        </div>
      </div>

      <div className="srams-profile-menu-group">
        <button
          type="button"
          role="menuitem"
          className="srams-profile-menu-item"
          onClick={() => handleAction(onOpenProfile)}
        >
          <AdminUiIcon name="user" size={16} />
          <span>My Profile</span>
        </button>

        <button
          type="button"
          role="menuitem"
          className="srams-profile-menu-item"
          onClick={() => handleAction(onOpenAccountSettings)}
        >
          <AdminUiIcon name="settings" size={16} />
          <span>Account Settings</span>
        </button>
      </div>

      <div className="srams-profile-menu-footer">
        <button
          type="button"
          role="menuitem"
          className="srams-profile-menu-item is-logout"
          onClick={onLogout}
          disabled={isSigningOut}
          data-testid="dashboard-logout-btn"
        >
          <AdminUiIcon name="logout" size={16} />
          <span>{isSigningOut ? 'Signing Out...' : 'Logout'}</span>
        </button>
      </div>
    </div>
  );
}
