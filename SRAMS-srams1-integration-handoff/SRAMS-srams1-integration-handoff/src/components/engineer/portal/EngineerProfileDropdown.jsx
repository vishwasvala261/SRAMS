import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function EngineerProfileDropdown({
  isOpen = false,
  engineer,
  isLoggingOut = false,
  onOpenProfile,
  onLogout,
  onClose
}) {
  if (!isOpen || !engineer) {
    return null;
  }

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
      aria-label="Engineer account menu"
      data-testid="engineer-profile-dropdown"
    >
      <div className="srams-profile-summary">
        <div className="srams-profile-summary-avatar" aria-hidden="true">
          <AdminUiIcon name="user" size={18} />
        </div>
        <div className="srams-profile-summary-text">
          <strong className="srams-profile-name" data-testid="eng-profile-dropdown-name">
            {engineer.full_name}
          </strong>
          <span className="srams-profile-role">
            {engineer.designation || 'Civil Engineer'}
          </span>
          {engineer.engineer_id && (
            <span className="srams-profile-id">{engineer.engineer_id}</span>
          )}
        </div>
      </div>

      <div className="srams-profile-menu-group">
        <button
          type="button"
          role="menuitem"
          className="srams-profile-menu-item"
          onClick={() => handleAction(onOpenProfile)}
          data-testid="eng-dropdown-my-profile"
        >
          <AdminUiIcon name="user" size={16} />
          <span>My Profile</span>
        </button>
      </div>

      <div className="srams-profile-menu-footer">
        <button
          type="button"
          role="menuitem"
          className="srams-profile-menu-item is-logout"
          onClick={onLogout}
          disabled={isLoggingOut}
          data-testid="eng-dropdown-logout"
        >
          <AdminUiIcon name="logout" size={16} />
          <span>{isLoggingOut ? 'Logging Out...' : 'Logout'}</span>
        </button>
      </div>
    </div>
  );
}
