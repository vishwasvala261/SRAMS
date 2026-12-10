import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function NotificationsPreviewPanel({ notifications = [], onViewAll }) {
  return (
    <section
      className="srams-workspace-card srams-eng-panel-card"
      aria-labelledby="eng-notifications-preview-heading"
      data-testid="notifications-preview-panel"
    >
      <div className="srams-workspace-header">
        <h2 id="eng-notifications-preview-heading" className="srams-workspace-title">
          Notifications
        </h2>
        <button
          type="button"
          className="srams-eng-panel-link"
          onClick={onViewAll}
          data-testid="notifications-preview-view-all"
        >
          <span>View All</span>
          <AdminUiIcon name="arrow-right" size={15} />
        </button>
      </div>

      {notifications.length > 0 ? (
        <ul className="srams-notification-list">
          {notifications.slice(0, 4).map((item) => (
            <li
              key={item.id}
              className={`srams-notification-item ${item.unread ? 'is-unread' : ''}`}
            >
              <div className="srams-eng-notif-preview-row">
                <span
                  className={`srams-notification-dot ${item.unread ? 'is-visible' : ''}`}
                  aria-hidden="true"
                />
                <div className="srams-notification-body">
                  <strong className="srams-notification-item-title">{item.title}</strong>
                  {item.message && (
                    <span className="srams-notification-item-text">{item.message}</span>
                  )}
                  {item.timestamp && (
                    <span className="srams-notification-item-time">{item.timestamp}</span>
                  )}
                </div>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <div className="srams-eng-panel-empty" data-testid="notifications-preview-empty">
          <div className="srams-map-empty-icon" aria-hidden="true">
            <AdminUiIcon name="bell" size={22} />
          </div>
          <p className="srams-map-empty-title">No notifications</p>
          <p className="srams-map-empty-desc">
            Inspection assignments, department instructions, and report updates will appear here.
          </p>
        </div>
      )}
    </section>
  );
}
