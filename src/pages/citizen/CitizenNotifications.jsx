import React, { useEffect, useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { RouteLink } from '../../router.jsx';
import {
  listCitizenNotifications,
  markAllCitizenNotificationsRead,
  markCitizenNotificationRead
} from '../../services/citizenService.js';

export default function CitizenNotifications() {
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await listCitizenNotifications();
      setNotifications(res.notifications || []);
    } catch (err) {
      setError(err?.message || 'Unable to load notifications.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleMarkRead = async (id) => {
    try {
      await markCitizenNotificationRead(id);
      setNotifications((prev) =>
        prev.map((n) => (n.notification_id === id ? { ...n, is_read: true } : n))
      );
    } catch (err) {
      setError(err?.message || 'Unable to update notification.');
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await markAllCitizenNotificationsRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch (err) {
      setError(err?.message || 'Unable to mark all as read.');
    }
  };

  return (
    <div className="app-shell admin-page-shell">
      <Navbar />
      <main className="admin-main">
        <section className="admin-content-section">
          <div className="container" style={{ maxWidth: '760px', margin: '0 auto' }}>
            <div className="d-flex justify-content-between align-items-center mb-3">
              <RouteLink to="/citizen/dashboard" className="btn btn-sm btn-outline-secondary">
                &larr; Back to Dashboard
              </RouteLink>
              <button type="button" className="btn btn-sm btn-outline-primary" onClick={handleMarkAllRead}>
                Mark All as Read
              </button>
            </div>

            <div className="admin-card" style={{ padding: '1.5rem' }}>
              <h1 style={{ fontSize: '1.4rem', marginBottom: '1rem' }}>Citizen Notifications</h1>
              {error && <div className="form-alert is-error mb-3">{error}</div>}
              {loading ? (
                <p>Loading notifications...</p>
              ) : notifications.length === 0 ? (
                <p className="text-muted mb-0">You have no notifications yet.</p>
              ) : (
                <div className="d-flex flex-column gap-2">
                  {notifications.map((n) => (
                    <div
                      key={n.notification_id}
                      className={`p-3 rounded border ${n.is_read ? '' : 'border-primary bg-light'}`}
                    >
                      <div className="d-flex justify-content-between align-items-start gap-2">
                        <div>
                          <strong>{n.title}</strong>
                          <div className="small text-muted">{n.message}</div>
                          <div className="small text-muted mt-1">
                            {n.created_at ? new Date(n.created_at).toLocaleString() : ''}
                          </div>
                        </div>
                        <div className="d-flex gap-2">
                          {n.action_url && (
                            <RouteLink to={n.action_url} className="btn btn-sm btn-outline-primary">
                              View
                            </RouteLink>
                          )}
                          {!n.is_read && (
                            <button
                              type="button"
                              className="btn btn-sm btn-outline-secondary"
                              onClick={() => handleMarkRead(n.notification_id)}
                            >
                              Mark Read
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
