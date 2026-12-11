import React, { useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { RouteLink, useRouter } from '../../router.jsx';
import { submitCitizenComplaint } from '../../services/citizenService.js';

const CATEGORIES = [
  { value: 'pothole', label: 'Pothole' },
  { value: 'crack', label: 'Road Crack' },
  { value: 'waterlogging', label: 'Waterlogging' },
  { value: 'surface_damage', label: 'Surface Damage' },
  { value: 'shoulder_erosion', label: 'Shoulder Erosion' },
  { value: 'drainage_blockage', label: 'Drainage Blockage' },
  { value: 'signage_hazard', label: 'Signage / Safety Hazard' },
  { value: 'other', label: 'Other' }
];

export default function CitizenSubmitComplaint() {
  const { navigate } = useRouter();
  const [form, setForm] = useState({
    title: '',
    category: 'pothole',
    description: '',
    latitude: '',
    longitude: '',
    location_accuracy_m: ''
  });
  const [files, setFiles] = useState([]);
  const [capturingGps, setCapturingGps] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});

  const update = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setFieldErrors((prev) => {
      if (!prev[key]) return prev;
      const next = { ...prev };
      delete next[key];
      return next;
    });
  };

  const handleCaptureGps = () => {
    if (!navigator.geolocation) {
      setError('Geolocation is not supported by this browser.');
      return;
    }
    setCapturingGps(true);
    setError('');
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setForm((prev) => ({
          ...prev,
          latitude: coords.latitude.toFixed(6),
          longitude: coords.longitude.toFixed(6),
          location_accuracy_m: coords.accuracy ? String(Math.round(coords.accuracy)) : ''
        }));
        setCapturingGps(false);
      },
      (err) => {
        setError(err?.message || 'Unable to read GPS coordinates.');
        setCapturingGps(false);
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
    );
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setFieldErrors({});
    setSubmitting(true);
    try {
      const created = await submitCitizenComplaint(form, files);
      navigate(`/citizen/complaints/${encodeURIComponent(created.report_id)}`, { replace: true });
    } catch (err) {
      if (err?.fieldErrors && Object.keys(err.fieldErrors).length > 0) {
        setFieldErrors(err.fieldErrors);
      }
      setError(err?.message || 'Unable to submit complaint.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="app-shell admin-page-shell">
      <Navbar />
      <main className="admin-main">
        <section className="admin-content-section">
          <div className="container" style={{ maxWidth: '720px', margin: '0 auto' }}>
            <div className="mb-3">
              <RouteLink to="/citizen/dashboard" className="btn btn-sm btn-outline-secondary">
                &larr; Back to Dashboard
              </RouteLink>
            </div>
            <div className="admin-card" style={{ padding: '2rem' }}>
              <h1 style={{ fontSize: '1.5rem', marginBottom: '0.35rem' }}>Submit Road Complaint</h1>
              <p style={{ color: 'var(--text-secondary)', marginBottom: '1.25rem' }}>
                Provide issue details, GPS coordinates, and optional road photographs. SRAMS will automatically match your coordinates against verified road segments.
              </p>

              {error && (
                <div className="form-alert is-error mb-3" role="alert">
                  <span>{error}</span>
                </div>
              )}

              <form onSubmit={handleSubmit} noValidate>
                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-comp-title">Complaint Title</label>
                  <input
                    id="cit-comp-title"
                    type="text"
                    className={`form-control ${fieldErrors.title ? 'is-invalid' : ''}`}
                    placeholder="e.g., Large pothole near main junction"
                    value={form.title}
                    onChange={(e) => update('title', e.target.value)}
                    required
                  />
                  {fieldErrors.title && <div className="invalid-feedback">{fieldErrors.title}</div>}
                </div>

                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-comp-cat">Category</label>
                  <select
                    id="cit-comp-cat"
                    className={`form-select ${fieldErrors.category ? 'is-invalid' : ''}`}
                    value={form.category}
                    onChange={(e) => update('category', e.target.value)}
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c.value} value={c.value}>{c.label}</option>
                    ))}
                  </select>
                  {fieldErrors.category && <div className="invalid-feedback">{fieldErrors.category}</div>}
                </div>

                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-comp-desc">Description</label>
                  <textarea
                    id="cit-comp-desc"
                    rows={4}
                    className={`form-control ${fieldErrors.description ? 'is-invalid' : ''}`}
                    placeholder="Describe the road defect, severity, and nearby landmark..."
                    value={form.description}
                    onChange={(e) => update('description', e.target.value)}
                    required
                  />
                  {fieldErrors.description && <div className="invalid-feedback">{fieldErrors.description}</div>}
                </div>

                <div className="mb-3">
                  <div className="d-flex justify-content-between align-items-center mb-2">
                    <label className="form-label m-0">Location Coordinates (WGS84)</label>
                    <button
                      type="button"
                      className="btn btn-sm btn-outline-primary"
                      onClick={handleCaptureGps}
                      disabled={capturingGps}
                    >
                      {capturingGps ? 'Capturing GPS...' : 'Use Current GPS Location'}
                    </button>
                  </div>
                  <div className="row g-2">
                    <div className="col-md-5">
                      <input
                        type="number"
                        step="any"
                        className={`form-control ${fieldErrors.location ? 'is-invalid' : ''}`}
                        placeholder="Latitude (e.g. 18.5204)"
                        value={form.latitude}
                        onChange={(e) => update('latitude', e.target.value)}
                        required
                      />
                    </div>
                    <div className="col-md-5">
                      <input
                        type="number"
                        step="any"
                        className={`form-control ${fieldErrors.location ? 'is-invalid' : ''}`}
                        placeholder="Longitude (e.g. 73.8567)"
                        value={form.longitude}
                        onChange={(e) => update('longitude', e.target.value)}
                        required
                      />
                    </div>
                    <div className="col-md-2">
                      <input
                        type="number"
                        step="any"
                        className="form-control"
                        placeholder="Acc (m)"
                        value={form.location_accuracy_m}
                        onChange={(e) => update('location_accuracy_m', e.target.value)}
                      />
                    </div>
                  </div>
                  {fieldErrors.location && (
                    <div className="text-danger small mt-1">{fieldErrors.location}</div>
                  )}
                </div>

                <div className="mb-4">
                  <label className="form-label" htmlFor="cit-comp-files">
                    Road Photographs (JPG, PNG, WEBP — optional, up to 10 files)
                  </label>
                  <input
                    id="cit-comp-files"
                    type="file"
                    multiple
                    accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                    className={`form-control ${fieldErrors.attachments ? 'is-invalid' : ''}`}
                    onChange={(e) => setFiles(Array.from(e.target.files || []))}
                  />
                  {files.length > 0 && (
                    <div className="small text-muted mt-1">{files.length} file(s) selected</div>
                  )}
                  {fieldErrors.attachments && (
                    <div className="invalid-feedback">{fieldErrors.attachments}</div>
                  )}
                </div>

                <button
                  type="submit"
                  className="btn btn-primary w-100"
                  disabled={submitting}
                >
                  {submitting ? 'Submitting Complaint...' : 'Submit Complaint'}
                </button>
              </form>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
