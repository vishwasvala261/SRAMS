import React, { useCallback, useEffect, useState } from 'react';
import { AdminUiIcon } from '../../components/Icons.jsx';
import EngineerPortalShell from '../../components/engineer/portal/EngineerPortalShell.jsx';
import { useRouter } from '../../router.jsx';
import {
  listEngineerNotifications,
  markAllEngineerNotificationsRead,
  markEngineerNotificationRead
} from '../../services/notificationService.js';

export default function EngineerNotifications() {
  const { navigate } = useRouter();
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busyId, setBusyId] = useState('');
  const [markingAll, setMarkingAll] = useState(false);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await listEngineerNotifications();
      setNotifications(res.notifications || []);
      setUnreadCount(res.unread_count || 0);
    } catch (err) {
      setError(err?.message || 'Unable to load notifications right now.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  const handleMarkRead = async (note) => {
    if (!note.unread || busyId) return;
    setBusyId(note.notification_id);
    try {
      await markEngineerNotificationRead(note.notification_id);
      setNotifications((prev) =>
        prev.map((item) =>
          item.notification_id === note.notification_id
            ? { ...item, unread: false, is_read: true }
            : item
        )
      );
      setUnreadCount((c) => Math.max(0, c - 1));
    } catch {
      // Keep UI safe
    } finally {
      setBusyId('');
    }
  };

  const handleOpenNotification = async (note) => {
    if (note.unread) {
      await handleMarkRead(note);
    }
    if (note.action_url) {
      navigate(note.action_url);
    }
  };

  const handleMarkAllRead = async () => {
    if (markingAll || unreadCount === 0) return;
    setMarkingAll(true);
    try {
      await markAllEngineerNotificationsRead();
      setNotifications((prev) => prev.map((item) => ({ ...item, unread: false, is_read: true })));
      setUnreadCount(0);
    } catch {
      // Keep UI safe
    } finally {
      setMarkingAll(false);
    }
  };

  return (
    <EngineerPortalShell
      activeItemId="notifications"
      title="Notifications"
      subtitle="Department inspection assignments, deadline updates, and reassignment alerts."
    >
      <div className="srams-eng-notif-page" data-testid="engineer-notifications-page">
        <section className="srams-workspace-card srams-asgn-card">
          <div className="srams-workspace-header">
            <div>
              <h2 className="srams-workspace-title">
                Notifications {unreadCount > 0 ? `(${unreadCount} Unread)` : ''}
              </h2>
              <p className="srams-asgn-card-sub">
                Stay informed about newly scheduled inspections and assignment updates.
              </p>
            </div>
            <div className="srams-asgn-row-actions">
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={loadNotifications}
                disabled={loading}
              >
                Refresh
              </button>
              <button
                type="button"
                className="btn btn-teal btn-sm"
                disabled={markingAll || unreadCount === 0}
                onClick={handleMarkAllRead}
                data-testid="mark-all-notifications-read-btn"
              >
                {markingAll ? 'Updating...' : 'Mark All as Read'}
              </button>
            </div>
          </div>

          {loading ? (
            <div className="srams-asgn-empty" data-testid="notifications-loading">
              <p>Loading notifications...</p>
            </div>
          ) : error ? (
            <div className="form-alert is-error" role="alert">
              <AdminUiIcon name="alert" size={18} />
              <span>{error}</span>
            </div>
          ) : notifications.length === 0 ? (
            <div className="srams-eng-panel-empty" data-testid="notifications-empty">
              <div className="srams-map-empty-icon" aria-hidden="true">
                <AdminUiIcon name="bell" size={24} />
              </div>
              <p className="srams-map-empty-title">No notifications available</p>
              <p className="srams-map-empty-desc">
                Inspection assignments, deadline changes, and reassignment alerts will appear here.
              </p>
            </div>
          ) : (
            <ul className="srams-eng-notif-full-list" data-testid="notifications-full-list">
              {notifications.map((note) => (
                <li
                  key={note.notification_id}
                  className={`srams-eng-notif-full-item ${note.unread ? 'is-unread' : 'is-read'}`}
                  data-testid={`notification-item-${note.notification_id}`}
                >
                  <div className="srams-eng-notif-full-main">
                    <div className="srams-eng-notif-full-title-row">
                      {note.unread && <span className="srams-unread-pill">Unread</span>}
                      <strong>{note.title}</strong>
                      <span className="srams-asgn-subcell">{note.timestamp}</span>
                    </div>
                    <p>{note.message}</p>
                  </div>

                  <div className="srams-asgn-row-actions">
                    {note.action_url && (
                      <button
                        type="button"
                        className="btn btn-teal btn-sm"
                        onClick={() => handleOpenNotification(note)}
                        data-testid={`open-notification-${note.notification_id}`}
                      >
                        Open Assignment
                      </button>
                    )}
                    {note.unread && (
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        disabled={busyId === note.notification_id}
                        onClick={() => handleMarkRead(note)}
                        data-testid={`mark-read-${note.notification_id}`}
                      >
                        Mark Read
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </EngineerPortalShell>
  );
}
