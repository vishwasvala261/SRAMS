/**
 * Inspection Assignment & Road Lookup API Client (Admin Portal + Engineer Portal).
 *
 * Uses existing HTTP-only session cookies and isolated Admin/Engineer CSRF tokens.
 * Never exposes technical implementation errors to users.
 */

import { ensureAdminCsrfToken } from './authService.js';
import { ensureEngineerCsrfToken } from './engineerAuthService.js';

const REQUEST_TIMEOUT_MS = 20000;
const GENERIC_ERROR = 'Unable to process this request right now. Please try again.';

export class AssignmentApiError extends Error {
  constructor(message, { status = 0, code = 'ASSIGNMENT_ERROR', fieldErrors = {} } = {}) {
    super(message || GENERIC_ERROR);
    this.name = 'AssignmentApiError';
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
}

async function apiFetch(url, options = {}) {
  const controller = new AbortController();
  const externalSignal = options.signal;
  const abortFromExternal = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener('abort', abortFromExternal, { once: true });
    }
  }
  const timerId = globalThis.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    return await fetch(url, {
      ...options,
      credentials: 'include',
      signal: controller.signal
    });
  } finally {
    globalThis.clearTimeout(timerId);
    if (externalSignal) {
      externalSignal.removeEventListener('abort', abortFromExternal);
    }
  }
}

async function parseJsonResponse(response, fallbackMessage = GENERIC_ERROR) {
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
    throw new AssignmentApiError(message, {
      status: response.status,
      code: body?.error?.code || 'ASSIGNMENT_FAILED',
      fieldErrors:
        body?.error?.fields && typeof body.error.fields === 'object' ? body.error.fields : {}
    });
  }

  return body;
}

/* --------------------------------------------------------------------------
   Administration Endpoints
   -------------------------------------------------------------------------- */

export async function lookupRoadById(roadId) {
  let response;
  try {
    response = await apiFetch(
      `/api/admin/roads/lookup?road_id=${encodeURIComponent(roadId || '')}`,
      {
        method: 'GET',
        headers: { Accept: 'application/json' }
      }
    );
  } catch {
    return {
      available: false,
      found: false,
      road_id: roadId || '',
      location: '',
      source: 'manual',
      message: 'Unable to retrieve road location automatically. Please enter the location manually.'
    };
  }
  try {
    return await parseJsonResponse(response);
  } catch {
    return {
      available: false,
      found: false,
      road_id: roadId || '',
      location: '',
      source: 'manual',
      message: 'Unable to retrieve road location automatically. Please enter the location manually.'
    };
  }
}

export async function listAdminAssignments({
  search = '',
  status = '',
  deadlineStatus = '',
  engineerId = '',
  sort = 'asc',
  page = 1,
  pageSize = 20
} = {}) {
  const params = new URLSearchParams();
  if (search) params.set('search', search);
  if (status) params.set('status', status);
  if (deadlineStatus) params.set('deadline_status', deadlineStatus);
  if (engineerId) params.set('engineer_id', engineerId);
  if (sort) params.set('sort', sort);
  params.set('page', String(page));
  params.set('page_size', String(pageSize));

  let response;
  try {
    response = await apiFetch(`/api/admin/inspections/assignments?${params.toString()}`, {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });
  } catch {
    throw new AssignmentApiError('Unable to load scheduled inspections right now.');
  }
  return parseJsonResponse(response, 'Unable to load scheduled inspections right now.');
}

export async function fetchAdminAssignment(assignmentId) {
  let response;
  try {
    response = await apiFetch(
      `/api/admin/inspections/assignments/${encodeURIComponent(assignmentId)}`,
      {
        method: 'GET',
        headers: { Accept: 'application/json' }
      }
    );
  } catch {
    throw new AssignmentApiError('Unable to load assignment details right now.');
  }
  const body = await parseJsonResponse(response, 'Unable to load assignment details right now.');
  return body.assignment;
}

export async function createAdminAssignment(payload) {
  const csrfToken = await ensureAdminCsrfToken();
  let response;
  try {
    response = await apiFetch('/api/admin/inspections/assignments', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
      },
      body: JSON.stringify(payload)
    });
  } catch {
    throw new AssignmentApiError('Unable to schedule the inspection right now. Please try again.');
  }
  return parseJsonResponse(
    response,
    'Unable to schedule the inspection right now. Please try again.'
  );
}

export async function validateAdminInspectionLocation(payload, { signal, role = 'admin' } = {}) {
  const csrfToken =
    role === 'engineer' ? await ensureEngineerCsrfToken() : await ensureAdminCsrfToken();
  let response;
  try {
    response = await fetch('/api/v1/inspection-locations/validate', {
      method: 'POST',
      credentials: 'include',
      signal,
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
      },
      body: JSON.stringify(payload)
    });
  } catch (err) {
    if (err?.name === 'AbortError') throw err;
    throw new AssignmentApiError('Unable to validate this map location right now.');
  }
  const body = await parseJsonResponse(response, 'Unable to validate this map location.');
  return body.data;
}

