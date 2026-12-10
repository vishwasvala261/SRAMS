import React, { useEffect, useRef, useState } from 'react';
import { AdminUiIcon } from '../../Icons.jsx';
import {
  MAX_INSPECTION_PHOTOS,
  MIN_INSPECTION_PHOTOS,
  formatPhotoFileSize,
  validateSelectedImageFiles
} from './inspectionOptions.js';

export default function InspectionPhotoUploader({
  photos = [],
  uploading = false,
  busyPhotoId = '',
  disabled = false,
  error = '',
  onUploadFiles,
  onReplacePhoto,
  onDeletePhoto
}) {
  const addInputRef = useRef(null);
  const replaceInputRef = useRef(null);
  const [replaceTargetId, setReplaceTargetId] = useState('');
  const [localError, setLocalError] = useState('');
  const [isDragOver, setIsDragOver] = useState(false);

  const count = photos.length;
  const requirementMet = count >= MIN_INSPECTION_PHOTOS;
  const remainingNeeded = Math.max(0, MIN_INSPECTION_PHOTOS - count);
  const progressPct = Math.min(100, Math.round((count / MIN_INSPECTION_PHOTOS) * 100));
  const combinedError = localError || (requirementMet ? '' : error);

  useEffect(() => {
    if (requirementMet && localError) {
      setLocalError('');
    }
  }, [requirementMet, localError]);

  const processFiles = async (fileList) => {
    const { validFiles, error: checkError } = validateSelectedImageFiles(fileList, count);
    if (checkError) {
      setLocalError(checkError);
      return;
    }
    setLocalError('');
    if (validFiles.length > 0 && onUploadFiles) {
      await onUploadFiles(validFiles);
    }
  };

  const handleAddChange = async (event) => {
    const selected = event.target.files;
    await processFiles(selected);
    event.target.value = '';
  };

  const handleDragOver = (event) => {
    event.preventDefault();
    event.stopPropagation();
    if (!disabled && !uploading && count < MAX_INSPECTION_PHOTOS) {
      setIsDragOver(true);
    }
  };

  const handleDragLeave = (event) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragOver(false);
  };

  const handleDrop = async (event) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragOver(false);
    if (disabled || uploading || count >= MAX_INSPECTION_PHOTOS) return;
    if (event.dataTransfer?.files?.length) {
      await processFiles(event.dataTransfer.files);
    }
  };

  const triggerReplace = (photoId) => {
    setReplaceTargetId(photoId);
    if (replaceInputRef.current) {
      replaceInputRef.current.click();
    }
  };

  const handleReplaceChange = async (event) => {
    const selected = event.target.files;
    const targetId = replaceTargetId;
    event.target.value = '';
    setReplaceTargetId('');
    if (!targetId || !selected || selected.length === 0) return;

    const { validFiles, error: checkError } = validateSelectedImageFiles([selected[0]], 0);
    if (checkError) {
      setLocalError(checkError);
      return;
    }
    setLocalError('');
    if (validFiles[0] && onReplacePhoto) {
      await onReplacePhoto(targetId, validFiles[0]);
    }
  };

  return (
    <div className="srams-wiz-photo-wrap" data-testid="inspection-section-photos">
      {/* Live photo requirement bar */}
      <div className="srams-wiz-photo-status-bar">
        <div className="srams-wiz-photo-status-text">
          <div className="srams-wiz-photo-status-top">
            <span
              className={`srams-wiz-photo-badge ${requirementMet ? 'is-met' : 'is-pending'}`}
              data-testid="inspection-photo-count"
            >
              <AdminUiIcon name={requirementMet ? 'check' : 'camera'} size={14} />
              <span>
                {count} / {MIN_INSPECTION_PHOTOS} photographs uploaded
              </span>
            </span>
            <span className="srams-wiz-photo-req-copy" data-testid="inspection-photo-req-copy">
              {requirementMet
                ? `Minimum ${MIN_INSPECTION_PHOTOS}-photograph requirement met. You may add up to ${MAX_INSPECTION_PHOTOS} photographs or proceed to the next section.`
                : `${remainingNeeded} more photograph${
                    remainingNeeded > 1 ? 's' : ''
                  } required to continue (incomplete drafts can still be saved anytime).`}
            </span>
          </div>
          <div className="srams-wiz-photo-meter">
            <div
              className={`srams-wiz-photo-meter-fill ${requirementMet ? 'is-met' : ''}`}
              style={{ width: `${progressPct}%` }}
            />
          </div>
        </div>
      </div>

      {/* Drag & Drop + Browse Zone */}
      <div
        className={`srams-wiz-dropzone ${isDragOver ? 'is-drag-over' : ''} ${
          disabled || uploading || count >= MAX_INSPECTION_PHOTOS ? 'is-disabled' : ''
        }`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        data-testid="inspection-photo-dropzone"
      >
        <input
          ref={addInputRef}
          type="file"
          accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
          multiple
          hidden
          onChange={handleAddChange}
          data-testid="inspection-photo-input"
        />
        <input
          ref={replaceInputRef}
          type="file"
          accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
          hidden
          onChange={handleReplaceChange}
          data-testid="inspection-photo-replace-input"
        />

        <div className="srams-wiz-dropzone-icon" aria-hidden="true">
          <AdminUiIcon name="upload" size={24} />
        </div>
        <div className="srams-wiz-dropzone-copy">
          <h4>
            {uploading
              ? 'Uploading Photographs...'
              : count === 0
              ? 'Drag & drop road photographs here'
              : 'Add more road photographs'}
          </h4>
          <p>
            Supports JPG, JPEG, PNG, and WEBP up to 5 MB each (maximum {MAX_INSPECTION_PHOTOS} photos).
          </p>
        </div>
        <button
          type="button"
          className="srams-insp-upload-btn"
          disabled={disabled || uploading || count >= MAX_INSPECTION_PHOTOS}
          onClick={() => addInputRef.current?.click()}
          data-testid="inspection-upload-photos-btn"
        >
          <AdminUiIcon name="camera" size={16} />
          <span>{uploading ? 'Uploading...' : 'Browse Files'}</span>
        </button>
      </div>

      {combinedError && (
        <div
          className="form-alert is-error srams-insp-inline-alert"
          role="alert"
          data-testid="inspection-photo-error"
        >
          <AdminUiIcon name="alert" size={17} />
          <span>{combinedError}</span>
        </div>
      )}

      {photos.length === 0 ? (
        <div className="srams-insp-photo-empty" data-testid="inspection-photo-empty">
          <p>
            No photographs uploaded yet. Upload at least{' '}
            <strong>{MIN_INSPECTION_PHOTOS} photographs</strong> to proceed to Section D (you can
            still save an incomplete draft anytime).
          </p>
        </div>
      ) : (
        <div className="srams-insp-photo-grid" data-testid="inspection-photo-grid">
          {photos.map((photo, index) => {
            const isBusy = busyPhotoId === photo.photo_id;
            return (
              <article
                key={photo.photo_id}
                className="srams-insp-photo-card"
                data-testid={`inspection-photo-card-${index}`}
              >
                <div className="srams-insp-photo-thumb-wrap">
                  <img
                    src={photo.url}
                    alt={`Inspection photograph ${index + 1}: ${photo.original_filename}`}
                    className="srams-insp-photo-thumb"
                    loading="lazy"
                  />
                  <span className="srams-insp-photo-index">#{index + 1}</span>
                </div>
                <div className="srams-insp-photo-meta">
                  <div className="srams-insp-photo-name" title={photo.original_filename}>
                    {photo.original_filename}
                  </div>
                  <div className="srams-insp-photo-dims">
                    {photo.width && photo.height ? `${photo.width}x${photo.height} • ` : ''}
                    {formatPhotoFileSize(photo.file_size_bytes)}
                  </div>
                  <div className="srams-insp-photo-actions">
                    <button
                      type="button"
                      className="srams-insp-photo-action-btn"
                      disabled={disabled || uploading || isBusy}
                      onClick={() => triggerReplace(photo.photo_id)}
                      data-testid={`replace-photo-btn-${index}`}
                    >
                      <AdminUiIcon name="edit" size={13} />
                      <span>Replace</span>
                    </button>
                    <button
                      type="button"
                      className="srams-insp-photo-action-btn is-danger"
                      disabled={disabled || uploading || isBusy}
                      onClick={() => onDeletePhoto && onDeletePhoto(photo.photo_id)}
                      data-testid={`remove-photo-btn-${index}`}
                    >
                      <AdminUiIcon name="trash" size={13} />
                      <span>{isBusy ? 'Removing...' : 'Remove'}</span>
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
