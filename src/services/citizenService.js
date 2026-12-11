/**
 * SRAMS Citizen API Client.
 * Uses HTTP-only session cookies and citizen CSRF tokens.
 */

const CITIZEN_AUTH_BASE = '/api/citizen/auth';
const CITIZEN_API_BASE = '/api/citizen';
const REQUEST_TIMEOUT_MS = 30000;
const GENERIC_ERROR = 'Unable to process your request right now. Please try again.';

let citizenCsrfToken = '';

export function setCitizenCsrfToken(token) {
  citizenCsrfToken = typeof token === 'string' ? token : '';
}

export class CitizenApiError extends Error {
  constructor(message, { status = 0, code = 'CITIZEN_ERROR', fieldErrors = {} } = {}) {
    super(message || GENERIC_ERROR);
    this.name = 'CitizenApiError';
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
}

async function citizenFetch(url, options = {}) {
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

async function parseCitizenResponse(response, fallbackMessage = GENERIC_ERROR) {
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
    throw new CitizenApiError(message, {
      status: response.status,
      code: body?.error?.code || 'CITIZEN_FAILED',
      fieldErrors:
        body?.error?.fields && typeof body.error.fields === 'object' ? body.error.fields : {}
    });
  }
  if (typeof body?.csrf_token === 'string') {
    setCitizenCsrfToken(body.csrf_token);
  }
  return body;
}

export async function ensureCitizenCsrfToken() {
  if (citizenCsrfToken) return citizenCsrfToken;
  const me = await fetchAuthenticatedCitizen();
  return me ? citizenCsrfToken : '';
}

export async function registerCitizen(payload) {
  let response;
  try {
    response = await citizenFetch(`${CITIZEN_AUTH_BASE}/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload)
    });
  } catch {
    throw new CitizenApiError('Unable to reach the server. Please try again.');
  }
  return parseCitizenResponse(response, 'Unable to register right now.');
}

export async function loginCitizen(payload) {
  let response;
  try {
    response = await citizenFetch(`${CITIZEN_AUTH_BASE}/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload)
    });
  } catch {
    throw new CitizenApiError('Unable to reach the server. Please try again.');
  }
  return parseCitizenResponse(response, 'Unable to sign in right now.');
}

export async function fetchAuthenticatedCitizen() {
  let response;
  try {
    response = await citizenFetch(`${CITIZEN_AUTH_BASE}/me`, {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });
  } catch {
    return null;
  }
  if (!response.ok) {
    setCitizenCsrfToken('');
    return null;
  }
  try {
    const body = await response.json();
    if (!body?.success || !body?.authenticated || !body?.citizen) {
      setCitizenCsrfToken('');
      return null;
    }
    setCitizenCsrfToken(body.csrf_token || '');
    return body;
  } catch {
    setCitizenCsrfToken('');
    return null;
  }
}

export async function logoutCitizen() {
  const token = await ensureCitizenCsrfToken();
  try {
    await citizenFetch(`${CITIZEN_AUTH_BASE}/logout`, {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        ...(token ? { 'X-CSRF-Token': token } : {})
      }
    });
  } catch {
    // clear local token regardless
  } finally {
    setCitizenCsrfToken('');
  }
}

export async function updateCitizenProfile(payload) {
  const token = await ensureCitizenCsrfToken();
  const response = await citizenFetch(`${CITIZEN_API_BASE}/profile`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      ...(token ? { 'X-CSRF-Token': token } : {})
    },
    body: JSON.stringify(payload)
  });
  return parseCitizenResponse(response, 'Unable to update profile.');
}

export async function updateCitizenPassword(payload) {
  const token = await ensureCitizenCsrfToken();
  const response = await citizenFetch(`${CITIZEN_API_BASE}/profile/password`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      ...(token ? { 'X-CSRF-Token': token } : {})
    },
    body: JSON.stringify(payload)
  });
  return parseCitizenResponse(response, 'Unable to update password.');
}

