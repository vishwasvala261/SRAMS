import React, { useEffect, useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import AiDetectionOverlayCard from '../../components/gis/AiDetectionOverlayCard.jsx';
import { RouteLink } from '../../router.jsx';
import {
  addComplaintComment,
  getCitizenComplaintDetail,
  uploadComplaintAttachments
} from '../../services/citizenService.js';

export default function CitizenComplaintDetail({ reportId }) {
  const [complaint, setComplaint] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [commentText, setCommentText] = useState('');
  const [postingComment, setPostingComment] = useState(false);
  const [uploading, setUploading] = useState(false);

  const loadDetail = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getCitizenComplaintDetail(reportId);
      setComplaint(data);
    } catch (err) {
      setError(err?.message || 'Unable to load complaint.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDetail();
  }, [reportId]);

  const handleAddFiles = async (e) => {
    const selected = Array.from(e.target.files || []);
    e.target.value = '';
    if (selected.length === 0) return;
    setUploading(true);
    setError('');
    try {
      const updated = await uploadComplaintAttachments(reportId, selected);
      setComplaint(updated);
    } catch (err) {
      setError(err?.message || 'Unable to upload attachments.');
    } finally {
      setUploading(false);
    }
  };

  const handlePostComment = async (e) => {
    e.preventDefault();
    if (!commentText.trim()) return;
    setPostingComment(true);
    setError('');
    try {
      const created = await addComplaintComment(reportId, commentText.trim());
      setComplaint((prev) => ({
        ...prev,
        comments: [...(prev?.comments || []), created]
      }));
      setCommentText('');
    } catch (err) {
      setError(err?.message || 'Unable to post comment.');
    } finally {
      setPostingComment(false);
    }
  };

  return (
    <div className="app-shell admin-page-shell">
      <Navbar />
      <main className="admin-main">
        <section className="admin-content-section">
          <div className="container" style={{ maxWidth: '920px', margin: '0 auto' }}>
            <div className="mb-3">
              <RouteLink to="/citizen/dashboard" className="btn btn-sm btn-outline-secondary">
                &larr; Back to Dashboard
              </RouteLink>
            </div>

            {error && (
              <div className="form-alert is-error mb-3" role="alert">
                <span>{error}</span>
              </div>
            )}

            {loading ? (
              <div className="admin-card" style={{ padding: '2rem' }}>Loading complaint...</div>
            ) : !complaint ? (
              <div className="admin-card" style={{ padding: '2rem' }}>Complaint not found.</div>
            ) : (
              <div className="d-flex flex-column gap-3">
                <div className="admin-card" style={{ padding: '1.5rem' }}>
                  <div className="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
                    <div>
                      <h1 style={{ fontSize: '1.45rem', marginBottom: '0.25rem' }}>{complaint.title}</h1>
                      <div className="small text-muted">
                        Report ID: <code>{complaint.report_id}</code> &bull; Category:{' '}
                        <span style={{ textTransform: 'capitalize' }}>
                          {(complaint.category || 'other').replace(/_/g, ' ')}
                        </span>
                      </div>
                    </div>
                    <span className="badge bg-primary" style={{ fontSize: '0.88rem' }}>
                      {complaint.complaint_status}
                    </span>
                  </div>
                  <p style={{ marginTop: '0.75rem' }}>{complaint.description}</p>
                  <div className="row g-2 small text-muted">
                    <div className="col-md-4">
                      <strong>Coordinates:</strong> {complaint.latitude}, {complaint.longitude}
                    </div>
                    <div className="col-md-4">
                      <strong>GIS Road Match:</strong>{' '}
                      {complaint.road_name || complaint.matching_status}
                      {complaint.match_distance_m != null ? ` (${complaint.match_distance_m.toFixed(1)} m)` : ''}
                      {complaint.segment_id && (
                        <>
                          {' · '}
                          <RouteLink to={`/gis?segment_id=${encodeURIComponent(complaint.segment_id)}`}>
                            View on GIS Map
                          </RouteLink>
                        </>
                      )}
                    </div>
                    <div className="col-md-4">
                      <strong>Privacy Status:</strong> {complaint.privacy_status}
                    </div>
                  </div>
                </div>

                <div className="admin-card" style={{ padding: '1.5rem' }}>
                  <div className="d-flex justify-content-between align-items-center mb-3">
                    <h2 style={{ fontSize: '1.15rem', margin: 0 }}>
                      Photographs ({complaint.attachments?.length || 0})
                    </h2>
                    <label className="btn btn-sm btn-outline-primary mb-0">
                      {uploading ? 'Uploading...' : '+ Add Photographs'}
                      <input
                        type="file"
                        multiple
                        hidden
                        accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                        onChange={handleAddFiles}
                        disabled={uploading}
                      />
                    </label>
                  </div>
                  {complaint.attachments?.length ? (
                    <div className="row g-3">
                      {complaint.attachments.map((att, idx) => {
                        const imageDets = (complaint.ai_detections || []).filter((d) => {
                          if (d.attachment_id) return d.attachment_id === att.attachment_id;
                          return idx === 0;
                        });
                        return (
                          <div className="col-sm-6 col-md-4" key={att.attachment_id}>
                            <AiDetectionOverlayCard
                              imageUrl={att.url}
                              altText={att.original_filename}
                              filename={att.original_filename}
                              detections={imageDets}
                            />
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <p className="text-muted mb-0">No photographs attached yet.</p>
                  )}
                </div>

                {complaint.ai_detections?.length > 0 && (
                  <div className="admin-card" style={{ padding: '1.5rem' }}>
                    <h2 style={{ fontSize: '1.15rem', marginBottom: '0.5rem' }}>
                      Preliminary AI Detection Results
                    </h2>
                    <p className="small text-muted">
                      Automated AI findings are preliminary and require official staff review.
                    </p>
                    <ul className="mb-0">
                      {complaint.ai_detections.map((d) => {
                        const sevKey = String(d.severity || '').toLowerCase();
                        const sevColor =
                          sevKey === 'immediate'
                            ? '#7e22ce'
                            : sevKey === 'high'
                            ? '#dc2626'
                            : sevKey === 'medium'
                            ? '#d97706'
                            : '#16a34a';
                        return (
                          <li key={d.detection_id}>
                            <strong>{String(d.damage_type || '').replace(/_/g, ' ')}</strong>{' '}
                            (<strong style={{ color: sevColor }}>{d.severity}</strong>
                            {d.severity_score != null ? ` ${Number(d.severity_score).toFixed(1)}` : ''}
                            {d.extent ? ` · ${d.extent}` : ''}) — confidence{' '}
                            {Math.round((d.confidence || 0) * 100)}%
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                )}

                <div className="admin-card" style={{ padding: '1.5rem' }}>
                  <h2 style={{ fontSize: '1.15rem', marginBottom: '0.75rem' }}>Status Timeline</h2>
                  {complaint.status_history?.length ? (
                    <ul className="list-unstyled mb-0 d-flex flex-column gap-2">
                      {complaint.status_history.map((h) => (
                        <li key={h.history_id} className="border-start border-3 ps-3">
                          <div>
                            <strong>{h.new_status}</strong>{' '}
                            <span className="small text-muted">
                              ({h.changed_by_type} &bull;{' '}
                              {h.changed_at ? new Date(h.changed_at).toLocaleString() : ''})
                            </span>
                          </div>
                          {h.remarks && <div className="small text-muted">{h.remarks}</div>}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-muted mb-0">No status history recorded.</p>
                  )}
                </div>

                <div className="admin-card" style={{ padding: '1.5rem' }}>
                  <h2 style={{ fontSize: '1.15rem', marginBottom: '0.75rem' }}>
                    Comments &amp; Responses
                  </h2>
                  {complaint.comments?.length ? (
                    <div className="d-flex flex-column gap-2 mb-3">
                      {complaint.comments.map((c) => (
                        <div key={c.comment_id} className="p-2 rounded border">
                          <div className="small fw-semibold">
                            {c.author_name} ({c.author_type}){' '}
                            <span className="text-muted fw-normal">
                              &bull; {c.created_at ? new Date(c.created_at).toLocaleString() : ''}
                            </span>
                          </div>
                          <div>{c.message}</div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-muted">No comments yet.</p>
                  )}

                  <form onSubmit={handlePostComment} className="d-flex gap-2">
                    <input
                      type="text"
                      className="form-control"
                      placeholder="Write a comment or follow-up..."
                      value={commentText}
                      onChange={(e) => setCommentText(e.target.value)}
                    />
                    <button type="submit" className="btn btn-primary" disabled={postingComment}>
                      {postingComment ? 'Sending...' : 'Send'}
                    </button>
                  </form>
                </div>
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
