/**
 * Framework-agnostic Genuine Staff Auth Client for SRAMS (`/api/departments/*` & `/api/engineers/*`).
 *
 * Strictly backed by registered `departments`, `administrators`, `civil_engineers`,
 * and `revoked_auth_tokens` tables. Citizen workflows use public read + geotagged reporting
 * without fake citizen login accounts.
 */

import {
  AUTH_ROLE_CAPABILITIES,
  validateCivilEngineerPrincipal,
  validateDepartmentPrincipal,
} from '../contracts/index.ts';
import type {
  AuthRoleType,
  CivilEngineerAccount,
  CivilEngineerPrincipal,
  DepartmentAdminPrincipal,
  DepartmentAuthSession,
  StaffAuthPrincipal,
  StaffAuthSession,
} from '../contracts/index.ts';

export { AUTH_ROLE_CAPABILITIES };

const DEFAULT_STORAGE_KEY = 'srams_staff_auth_session_v2';
const LEGACY_ADMIN_STORAGE_KEY = 'srams_dept_admin_session_v1';

export class AuthApiError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly fields?: Record<string, string>;

  constructor(message: string, status = 0, code = 'AUTH_ERROR', fields?: Record<string, string>) {
    super(message);
    this.name = 'AuthApiError';
    this.status = status;
    this.code = code;
    this.fields = fields;
  }
}

export interface SessionStorageAdapter {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

function getDefaultStorage(): SessionStorageAdapter | null {
  try {
    if (typeof window !== 'undefined' && window.sessionStorage) {
      return window.sessionStorage;
    }
  } catch {
    // Ignore SSR or private storage restrictions
  }
  return null;
}

export function createMemoryStorage(): SessionStorageAdapter {
  const store = new Map<string, string>();
  return {
    getItem: (key: string) => (store.has(key) ? (store.get(key) as string) : null),
    setItem: (key: string, value: string) => {
      store.set(key, value);
    },
    removeItem: (key: string) => {
      store.delete(key);
    },
  };
}

export interface AuthClientOptions {
  baseUrl?: string;
  engineerBaseUrl?: string;
  storageKey?: string;
  storage?: SessionStorageAdapter | null;
  fetchFn?: typeof fetch;
}

function deriveBases(baseUrl: string, engineerBaseUrl?: string) {
  const clean = baseUrl.replace(/\/+$/, '');
  if (clean.endsWith('/departments')) {
    const rootApi = clean.slice(0, -'/departments'.length);
    return {
      deptBase: clean,
      engineerBase: (engineerBaseUrl || `${rootApi}/engineers`).replace(/\/+$/, ''),
    };
  }
  return {
    deptBase: `${clean}/departments`,
    engineerBase: (engineerBaseUrl || `${clean}/engineers`).replace(/\/+$/, ''),
  };
}

export function createAuthClient({
  baseUrl = '/api/departments',
  engineerBaseUrl = undefined,
  storageKey = DEFAULT_STORAGE_KEY,
  storage = undefined,
  fetchFn = undefined,
}: AuthClientOptions = {}) {
  const { deptBase, engineerBase } = deriveBases(baseUrl, engineerBaseUrl);
  const resolveStorage = () => (storage === undefined ? getDefaultStorage() : storage);
  const resolveFetch = () => fetchFn || globalThis.fetch;

  function getStoredAuthSession(): StaffAuthSession | null {
    try {
      const store = resolveStorage();
      if (!store) return null;
      const raw = store.getItem(storageKey) || store.getItem(LEGACY_ADMIN_STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed.token !== 'string' || !parsed.principal) return null;
      return parsed as StaffAuthSession;
    } catch {
      return null;
    }
  }

  function getStoredAuthToken(): string {
    return getStoredAuthSession()?.token || '';
  }

  function getStoredRoleType(): AuthRoleType | null {
    const principal = getStoredAuthSession()?.principal;
    if (!principal) return null;
    return principal.role_type === 'civil_engineer' ? 'civil_engineer' : 'administration';
  }

  function saveAuthSession(sessionObj: StaffAuthSession): void {
    try {
      const store = resolveStorage();
      if (store && sessionObj?.token) {
        store.setItem(storageKey, JSON.stringify(sessionObj));
        store.removeItem(LEGACY_ADMIN_STORAGE_KEY);
      }
    } catch {
      // Ignore storage write errors cleanly
    }
  }

  function clearAuthSession(): void {
    try {
      const store = resolveStorage();
      if (store) {
        store.removeItem(storageKey);
        store.removeItem(LEGACY_ADMIN_STORAGE_KEY);
      }
    } catch {
      // Ignore storage errors cleanly
    }
  }

  function validatePrincipal(rawPrincipal: unknown): StaffAuthPrincipal {
    const rec = rawPrincipal as Record<string, unknown>;
    if (rec?.role_type === 'civil_engineer' || typeof rec?.engineer_id === 'string') {
      return validateCivilEngineerPrincipal(rawPrincipal);
    }
    const admin = validateDepartmentPrincipal(rawPrincipal);
    return { ...admin, role_type: 'administration' };
  }

  async function loginDepartmentAdmin({
    departmentId,
    administrationId,
    password,
  }: {
    departmentId: string;
    administrationId: string;
    password: string;
  }): Promise<DepartmentAuthSession> {
    const fetcher = resolveFetch();
    const response = await fetcher(`${deptBase}/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({
        department_id: String(departmentId || '').trim(),
        administration_id: String(administrationId || '').trim(),
        password: String(password || ''),
      }),
    });

    let body: {
      success?: boolean;
      token?: string;
      expires_in?: number;
      principal?: unknown;
      error?: { message?: string; code?: string; fields?: Record<string, string> };
    } | null = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }

    if (!response.ok || !body?.success) {
      throw new AuthApiError(
        body?.error?.message || 'Unable to verify credentials at this time.',
        response.status,
        body?.error?.code || 'AUTH_FAILED',
        body?.error?.fields
      );
    }

    const principal: DepartmentAdminPrincipal = {
      ...validateDepartmentPrincipal(body.principal),
      role_type: 'administration',
    };
    const sessionObj: DepartmentAuthSession = {
      token: String(body.token || ''),
      tokenType: 'Bearer',
      expiresIn: Number(body.expires_in || 0),
      principal,
    };
    saveAuthSession(sessionObj);
    return sessionObj;
  }

  async function loginCivilEngineer({
    identifier,
    password,
  }: {
    identifier: string;
    password: string;
  }): Promise<StaffAuthSession> {
    const cleanId = String(identifier || '').trim();
    const fetcher = resolveFetch();
    const response = await fetcher(`${engineerBase}/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({
        identifier: cleanId,
        password: String(password || ''),
      }),
    });

    let body: {
      success?: boolean;
      token?: string;
      expires_in?: number;
      principal?: unknown;
      error?: { message?: string; code?: string; fields?: Record<string, string> };
    } | null = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }

