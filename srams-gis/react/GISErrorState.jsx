import React from 'react';

export default function GISErrorState({ message, onRetry }) {
  if (!message) return null;
  return (
    <div className="gis-error-banner" role="alert" aria-live="assertive">
      <div className="gis-error-content">
        <svg
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="10" />
          <line x1="12" y1="8" x2="12" y2="12" />
          <line x1="12" y1="16" x2="12.01" y2="16" />
        </svg>
        <span>{message}</span>
      </div>
      {onRetry && (
        <button type="button" className="gis-btn-inline" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}