export async function updateCitizenAccountStatus(accountStatus) {
  const token = await ensureCitizenCsrfToken();
  const response = await citizenFetch(`${CITIZEN_API_BASE}/profile/status`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      ...(token ? { 'X-CSRF-Token': token } : {})
    },
    body: JSON.stringify({ account_status: accountStatus })
  });
  return parseCitizenResponse(response, 'Unable to update account status.');
}

export async function listCitizenComplaints(statusFilter = '') {
  const q = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : '';
  const response = await citizenFetch(`${CITIZEN_API_BASE}/complaints${q}`, {
    method: 'GET',
    headers: { Accept: 'application/json' }
  });
  const body = await parseCitizenResponse(response, 'Unable to load complaints.');
  return Array.isArray(body.complaints) ? body.complaints : [];
}

export async function submitCitizenComplaint(payload, files = []) {
  const token = await ensureCitizenCsrfToken();
  let response;
  if (files && files.length > 0) {
    const formData = new FormData();
    Object.entries(payload).forEach(([key, val]) => {
      if (val !== null && val !== undefined && val !== '') {
        formData.append(key, String(val));
      }
    });
    Array.from(files).forEach((file) => formData.append('photographs', file));
    response = await citizenFetch(`${CITIZEN_API_BASE}/complaints`, {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        ...(token ? { 'X-CSRF-Token': token } : {})
      },
      body: formData
    });
  } else {
    response = await citizenFetch(`${CITIZEN_API_BASE}/complaints`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        ...(token ? { 'X-CSRF-Token': token } : {})
      },
      body: JSON.stringify(payload)
    });
  }
  const body = await parseCitizenResponse(response, 'Unable to submit complaint.');
  return body.complaint;
}

export async function getCitizenComplaintDetail(reportId) {
  const response = await citizenFetch(
    `${CITIZEN_API_BASE}/complaints/${encodeURIComponent(reportId)}`,
    { method: 'GET', headers: { Accept: 'application/json' } }
  );
  const body = await parseCitizenResponse(response, 'Unable to load complaint details.');
  return body.complaint;
}

export async function uploadComplaintAttachments(reportId, files) {
  const token = await ensureCitizenCsrfToken();
  const formData = new FormData();
  Array.from(files).forEach((file) => formData.append('attachments', file));
  const response = await citizenFetch(
    `${CITIZEN_API_BASE}/complaints/${encodeURIComponent(reportId)}/attachments`,
    {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        ...(token ? { 'X-CSRF-Token': token } : {})
      },
      body: formData
    }
  );
  const body = await parseCitizenResponse(response, 'Unable to upload attachments.');
  return body.complaint;
}

export async function addComplaintComment(reportId, message) {
  const token = await ensureCitizenCsrfToken();
  const response = await citizenFetch(
    `${CITIZEN_API_BASE}/complaints/${encodeURIComponent(reportId)}/comments`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        ...(token ? { 'X-CSRF-Token': token } : {})
      },
      body: JSON.stringify({ message })
    }
  );
  const body = await parseCitizenResponse(response, 'Unable to post comment.');
  return body.comment;
}

export async function listCitizenNotifications() {
  const response = await citizenFetch(`${CITIZEN_API_BASE}/notifications`, {
    method: 'GET',
    headers: { Accept: 'application/json' }
  });
  return parseCitizenResponse(response, 'Unable to load notifications.');
}

export async function markCitizenNotificationRead(notificationId) {
  const token = await ensureCitizenCsrfToken();
  const response = await citizenFetch(
    `${CITIZEN_API_BASE}/notifications/${encodeURIComponent(notificationId)}/read`,
    {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        ...(token ? { 'X-CSRF-Token': token } : {})
      }
    }
  );
  return parseCitizenResponse(response, 'Unable to mark notification as read.');
}

export async function markAllCitizenNotificationsRead() {
  const token = await ensureCitizenCsrfToken();
  const response = await citizenFetch(`${CITIZEN_API_BASE}/notifications/read-all`, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      ...(token ? { 'X-CSRF-Token': token } : {})
    }
  });
  return parseCitizenResponse(response, 'Unable to mark notifications as read.');
}
