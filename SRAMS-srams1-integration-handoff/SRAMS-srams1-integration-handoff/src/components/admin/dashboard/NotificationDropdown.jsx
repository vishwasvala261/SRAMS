import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function NotificationDropdown({
  isOpen = false,
  notifications = [],
  onSelectNotification,
  onViewAll,
  onClose
}) {
  if (!isOpen) {
    return null;
  }

  const unreadCount = notifications.filter((item) => Boolean(item?.unread)).length;

  const handleViewAll = () => {
    if (onViewAll) {
      onViewAll();
    }
    if (onClose) {
      onClose();
    }
  };

  return (
    <div
      className="srams-header-dropdown srams-notification-dropdown"
      role="region"
      aria-label="Recent notifications"
      data-testid="notification-dropdown"
    >
      <div className="srams-dropdown-header">
        <span className="srams-dropdown-title">Notifications</span>
        {unreadCount > 0 && (
          <span className="srams-unread-pill">{unreadCount} Unread</span>
        )}
      </div>

      <div className="srams-notification-list-wrap">
        {notifications.length > 0 ? (
          <ul className="srams-notification-list">
            {notifications.map((item) => (
              <li
                key={item.id}
                className={`srams-notification-item ${item.unread ? 'is-unread' : ''}`}
              >
                <button
                  type="button"
                  className="srams-notification-btn"
                  onClick={() => {
                    if (onSelectNotification) onSelectNotification(item);
                    if (onClose) onClose();
                  }}
                >
                  <span
                    className={`srams-notification-dot ${item.unread ? 'is-visible' : ''}`}
                    aria-label={item.unread ? 'Unread notification' : undefined}
                  />
                  <span className="srams-notification-body">
                    <strong className="srams-notification-item-title">{item.title}</strong>
                    {item.message && (
                      <span className="srams-notification-item-text">{item.message}</span>
                    )}
                    {item.timestamp && (
                      <span className="srams-notification-item-time">{item.timestamp}</span>
                    )}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <div className="srams-notification-empty">
            <span className="srams-notification-empty-icon" aria-hidden="true">
              <AdminUiIcon name="bell" size={20} />
            </span>
            <p className="srams-notification-empty-title">No recent notifications</p>
            <p className="srams-notification-empty-sub">
              Alerts and updates for your jurisdiction will appear here.
            </p>
          </div>
        )}
      </div>

      <div className="srams-dropdown-footer">
        <button
          type="button"
          className="srams-dropdown-view-all"
          onClick={handleViewAll}
          disabled={notifications.length === 0 && typeof onViewAll !== 'function'}
        >
          View All
        </button>
      </div>
    </div>
  );
}
