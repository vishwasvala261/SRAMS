import React, { useEffect, useState } from 'react';
import { CITIZEN_ISSUE_TYPE_META, MAX_IMAGE_UPLOAD_BYTES } from '../core/constants.ts';
import { createGisClient } from '../core/gisClient.ts';

const fallbackClient = createGisClient();
const ALLOWED_MIME_TYPES = new Set(['image/jpeg', 'image/jpg', 'image/png', 'image/webp']);

export default function CitizenReportForm({
  gisClient = null,
  pickedLocation = null,
  onPickModeChange = null,
  onReportSubmitted = null,
  onClose = null,
}) {
  const [latitude, setLatitude] = useState(
    pickedLocation?.lat != null ? String(pickedLocation.lat.toFixed(6)) : ''
  );
  const [longitude, setLongitude] = useState(
    pickedLocation?.lon != null ? String(pickedLocation.lon.toFixed(6)) : ''
  );
  const [accuracyM, setAccuracyM] = useState('10');
  const [bearingDeg, setBearingDeg] = useState('');
  const [capturedAt, setCapturedAt] = useState('');
  const [issueType, setIssueType] = useState('pothole');
  const [description, setDescription] = useState('');
  const [imageFile, setImageFile] = useState(null);
  const [pickOnMap, setPickOnMap] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [gpsStatus, setGpsStatus] = useState('');
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  useEffect(() => {
    if (pickedLocation && Number.isFinite(pickedLocation.lat) && Number.isFinite(pickedLocation.lon)) {
      setLatitude(pickedLocation.lat.toFixed(6));
      setLongitude(pickedLocation.lon.toFixed(6));
      setCapturedAt(new Date().toISOString());
      setPickOnMap(false);
      if (typeof onPickModeChange === 'function') onPickModeChange(false);
    }
  }, [pickedLocation, onPickModeChange]);

  const handleUseGps = () => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setGpsStatus('Browser GPS unavailable; use Pick on Map or enter WGS84 coordinates manually.');
      return;
    }
    setGpsStatus('Acquiring GPS fix...');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(pos.coords.latitude.toFixed(6));
        setLongitude(pos.coords.longitude.toFixed(6));
        setCapturedAt(new Date(pos.timestamp || Date.now()).toISOString());
        if (Number.isFinite(pos.coords.accuracy)) {
          setAccuracyM(String(Math.round(pos.coords.accuracy)));
        }
        if (Number.isFinite(pos.coords.heading) && pos.coords.heading >= 0 && pos.coords.heading <= 360) {
          setBearingDeg(String(Math.round(pos.coords.heading)));
        }
        setGpsStatus(
          `GPS fix captured (±${Math.round(pos.coords.accuracy || 15)} m accuracy).`
        );
      },
      () => {
        setGpsStatus('GPS permission denied; use Pick on Map or type coordinates.');
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  const handleTogglePick = () => {
    const next = !pickOnMap;
    setPickOnMap(next);
    if (typeof onPickModeChange === 'function') onPickModeChange(next);
  };

  const handleFileChange = (e) => {
    const file = e.target.files?.[0] || null;
    if (!file) {
      setImageFile(null);
      return;
    }
    if (file.type && !ALLOWED_MIME_TYPES.has(file.type.toLowerCase())) {
      setError('Unsupported photo format. Use JPEG, PNG, or WEBP.');
      setImageFile(null);
      return;
    }
    if (file.size > MAX_IMAGE_UPLOAD_BYTES) {
      setError(`Photo exceeds the ${Math.round(MAX_IMAGE_UPLOAD_BYTES / (1024 * 1024))} MB upload limit.`);
      setImageFile(null);
      return;
    }
    setError('');
    setImageFile(file);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setResult(null);

    const latNum = Number(latitude);
    const lonNum = Number(longitude);
    const accNum = accuracyM.trim() ? Number(accuracyM) : null;
    const bearingNum = bearingDeg.trim() ? Number(bearingDeg) : null;

    if (!Number.isFinite(latNum) || latNum < -90 || latNum > 90) {
      setError('Enter a valid latitude between -90 and 90.');
      return;
    }
    if (!Number.isFinite(lonNum) || lonNum < -180 || lonNum > 180) {
      setError('Enter a valid longitude between -180 and 180.');
      return;
    }
    if (accNum !== null && (!Number.isFinite(accNum) || accNum < 0)) {
      setError('GPS accuracy must be zero or positive.');
      return;
    }
    if (bearingNum !== null && (!Number.isFinite(bearingNum) || bearingNum < 0 || bearingNum > 360)) {
      setError('Camera bearing must be between 0 and 360 degrees.');
      return;
    }

    const client = gisClient || fallbackClient;
    setSubmitting(true);
    try {
      const submitted = await client.submitCitizenReport({
        latitude: latNum,
        longitude: lonNum,
        locationAccuracyM: accNum,
        cameraBearingDeg: bearingNum,
        capturedAt: capturedAt || new Date().toISOString(),
        issueType,
        description: description.trim(),
        imageFile,
      });
      setResult(submitted);
      setDescription('');
      setImageFile(null);
      if (typeof onReportSubmitted === 'function') {
        onReportSubmitted(submitted);
      }
    } catch (err) {
      setError(err.message || 'Unable to submit citizen road report.');
    } finally {
      setSubmitting(false);
    }
  };

  const activeClient = gisClient || fallbackClient;

  return (
    <div className="gis-card gis-report-composer" aria-live="polite">
      <div className="gis-inspect-header" style={{ marginBottom: '0.5rem' }}>
        <h3 className="gis-card-title" style={{ marginBottom: 0 }}>
          Citizen Geotagged Road Report
        </h3>
        {typeof onClose === 'function' && (
          <button type="button" className="gis-btn-inline" onClick={onClose}>
            Close
          </button>
        )}
      </div>

      <p className="gis-card-hint">
        Matched spatially to active SRAMS road segments within 35 m. Uploaded photos have EXIF metadata stripped and detected faces/plates automatically redacted server-side; raw uploads remain isolated and fail closed if privacy checks cannot complete.
      </p>

      <div className="gis-report-loc-actions">
        <button type="button" className="gis-btn gis-btn-outline gis-btn-sm" onClick={handleUseGps}>
          Use Browser GPS
        </button>
        <button
          type="button"
          className={`gis-btn gis-btn-sm ${pickOnMap ? 'gis-btn-teal' : 'gis-btn-outline'}`}
          onClick={handleTogglePick}
        >
          {pickOnMap ? 'Click Map Now...' : 'Pick Coordinates on Map'}
        </button>
      </div>
      {gpsStatus && <p className="gis-muted-note" style={{ marginTop: '0.35rem' }}>{gpsStatus}</p>}

      <form className="gis-filter-stack" style={{ marginTop: '0.6rem' }} onSubmit={handleSubmit}>
        <label className="gis-field-label">
          <span>Issue Type</span>
          <select
            className="gis-input"
            value={issueType}
            onChange={(e) => setIssueType(e.target.value)}
          >
            {CITIZEN_ISSUE_TYPE_META.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </label>

        <div className="gis-two-col">
          <label className="gis-field-label">
            <span>Latitude</span>
            <input
              type="number"
              step="any"
              className="gis-input"
              placeholder="Latitude (WGS84)"
              value={latitude}
              onChange={(e) => setLatitude(e.target.value)}
              required
            />
          </label>
          <label className="gis-field-label">
            <span>Longitude</span>
            <input
              type="number"
              step="any"
              className="gis-input"
              placeholder="Longitude (WGS84)"
              value={longitude}
              onChange={(e) => setLongitude(e.target.value)}
              required
            />
          </label>
        </div>

        <div className="gis-two-col">
          <label className="gis-field-label">
            <span>GPS Accuracy (m)</span>
            <input
              type="number"
              step="1"
              min="0"
              className="gis-input"
              value={accuracyM}
              onChange={(e) => setAccuracyM(e.target.value)}
            />
          </label>
          <label className="gis-field-label">
            <span>Camera Bearing (0-360&deg;)</span>
            <input
              type="number"
              step="1"
              min="0"
              max="360"
              placeholder="Optional"
              className="gis-input"
              value={bearingDeg}
              onChange={(e) => setBearingDeg(e.target.value)}
            />
          </label>
        </div>

        <label className="gis-field-label">
          <span>Damage Description</span>
          <textarea
            rows={2}
            className="gis-input"
            placeholder="Describe pothole, surface crack, waterlogging, or lane hazard..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={2000}
          />
        </label>

        <label className="gis-field-label">
          <span>Road Photo Evidence (optional, JPEG/PNG/WEBP &le; 10 MB)</span>
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            capture="environment"
            className="gis-input"
            onChange={handleFileChange}
          />
        </label>

        {error && <p className="gis-field-error">{error}</p>}

        {result && (
          <div className="gis-report-success" role="status">
            <strong>Report Submitted ({result.report_id.slice(0, 8)}&hellip;)</strong>
            <div>
              Issue: <strong>{result.issue_type || issueType}</strong>
              {' · '}Match: <strong>{result.matching_status}</strong>
              {result.match_distance_m != null && ` (${result.match_distance_m} m)`}
            </div>
            <div>
              Privacy: <strong>{result.privacy_status}</strong>
              {(Number(result.faces_detected) > 0 || Number(result.plates_detected) > 0) &&
                ` · Redacted ${result.faces_detected || 0} face(s), ${result.plates_detected || 0} plate(s)`}
            </div>
            {(result.ai_status || (Array.isArray(result.ai_detections) && result.ai_detections.length > 0)) && (
              <div>
                AI Analysis ({result.ai_model_version || 'YOLOv8'}):{' '}
                {Array.isArray(result.ai_detections) && result.ai_detections.length > 0 ? (
                  result.ai_detections
                    .map(
                      (det) =>
                        `${String(det.damage_type || '').replace('_', ' ')} (${Math.round(Number(det.confidence || 0) * 100)}%, ${det.severity})`
                    )
                    .join(' · ')
                ) : (
                  <strong>{result.ai_status}</strong>
                )}
              </div>
            )}
            {result.duplicate_of_report_id && (
              <div>Linked to duplicate report cluster: {result.duplicate_group_id.slice(0, 8)}&hellip;</div>
            )}
            {result.processed_image_storage_key && (
              <img
                src={activeClient.getReportPreviewUrl(result.report_id)}
                alt="Sanitized citizen road report preview"
                className="gis-report-thumb"
              />
            )}
          </div>
        )}

        <button type="submit" className="gis-btn gis-btn-primary gis-btn-sm" disabled={submitting}>
          {submitting ? 'Submitting Report...' : 'Submit Citizen Report'}
        </button>
      </form>
    </div>
  );
}
