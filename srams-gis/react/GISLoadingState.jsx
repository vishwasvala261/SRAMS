import React from 'react';

export default function GISLoadingState({ message = 'Loading national GIS data...' }) {
  return (
    <div className="gis-loading-pill" role="status" aria-live="polite">
      <span className="gis-inline-spinner" aria-hidden="true" />
      <span>{message}</span>
    </div>
  );
}