export async function searchAdminInspectionLocations(query, { signal, internalOnly = false } = {}) {
  const internalParam = internalOnly ? '&internal_only=1' : '';
  const response = await fetch(`/api/v1/inspection-locations/search?q=${encodeURIComponent(query)}${internalParam}`, {
    credentials: 'include',
    headers: { Accept: 'application/json' },
    signal
  });
  const body = await parseJsonResponse(response, 'Unable to search geographic areas right now.');
  return body.data;
}

export async function fetchAssignedRoads({ q = '', signal } = {}) {
  const query = q && q.trim() ? `?q=${encodeURIComponent(q.trim())}` : '';
  let response;
  try {
    response = await apiFetch(`/api/v1/assignments/assigned-roads${query}`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal
    });
  } catch (err) {
    if (err?.name === 'AbortError') throw err;
    throw new AssignmentApiError('Unable to load previously assigned roads right now.');
  }
  const body = await parseJsonResponse(
    response,
    'Unable to load previously assigned roads right now.'
  );
  return body.data || { items: [], total: 0 };
}

export async function updateAdminAssignment(assignmentId, payload) {
  const csrfToken = await ensureAdminCsrfToken();
  let response;
  try {
    response = await apiFetch(
      `/api/admin/inspections/assignments/${encodeURIComponent(assignmentId)}`,
      {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
          ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
        },
        body: JSON.stringify(payload)
      }
    );
  } catch {
    throw new AssignmentApiError('Unable to update the assignment right now. Please try again.');
  }
  return parseJsonResponse(response, 'Unable to update the assignment right now. Please try again.');
}

/* --------------------------------------------------------------------------
   Engineer Endpoints
   -------------------------------------------------------------------------- */

export async function listEngineerAssignments() {
  let response;
  try {
    response = await apiFetch('/api/engineer/inspections/assignments', {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });
  } catch {
    throw new AssignmentApiError('Unable to load your inspection assignments right now.');
  }
  const body = await parseJsonResponse(
    response,
    'Unable to load your inspection assignments right now.'
  );
  return Array.isArray(body.assignments) ? body.assignments : [];
}

export async function fetchEngineerAssignment(assignmentId) {
  let response;
  try {
    response = await apiFetch(
      `/api/engineer/inspections/assignments/${encodeURIComponent(assignmentId)}`,
      {
        method: 'GET',
        headers: { Accept: 'application/json' }
      }
    );
  } catch {
    throw new AssignmentApiError('Unable to load assignment details right now.');
  }
  const body = await parseJsonResponse(response, 'Unable to load assignment details right now.');
  return body.assignment;
}

export async function updateEngineerAssignment(assignmentId, payload) {
  const csrfToken = await ensureEngineerCsrfToken();
  let response;
  try {
    response = await apiFetch(
      `/api/engineer/inspections/assignments/${encodeURIComponent(assignmentId)}`,
      {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
          ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
        },
        body: JSON.stringify(payload)
      }
    );
  } catch {
    throw new AssignmentApiError('Unable to update the assignment right now. Please try again.');
  }
  return parseJsonResponse(response, 'Unable to update the assignment right now. Please try again.');
}

export async function startEngineerAssignment(assignmentId) {
  const csrfToken = await ensureEngineerCsrfToken();
  let response;
  try {
    response = await apiFetch(
      `/api/engineer/inspections/assignments/${encodeURIComponent(assignmentId)}/start`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
          ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
        },
        body: JSON.stringify({})
      }
    );
  } catch {
    throw new AssignmentApiError('Unable to start this inspection right now. Please try again.');
  }
  const body = await parseJsonResponse(
    response,
    'Unable to start this inspection right now. Please try again.'
  );
  return body.assignment;
}

export async function listDepartmentPeerEngineers() {
  let response;
  try {
    response = await apiFetch('/api/engineer/inspections/assignments/department-engineers', {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });
  } catch {
    return [];
  }
  try {
    const body = await parseJsonResponse(response);
    return Array.isArray(body.engineers) ? body.engineers : [];
  } catch {
    return [];
  }
}

export async function checkRoadAssignmentWarning(roadId) {
  const clean = (roadId || '').trim();
  if (!clean) {
    return { active_assignment_exists: false, warning: '' };
  }
  try {
    const response = await apiFetch(
      `/api/engineer/inspections/road-status?road_id=${encodeURIComponent(clean)}`,
      {
        method: 'GET',
        headers: { Accept: 'application/json' }
      }
    );
    const body = await parseJsonResponse(response);
    return {
      active_assignment_exists: Boolean(body.active_assignment_exists),
      warning: body.warning || ''
    };
  } catch {
    return { active_assignment_exists: false, warning: '' };
  }
}