    if (!response.ok || !body?.success) {
      throw new AuthApiError(
        body?.error?.message || 'Unable to verify Civil Engineer credentials.',
        response.status,
        body?.error?.code || 'AUTH_FAILED',
        body?.error?.fields
      );
    }

    const principal: CivilEngineerPrincipal = validateCivilEngineerPrincipal(body.principal);
    const sessionObj: StaffAuthSession = {
      token: String(body.token || ''),
      tokenType: 'Bearer',
      expiresIn: Number(body.expires_in || 0),
      principal,
    };
    saveAuthSession(sessionObj);
    return sessionObj;
  }

  async function verifyCurrentSession(
    tokenOverride = '',
    roleHint: AuthRoleType | null = null
  ): Promise<StaffAuthSession | null> {
    const stored = getStoredAuthSession();
    const token = tokenOverride || stored?.token || '';
    if (!token) return null;

    const targetRole: AuthRoleType =
      roleHint ||
      (stored?.principal?.role_type === 'civil_engineer' ? 'civil_engineer' : 'administration');
    const endpoint = targetRole === 'civil_engineer' ? `${engineerBase}/me` : `${deptBase}/me`;

    const fetcher = resolveFetch();
    const response = await fetcher(endpoint, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        Authorization: `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      clearAuthSession();
      return null;
    }

    const body = await response.json();
    if (!body?.success || !body.principal) {
      clearAuthSession();
      return null;
    }

    const principal = validatePrincipal(body.principal);
    const next: StaffAuthSession = { token, tokenType: 'Bearer', expiresIn: 0, principal };
    saveAuthSession(next);
    return next;
  }

  async function verifyCurrentAdminSession(tokenOverride = ''): Promise<DepartmentAuthSession | null> {
    const res = await verifyCurrentSession(tokenOverride, 'administration');
    if (!res || res.principal.role_type === 'civil_engineer') return null;
    return res as DepartmentAuthSession;
  }

  async function logoutSession(): Promise<void> {
    const stored = getStoredAuthSession();
    const token = stored?.token || '';
    const isEngineer = stored?.principal?.role_type === 'civil_engineer';
    clearAuthSession();
    if (!token) return;
    const endpoint = isEngineer ? `${engineerBase}/logout` : `${deptBase}/logout`;
    try {
      const fetcher = resolveFetch();
      await fetcher(endpoint, {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          Authorization: `Bearer ${token}`,
        },
      });
    } catch {
      // Session already cleared locally
    }
  }

  async function listCivilEngineers(): Promise<CivilEngineerAccount[]> {
    const token = getStoredAuthToken();
    if (!token) {
      throw new AuthApiError('Administrator authentication required.', 401, 'TOKEN_MISSING');
    }
    const fetcher = resolveFetch();
    const response = await fetcher(`${deptBase}/engineers`, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        Authorization: `Bearer ${token}`,
      },
    });
    const body = await response.json().catch(() => null);
    if (!response.ok || !body?.success) {
      throw new AuthApiError(
        body?.error?.message || 'Unable to fetch department engineers.',
        response.status,
        body?.error?.code || 'ENGINEERS_FETCH_FAILED'
      );
    }
    return (body.data?.items || []) as CivilEngineerAccount[];
  }

  async function createCivilEngineer({
    fullName,
    email,
    designation = 'Municipal Civil Engineer',
    password,
    assignedRegionIds = undefined,
  }: {
    fullName: string;
    email: string;
    designation?: string;
    password: string;
    assignedRegionIds?: string[];
  }): Promise<CivilEngineerAccount> {
    const token = getStoredAuthToken();
    if (!token) {
      throw new AuthApiError('Administrator authentication required.', 401, 'TOKEN_MISSING');
    }
    const payload: Record<string, unknown> = {
      full_name: String(fullName || '').trim(),
      email: String(email || '').trim().toLowerCase(),
      designation: String(designation || 'Municipal Civil Engineer').trim(),
      password: String(password || ''),
    };
    if (Array.isArray(assignedRegionIds) && assignedRegionIds.length > 0) {
      payload.assigned_region_ids = assignedRegionIds;
    }

    const fetcher = resolveFetch();
    const response = await fetcher(`${deptBase}/engineers`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });
    const body = await response.json().catch(() => null);
    if (!response.ok || !body?.success) {
      throw new AuthApiError(
        body?.error?.message || 'Unable to create Civil Engineer account.',
        response.status,
        body?.error?.code || 'ENGINEER_CREATE_FAILED',
        body?.error?.fields
      );
    }
    return body.data as CivilEngineerAccount;
  }

  async function updateCivilEngineerStatus(
    engineerId: string,
    status: 'ACTIVE' | 'DISABLED'
  ): Promise<CivilEngineerAccount> {
    const token = getStoredAuthToken();
    if (!token) {
      throw new AuthApiError('Administrator authentication required.', 401, 'TOKEN_MISSING');
    }
    const fetcher = resolveFetch();
    const response = await fetcher(`${deptBase}/engineers/${encodeURIComponent(engineerId)}/status`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ status }),
    });
    const body = await response.json().catch(() => null);
    if (!response.ok || !body?.success) {
      throw new AuthApiError(
        body?.error?.message || 'Unable to update Civil Engineer account status.',
        response.status,
        body?.error?.code || 'ENGINEER_STATUS_FAILED'
      );
    }
    return body.data as CivilEngineerAccount;
  }

  return {
    capabilities: AUTH_ROLE_CAPABILITIES,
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
    logoutDepartmentAdmin: logoutSession,
    listCivilEngineers,
    createCivilEngineer,
    updateCivilEngineerStatus,
  };
}

export const defaultAuthClient = createAuthClient();
