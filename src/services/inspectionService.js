/**
 * Civil Engineer Road Inspection API Client.
 *
 * Uses existing HTTP-only session cookies and engineer CSRF tokens.
 * Never exposes technical errors or server paths to the UI.
 */

import { ensureEngineerCsrfToken } from './engineerAuthService';

const INSPECTION_API_BASE = '/api/engineer/inspections';
const ADMIN_INSPECTION_API_BASE = '/api/admin/inspections';
const REQUEST_TIMEOUT_MS = 30000;
const GENERIC_ERROR = 'Unable to process your inspection request right now. Please try again.';

export class InspectionApiError extends Error {
  constructor(message, { status = 0, code = 'INSPECTION_ERROR', fieldErrors = {} } = {}) {
    super(message || GENERIC_ERROR);
    this.name = 'InspectionApiError';
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
}

async function inspectionFetch(url, options = {}) {
  const controller = new AbortController();
  const timerId = globalThis.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    return await fetch(url, {
      ...options,
      credentials: 'include',
      signal: controller.signal
    });
  } finally {
    globalThis.clearTimeout(timerId);
  }
}

async function parseInspectionResponse(response, fallbackMessage = GENERIC_ERROR) {
  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok || !body?.success) {
    const message =
      typeof body?.error?.message === 'string' && body.error.message
        ? body.error.message
        : fallbackMessage;
    throw new InspectionApiError(message, {
      status: response.status,
      code: body?.error?.code || 'INSPECTION_FAILED',
      fieldErrors:
        body?.error?.fields && typeof body.error.fields === 'object' ? body.error.fields : {}
    });
  }

  return body;
}

export async function fetchInspectionInitContext(assignmentId = '') {
  const query = assignmentId ? `?assignment_id=${encodeURIComponent(assignmentId)}` : '';
  let response;
  try {
    response = await inspectionFetch(`${INSPECTION_API_BASE}/init${query}`, {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });
  } catch {
    throw new InspectionApiError('Unable to initialize a new inspection right now.');
  }
  const body = await parseInspectionResponse(
    response,
    'Unable to initialize a new inspection right now.'
  );
  return body.context;
}

export async function listEngineerInspections(status = '') {
  const query = status ? `?status=${encodeURIComponent(status)}` : '';
  let response;
  try {
    response = await inspectionFetch(`${INSPECTION_API_BASE}${query}`, {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });
  } catch {
    throw new InspectionApiError('Unable to load your inspections right now.');
  }
  const body = await parseInspectionResponse(
    response,
    'Unable to load your inspections right now.'
  );
  return Array.isArray(body.inspections) ? body.inspections : [];
}

export async function fetchEngineerInspection(inspectionId) {
  let response;
  try {
    response = await inspectionFetch(
      `${INSPECTION_API_BASE}/${encodeURIComponent(inspectionId)}`,
      {
        method: 'GET',
        headers: { Accept: 'application/json' }
      }
    );
  } catch {
    throw new InspectionApiError('Unable to load this inspection right now.');
  }
  const body = await parseInspectionResponse(
    response,
    'Unable to load this inspection right now.'
  );
  return body.inspection;
}

export async function saveInspectionDraft(payload) {
  const csrfToken = await ensureEngineerCsrfToken();
  let response;
  try {
    response = await inspectionFetch(`${INSPECTION_API_BASE}/draft`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
      },
      body: JSON.stringify(payload)
    });
  } catch {
    throw new InspectionApiError('Unable to save draft right now. Please try again.');
  }
  const body = await parseInspectionResponse(
    response,
    'Unable to save draft right now. Please try again.'
  );
  return body.inspection;
}

export async function uploadInspectionPhotos(inspectionId, files) {
  const csrfToken = await ensureEngineerCsrfToken();
  const formData = new FormData();
  Array.from(files).forEach((file) => {
    formData.append('photographs', file);
  });

  let response;
  try {
    response = await inspectionFetch(
      `${INSPECTION_API_BASE}/${encodeURIComponent(inspectionId)}/photos`,
      {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
        },
        body: formData
      }
    );
  } catch {
    throw new InspectionApiError('Unable to upload photographs right now. Please try again.');
  }
  const body = await parseInspectionResponse(
    response,
    'Unable to upload photographs right now. Please try again.'
  );
  return body.inspection;
}

export async function replaceInspectionPhoto(inspectionId, photoId, file) {
  const csrfToken = await ensureEngineerCsrfToken();
  const formData = new FormData();
  formData.append('photograph', file);

  let response;
  try {
    response = await inspectionFetch(
      `${INSPECTION_API_BASE}/${encodeURIComponent(inspectionId)}/photos/${encodeURIComponent(photoId)}`,
      {
        method: 'PUT',
        headers: {
          Accept: 'application/json',
          ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
        },
        body: formData
      }
    );
  } catch {
    throw new InspectionApiError('Unable to replace photograph right now. Please try again.');
  }
  const body = await parseInspectionResponse(
    response,
    'Unable to replace photograph right now. Please try again.'
  );
  return body.inspection;
}

export async function deleteInspectionPhoto(inspectionId, photoId) {
  const csrfToken = await ensureEngineerCsrfToken();
  let response;
  try {
    response = await inspectionFetch(
      `${INSPECTION_API_BASE}/${encodeURIComponent(inspectionId)}/photos/${encodeURIComponent(photoId)}`,
      {
        method: 'DELETE',
        headers: {
          Accept: 'application/json',
          ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
        }
      }
    );
  } catch {
    throw new InspectionApiError('Unable to remove photograph right now. Please try again.');
  }
  const body = await parseInspectionResponse(
    response,
    'Unable to remove photograph right now. Please try again.'
  );
  return body.inspection;
}

export async function submitInspection(inspectionId, payload = null) {
  const csrfToken = await ensureEngineerCsrfToken();
  let response;
  try {
    response = await inspectionFetch(
      `${INSPECTION_API_BASE}/${encodeURIComponent(inspectionId)}/submit`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
          ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
        },
        body: JSON.stringify(payload || {})
      }
    );
  } catch {
    throw new InspectionApiError('Unable to submit the inspection right now. Please try again.');
  }
  const body = await parseInspectionResponse(
    response,
    'Unable to submit the inspection right now. Please try again.'
  );
  return body.inspection;
}

export async function listAdminInspections() {
  let response;
  try {
    response = await inspectionFetch(ADMIN_INSPECTION_API_BASE, {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });
  } catch {
    throw new InspectionApiError('Unable to load submitted inspections right now.');
  }
  const body = await parseInspectionResponse(
    response,
    'Unable to load submitted inspections right now.'
  );
  return Array.isArray(body.inspections) ? body.inspections : [];
}

export async function fetchAdminInspection(inspectionId) {
  let response;
  try {
    response = await inspectionFetch(
      `${ADMIN_INSPECTION_API_BASE}/${encodeURIComponent(inspectionId)}`,
      {
        method: 'GET',
        headers: { Accept: 'application/json' }
      }
    );
  } catch {
    throw new InspectionApiError('Unable to load inspection details right now.');
  }
  const body = await parseInspectionResponse(
    response,
    'Unable to load inspection details right now.'
  );
  return body.inspection;
}
