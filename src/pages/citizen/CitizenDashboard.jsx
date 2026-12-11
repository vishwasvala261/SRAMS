import React, { useEffect, useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { RouteLink, useRouter } from '../../router.jsx';
import { useCitizenAuth } from '../../context/CitizenAuthContext.jsx';
import {
  listCitizenComplaints,
  listCitizenNotifications
} from '../../services/citizenService.js';

export default function CitizenDashboard() {
  const { citizen, logout } = useCitizenAuth();
  const { navigate } = useRouter();
  const [complaints, setComplaints] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError('');
      try {
        const [items, noteRes] = await Promise.all([
          listCitizenComplaints(statusFilter),
          listCitizenNotifications()
        ]);
        if (!active) return;
        setComplaints(items);
        setUnreadCount(noteRes.unread_count || 0);
      } catch (err) {
        if (!active) return;
        setError(err?.message || 'Unable to load your dashboard.');
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [statusFilter]);

  const handleLogout = async () => {
    await logout();
    navigate('/citizen/login', { replace: true });
  };

  return (
    <div className="app-shell admin-page-shell">
      <Navbar />
      <main className="admin-main">
        <section className="admin-content-section">
          <div className="container">
            <div className="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
              <div>
                <h1 style={{ fontSize: '1.6rem', marginBottom: '0.2rem' }}>
                  Welcome, {citizen?.full_name}
                </h1>
                <p style={{ color: 'var(--text-secondary)', margin: 0 }}>
                  Citizen ID: <strong>{citizen?.citizen_id}</strong> &bull; {citizen?.email}
                </p>
              </div>
              <div className="d-flex flex-wrap gap-2">
                <RouteLink to="/citizen/complaints/new" className="btn btn-primary">
                  + Submit Road Complaint
                </RouteLink>
                <RouteLink to="/citizen/notifications" className="btn btn-outline-secondary">
                  Notifications {unreadCount > 0 ? `(${unreadCount})` : ''}
                </RouteLink>
                <RouteLink to="/citizen/profile" className="btn btn-outline-secondary">
                  Profile
                </RouteLink>
                <button type="button" className="btn btn-outline-danger" onClick={handleLogout}>
                  Sign Out
                </button>
              </div>
            </div>

            {error && (
              <div className="form-alert is-error mb-3" role="alert">
                <span>{error}</span>
              </div>
            )}

            <div className="admin-card" style={{ padding: '1.5rem' }}>
              <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
                <h2 style={{ fontSize: '1.2rem', margin: 0 }}>My Road Complaints</h2>
                <select
                  className="form-select"
                  style={{ width: 'auto', minWidth: '180px' }}
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  aria-label="Filter complaints by status"
                >
                  <option value="">All Statuses</option>
                  <option value="SUBMITTED">Submitted</option>
                  <option value="UNDER_REVIEW">Under Review</option>
                  <option value="ASSIGNED">Assigned</option>
                  <option value="IN_PROGRESS">In Progress</option>
                  <option value="RESOLVED">Resolved</option>
                  <option value="REJECTED">Rejected</option>
                </select>
              </div>

              {loading ? (
                <p>Loading your complaints...</p>
              ) : complaints.length === 0 ? (
                <div style={{ padding: '1.5rem 0', textAlign: 'center', color: 'var(--text-secondary)' }}>
                  <p>No complaints found.</p>
                  <RouteLink to="/citizen/complaints/new" className="btn btn-primary btn-sm">
                    Submit Your First Road Complaint
                  </RouteLink>
                </div>
              ) : (
                <div className="table-responsive">
                  <table className="table align-middle">
                    <thead>
                      <tr>
                        <th>Title</th>
                        <th>Category</th>
                        <th>Road Match</th>
                        <th>Status</th>
                        <th>Photos</th>
                        <th>Submitted</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {complaints.map((item) => (
                        <tr key={item.report_id}>
                          <td>
                            <strong>{item.title || 'Untitled Report'}</strong>
                          </td>
                          <td style={{ textTransform: 'capitalize' }}>
                            {(item.category || 'other').replace(/_/g, ' ')}
                          </td>
                          <td>
                            {item.road_name ? (
                              <span>{item.road_name}</span>
                            ) : (
                              <span style={{ color: 'var(--text-secondary)' }}>
                                {item.matching_status}
                              </span>
                            )}
                          </td>
                          <td>
                            <span className="badge bg-secondary">{item.complaint_status}</span>
                          </td>
                          <td>{item.attachment_count}</td>
                          <td>{item.submitted_at ? new Date(item.submitted_at).toLocaleString() : '-'}</td>
                          <td>
                            <RouteLink
                              to={`/citizen/complaints/${encodeURIComponent(item.report_id)}`}
                              className="btn btn-sm btn-outline-primary"
                            >
                              View Details
                            </RouteLink>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
