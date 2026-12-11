import React, { useState } from 'react';

function PreviewThumbnail({ src, reportId }) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) return null;
  return (
    <img
      src={src}
      alt={`EXIF-stripped preview for report ${reportId.slice(0, 8)}`}
      className="gis-report-thumb"
      loading="lazy"
      onError={() => setFailed(true)}
    />
  );
}

export default function ReportHistoryPanel({ reports = [], getPreviewUrl = null }) {
  if (!reports.length) {
    return (
      <div className="gis-subpanel">
        <h4>Citizen Reports</h4>
        <p className="gis-muted-note">No citizen submissions matched to this road segment.</p>
      </div>
    );
  }

  return (
    <div className="gis-subpanel">
      <h4>Matched Reports ({reports.length})</h4>
      <ul className="gis-history-list">
        {reports.map((r) => (
          <li key={r.report_id} className="gis-history-item">
            <div className="hit-top">
              <strong>
                {r.issue_type ? `Citizen tag: ${r.issue_type.replace('_', ' ')} · ` : ''}
                {r.report_id.slice(0, 8)}&hellip;
              </strong>
              <span>{r.matching_status}</span>
            </div>
            <div className="hit-meta">
              <span>Privacy: {r.privacy_status}</span>
              {(Number(r.faces_detected) > 0 || Number(r.plates_detected) > 0) && (
                <span>
                  Blurred: {r.faces_detected || 0} face(s), {r.plates_detected || 0} plate(s)
                </span>
              )}
              {r.processed_image_storage_key && <span>Privacy-safe preview</span>}
              <span>{new Date(r.submitted_at).toLocaleString()}</span>
            </div>
            {Array.isArray(r.ai_detections) && r.ai_detections.length > 0 && (
              <div className="hit-meta" style={{ marginTop: '0.28rem', gap: '0.35rem', flexWrap: 'wrap' }}>
                {r.ai_detections.map((det, idx) => {
                  const sevKey = String(det.severity || '').trim().toLowerCase();
                  const pillStyle =
                    sevKey === 'immediate'
                      ? { background: '#faf5ff', borderColor: '#c084fc', color: '#6b21a8' }
                      : sevKey === 'high'
                      ? { background: '#fef2f2', borderColor: '#fca5a5', color: '#991b1b' }
                      : sevKey === 'medium'
                      ? { background: '#fffbeb', borderColor: '#fcd34d', color: '#92400e' }
                      : { background: '#f0fdf4', borderColor: '#86efac', color: '#166534' };
                  return (
                    <span
                      key={det.detection_id || `${r.report_id}-det-${idx}`}
                      className="gis-pill"
                      style={pillStyle}
                    >
                      AI ({det.model_version}): {String(det.damage_type || '').replace(/_/g, ' ')}{' '}
                      {Math.round(Number(det.confidence || 0) * 100)}%
                      {det.extent ? ` · ${det.extent}` : ''} ({det.severity}
                      {det.severity_score != null ? ` ${Number(det.severity_score).toFixed(0)}` : ''})
                    </span>
                  );
                })}
              </div>
            )}
            {r.description && (
              <p className="gis-muted-note" style={{ marginTop: '0.25rem' }}>
                {r.description}
              </p>
            )}
            {r.processed_image_storage_key && typeof getPreviewUrl === 'function' && (
              <PreviewThumbnail src={getPreviewUrl(r.report_id)} reportId={r.report_id} />
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
