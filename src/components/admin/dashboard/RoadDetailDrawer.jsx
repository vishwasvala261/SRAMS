import React, { useEffect } from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export default function RoadDetailDrawer({
  isOpen = false,
  onClose,
  title = 'Road Details',
  children
}) {
  useEffect(() => {
    if (!isOpen) return undefined;

    const handleKeyDown = (event) => {
      if (event.key === 'Escape' && onClose) {
        onClose();
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  return (
    <div
      className={`srams-detail-drawer-layer ${isOpen ? 'is-open' : ''}`}
      aria-hidden={!isOpen}
      data-testid="road-detail-drawer-slot"
    >
      {isOpen && (
        <div
          className="srams-detail-drawer-backdrop"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <aside
        className={`srams-detail-drawer ${isOpen ? 'is-open' : ''}`}
        role="dialog"
        aria-modal={isOpen ? 'true' : undefined}
        aria-label={title}
      >
        <div className="srams-detail-drawer-header">
          <h2 className="srams-detail-drawer-title">{title}</h2>
          <button
            type="button"
            className="srams-detail-drawer-close"
            onClick={onClose}
            tabIndex={isOpen ? 0 : -1}
            aria-label="Close road details drawer"
            data-testid="road-detail-drawer-close"
          >
            <AdminUiIcon name="close" size={18} />
          </button>
        </div>

        <div className="srams-detail-drawer-body">
          {children || (
            <div className="srams-detail-drawer-empty">
              <p>Select a road record to view detailed segment attributes and maintenance history.</p>
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
