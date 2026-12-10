/**
 * Administration Authentication API Client (cookie + CSRF for web portal)
 * AND re-exported `srams-gis` Bearer-token staff auth helpers for standalone GIS workflows.
 */
import {
  AUTH_ROLE_CAPABILITIES,
  defaultAuthClient,
} from '../../srams-gis/core/authClient.ts';

export { AUTH_ROLE_CAPABILITIES };

const AUTH_BASE = '/api/auth';
const REQUEST_TIMEOUT_MS = 15000;
const GENERIC_LOGIN_ERROR = 'Unable to complete sign-in right now. Please try again shortly.';

// Held strictly in JS module memory for CSRF header attachment on state-changing requests.
let activeCsrfToken = '';
let inflightMePromise = null;

const LOGIN_FIELD_MAP = {
  department_id: 'departmentId',
  administration_id: 'administrationId',
  password: 'password',
};

export class AuthApiError extends Error {
  constructor(message, optionsOrStatus = {}, codeArg = 'AUTH_ERROR', fieldsArg = undefined) {
    super(message);
    this.name = 'AuthApiError';
    if (typeof optionsOrStatus === 'object' && optionsOrStatus !== null) {
      const { status = 0, code = 'AUTH_ERROR', fieldErrors = {}, fields = {} } = optionsOrStatus;
      this.status = status;
      this.code = code;
      this.fieldErrors = fieldErrors;
      this.fields = Object.keys(fields).length ? fields : fieldErrors;
    } else {
      this.status = Number(optionsOrStatus) || 0;
      this.code = codeArg;
      this.fields = fieldsArg || {};
      this.fieldErrors = fieldsArg || {};
    }
  }
}

export function getActiveCsrfToken() {
  return activeCsrfToken;
}

export async function ensureAdminCsrfToken() {
  if (activeCsrfToken) {
    return activeCsrfToken;
  }
  await fetchAuthenticatedAdmin();
  return activeCsrfToken;
}

function mapFieldErrors(fields = {}) {
  const mapped = {};
  Object.entries(fields).forEach(([key, msg]) => {
    const target = LOGIN_FIELD_MAP[key];
    if (target && typeof msg === 'string') {
      mapped[target] = msg;
    }
  });
  return mapped;
}

async function authFetch(url, options = {}) {
  const controller = new AbortController();
  const timerId = globalThis.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    return await fetch(url, {
      ...options,
      credentials: 'include',
      signal: controller.signal,
    });
  } finally {
    globalThis.clearTimeout(timerId);
  }
}

export async function loginAdministrator({ departmentId, administrationId, password }) {
  let response;
  try {
    response = await authFetch(`${AUTH_BASE}/login`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({
        department_id: departmentId.trim().toUpperCase(),
        administration_id: administrationId.trim().toUpperCase(),
        password,
      }),
    });
  } catch {
    throw new AuthApiError(GENERIC_LOGIN_ERROR);
  }

  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok || !body?.authenticated || !body?.user) {
    const message =
      typeof body?.error?.message === 'string' && body.error.message
        ? body.error.message
        : GENERIC_LOGIN_ERROR;
    throw new AuthApiError(message, {
      status: response.status,
      code: body?.error?.code || 'AUTH_FAILED',
      fieldErrors: mapFieldErrors(body?.error?.fields),
    });
  }

  activeCsrfToken = typeof body.csrf_token === 'string' ? body.csrf_token : '';
  return {
    user: body.user,
    session: body.session || null,
  };
}

export async function fetchAuthenticatedAdmin() {
  if (inflightMePromise) {
    return inflightMePromise;
  }

  inflightMePromise = (async () => {
    let response;
    try {
      response = await authFetch(`${AUTH_BASE}/me`, {
        method: 'GET',
        headers: { Accept: 'application/json' },
      });
    } catch {
      return null;
    }

    if (!response.ok) {
      activeCsrfToken = '';
      return null;
    }

    let body = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }

    if (!body?.authenticated || !body?.user) {
      activeCsrfToken = '';
      return null;
    }

    activeCsrfToken = typeof body.csrf_token === 'string' ? body.csrf_token : '';
    return {
      user: body.user,
      session: body.session || null,
    };
  })();

  try {
    return await inflightMePromise;
  } finally {
    inflightMePromise = null;
  }
}

export async function logoutAdministrator() {
  const headers = { Accept: 'application/json' };
  if (activeCsrfToken) {
    headers['X-CSRF-Token'] = activeCsrfToken;
  }

  try {
    await authFetch(`${AUTH_BASE}/logout`, {
      method: 'POST',
      headers,
    });
  } finally {
    activeCsrfToken = '';
  }
}

// Standalone `srams-gis` Bearer-token staff client methods preserved for `/gis` and SDK clients
export const {
  getStoredAuthSession,
  getStoredAuthToken,
  getStoredRoleType,
  saveAuthSession,
  clearAuthSession,
  loginDepartmentAdmin,
  loginCivilEngineer,
  verifyCurrentSession,
  verifyCurrentAdminSession,
  logoutSession,
  logoutDepartmentAdmin,
  listCivilEngineers,
  createCivilEngineer,
  updateCivilEngineerStatus,
} = defaultAuthClient;
