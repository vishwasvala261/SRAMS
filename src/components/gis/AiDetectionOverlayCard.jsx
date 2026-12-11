import React from 'react';

const SEVERITY_COLORS = {
  immediate: '#7e22ce',
  high: '#dc2626',
  medium: '#d97706',
  low: '#16a34a',
};

function severityColor(severity) {
  return SEVERITY_COLORS[String(severity || '').trim().toLowerCase()] || '#2563eb';
}

function formatDamageLabel(damageType) {
  return String(damageType || 'road_damage').replace(/_/g, ' ');
}

export default function AiDetectionOverlayCard({
  imageUrl,
  altText,
  filename,
  detections = [],
}) {
  const boxDetections = detections.filter(
    (d) =>
      d?.bounding_box &&
      typeof d.bounding_box.x1 === 'number' &&
      typeof d.bounding_box.y1 === 'number' &&
      typeof d.bounding_box.x2 === 'number' &&
      typeof d.bounding_box.y2 === 'number'
  );

  return (
    <div className="border rounded p-2 d-flex flex-column gap-2" style={{ background: '#ffffff' }}>
      <div style={{ position: 'relative', width: '100%', overflow: 'hidden', borderRadius: '6px' }}>
        <img
          src={imageUrl}
          alt={altText || filename || 'Road damage photograph'}
          style={{ width: '100%', height: '200px', objectFit: 'cover', display: 'block' }}
        />
        {boxDetections.length > 0 && (
          <svg
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            style={{
              position: 'absolute',
              inset: 0,
              width: '100%',
              height: '100%',
              pointerEvents: 'none',
            }}
            aria-label="AI bounding box detections"
          >
            {boxDetections.map((det, idx) => {
              const { x1, y1, x2, y2 } = det.bounding_box;
              const x = Math.max(0, Math.min(100, x1 * 100));
              const y = Math.max(0, Math.min(100, y1 * 100));
              const w = Math.max(1, Math.min(100 - x, (x2 - x1) * 100));
              const h = Math.max(1, Math.min(100 - y, (y2 - y1) * 100));
              const color = severityColor(det.severity);
              return (
                <g key={det.detection_id || idx}>
                  <rect
                    x={x}
                    y={y}
                    width={w}
                    height={h}
                    fill="none"
                    stroke={color}
                    strokeWidth="0.9"
                  />
                  <rect
                    x={x}
                    y={Math.max(0, y - 6)}
                    width={Math.min(100 - x, 46)}
                    height="6"
                    fill={color}
                  />
                  <text
                    x={x + 1}
                    y={Math.max(4.5, y - 1.4)}
                    fill="#ffffff"
                    fontSize="3.6"
                    fontWeight="600"
                  >
                    {formatDamageLabel(det.damage_type)} {Math.round((det.confidence || 0) * 100)}%
                  </text>
                </g>
              );
            })}
          </svg>
        )}
      </div>

      {filename && <div className="small text-truncate text-muted">{filename}</div>}

      {detections.length > 0 ? (
        <div className="d-flex flex-column gap-1">
          {detections.map((d, idx) => {
            const color = severityColor(d.severity);
            return (
              <div
                key={d.detection_id || idx}
                className="small p-1 rounded border"
                style={{ borderLeft: `3px solid ${color}` }}
              >
                <div className="d-flex justify-content-between align-items-center">
                  <strong style={{ textTransform: 'capitalize' }}>
                    {formatDamageLabel(d.damage_type)}
                  </strong>
                  <span>{Math.round(Number(d.confidence || 0) * 100)}%</span>
                </div>
                <div className="text-muted" style={{ fontSize: '0.78rem' }}>
                  Extent: <strong>{d.extent || 'N/A'}</strong>
                  {d.area_percentage != null ? ` (${Number(d.area_percentage).toFixed(2)}%)` : ''}
                  {' · '}
                  Severity: <strong style={{ color }}>{d.severity}</strong>
                  {d.severity_score != null ? ` (${Number(d.severity_score).toFixed(1)})` : ''}
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="small text-muted">No AI damage detections on this photograph.</div>
      )}
    </div>
  );
}
