/**
 * Civil Engineer Authentication & Details API Client.
 *
 * Uses HTTP-only server-side session cookies (`credentials: 'include'`).
 * Never stores passwords, tokens, or engineer identity in localStorage or sessionStorage.
 * Completely isolated from Administration Portal authentication state.
 */

const ENGINEER_AUTH_BASE = '/api/engineer/auth';
const ENGINEER_DETAILS_URL = '/api/engineer/details';
const REQUEST_TIMEOUT_MS = 15000;

const GENERIC_LOGIN_ERROR = 'Unable to log in right now. Please try again.';
const GENERIC_DETAILS_ERROR = 'Unable to load your profile details right now. Please try again.';

let activeEngineerCsrfToken = '';
let inflightEngineerMePromise = null;

const ENGINEER_LOGIN_FIELD_MAP = {
  department_id: 'departmentId',
  engineer_id: 'engineerId',
  password: 'password'
};

export class EngineerAuthApiError extends Error {
  constructor(message, { status = 0, code = 'ENGINEER_AUTH_ERROR', fieldErrors = {} } = {}) {
    super(message);
    this.name = 'EngineerAuthApiError';
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
}

function mapFieldErrors(fields = {}) {
  const mapped = {};
  Object.entries(fields).forEach(([key, msg]) => {
    const target = ENGINEER_LOGIN_FIELD_MAP[key];
    if (target && typeof msg === 'string') {
      mapped[target] = msg;
    }
  });
  return mapped;
}

async function engineerAuthFetch(url, options = {}) {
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

export async function loginEngineer({ departmentId, engineerId, password }) {
  let response;
  try {
    response = await engineerAuthFetch(`${ENGINEER_AUTH_BASE}/login`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json'
      },
      body: JSON.stringify({
        department_id: departmentId.trim().toUpperCase(),
        engineer_id: engineerId.trim().toUpperCase(),
        password
      })
    });
  } catch {
    throw new EngineerAuthApiError(GENERIC_LOGIN_ERROR);
  }

  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok || !body?.authenticated || !body?.engineer) {
    const message =
      typeof body?.error?.message === 'string' && body.error.message
        ? body.error.message
        : GENERIC_LOGIN_ERROR;
    throw new EngineerAuthApiError(message, {
      status: response.status,
      code: body?.error?.code || 'AUTH_FAILED',
      fieldErrors: mapFieldErrors(body?.error?.fields)
    });
  }

  activeEngineerCsrfToken = typeof body.csrf_token === 'string' ? body.csrf_token : '';
  return {
    engineer: body.engineer,
    session: body.session || null
  };
}

export async function fetchAuthenticatedEngineer() {
  if (inflightEngineerMePromise) {
    return inflightEngineerMePromise;
  }

  inflightEngineerMePromise = (async () => {
    let response;
    try {
      response = await engineerAuthFetch(`${ENGINEER_AUTH_BASE}/me`, {
        method: 'GET',
        headers: { Accept: 'application/json' }
      });
    } catch {
      return null;
    }

    if (!response.ok) {
      activeEngineerCsrfToken = '';
      return null;
    }

    let body = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }

    if (!body?.authenticated || !body?.engineer) {
      activeEngineerCsrfToken = '';
      return null;
    }

    activeEngineerCsrfToken = typeof body.csrf_token === 'string' ? body.csrf_token : '';
    return {
      engineer: body.engineer,
      session: body.session || null
    };
  })();

  try {
    return await inflightEngineerMePromise;
  } finally {
    inflightEngineerMePromise = null;
  }
}

export function getActiveEngineerCsrfToken() {
  return activeEngineerCsrfToken;
}

export async function ensureEngineerCsrfToken() {
  if (activeEngineerCsrfToken) {
    return activeEngineerCsrfToken;
  }
  await fetchAuthenticatedEngineer();
  return activeEngineerCsrfToken;
}

export async function fetchEngineerDetails() {
  let response;
  try {
    response = await engineerAuthFetch(ENGINEER_DETAILS_URL, {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });
  } catch {
    throw new EngineerAuthApiError(GENERIC_DETAILS_ERROR);
  }

  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok || !body?.authenticated || !body?.engineer) {
    const message =
      typeof body?.error?.message === 'string' && body.error.message
        ? body.error.message
        : GENERIC_DETAILS_ERROR;
    throw new EngineerAuthApiError(message, {
      status: response.status,
      code: body?.error?.code || 'DETAILS_FAILED'
    });
  }

  return {
    engineer: body.engineer,
    session: body.session || null
  };
}

export async function logoutEngineer() {
  const headers = { Accept: 'application/json' };
  if (activeEngineerCsrfToken) {
    headers['X-CSRF-Token'] = activeEngineerCsrfToken;
  }

  try {
    await engineerAuthFetch(`${ENGINEER_AUTH_BASE}/logout`, {
      method: 'POST',
      headers
    });
  } finally {
    activeEngineerCsrfToken = '';
  }
}
