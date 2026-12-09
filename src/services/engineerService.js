/**
 * Engineer Management API Client.
 *
 * Communicates with protected `/api/admin/engineers` endpoints using HTTP-only
 * server-side session cookies and in-memory CSRF tokens.
 */

import { fetchAuthenticatedAdmin, getActiveCsrfToken } from './authService.js';

const ENGINEERS_URL = '/api/admin/engineers';
const REQUEST_TIMEOUT_MS = 20000;

const GENERIC_LOAD_ERROR = 'Unable to load engineers right now. Please try again.';
const GENERIC_CREATE_ERROR = 'Unable to create the account right now. Please try again.';

const FIELD_MAP = {
  full_name: 'fullName',
  date_of_birth: 'dateOfBirth',
  mobile_number: 'mobileNumber',
  email: 'email',
  qualification: 'qualification',
  other_qualification: 'otherQualification',
  joining_date: 'joiningDate'
};

export class EngineerApiError extends Error {
  constructor(message, { status = 0, code = 'ENGINEER_ERROR', fieldErrors = {} } = {}) {
    super(message);
    this.name = 'EngineerApiError';
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
}

function mapFieldErrors(fields = {}) {
  const mapped = {};
  Object.entries(fields).forEach(([backendKey, message]) => {
    const target = FIELD_MAP[backendKey];
    if (target && typeof message === 'string') {
      mapped[target] = message;
    }
  });
  return mapped;
}

async function engineerFetch(url, options = {}) {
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

export async function fetchDepartmentEngineers() {
  let response;
  try {
    response = await engineerFetch(ENGINEERS_URL, {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });
  } catch {
    throw new EngineerApiError(GENERIC_LOAD_ERROR);
  }

  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok || !body?.success || !Array.isArray(body?.engineers)) {
    const message =
      typeof body?.error?.message === 'string' && body.error.message
        ? body.error.message
        : GENERIC_LOAD_ERROR;
    throw new EngineerApiError(message, {
      status: response.status,
      code: body?.error?.code || 'ENGINEER_LIST_FAILED'
    });
  }

  return body.engineers;
}

export function buildEngineerPayload(formData) {
  const payload = {
    full_name: formData.fullName.trim(),
    date_of_birth: formData.dateOfBirth,
    mobile_number: formData.mobileNumber.trim(),
    email: formData.email.trim(),
    qualification: formData.qualification,
    joining_date: formData.joiningDate
  };

  if (formData.qualification === 'Other (Specify)') {
    payload.other_qualification = formData.otherQualification.trim();
  }

  return payload;
}

export async function createCivilEngineer(formData) {
  let csrfToken = getActiveCsrfToken();
  if (!csrfToken) {
    await fetchAuthenticatedAdmin();
    csrfToken = getActiveCsrfToken();
  }

  const headers = {
    'Content-Type': 'application/json',
    Accept: 'application/json'
  };
  if (csrfToken) {
    headers['X-CSRF-Token'] = csrfToken;
  }

  let response;
  try {
    response = await engineerFetch(ENGINEERS_URL, {
      method: 'POST',
      headers,
      body: JSON.stringify(buildEngineerPayload(formData))
    });
  } catch {
    throw new EngineerApiError(GENERIC_CREATE_ERROR);
  }

  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (
    !response.ok ||
    !body?.success ||
    !body?.engineer?.engineer_id ||
    typeof body?.credentials?.temporary_password !== 'string'
  ) {
    const message =
      typeof body?.error?.message === 'string' && body.error.message
        ? body.error.message
        : GENERIC_CREATE_ERROR;
    throw new EngineerApiError(message, {
      status: response.status,
      code: body?.error?.code || 'ENGINEER_CREATE_FAILED',
      fieldErrors: mapFieldErrors(body?.error?.fields)
    });
  }

  return {
    message: body.message,
    engineer: body.engineer,
    credentials: body.credentials
  };
}
