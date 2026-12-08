/**
 * SRAMS Location Directory Frontend Service
 *
 * Communicates with `/api/locations/*` endpoints and provides:
 * - Response normalization (`{ code, name }`) independent of external provider schemas
 * - In-memory response caching + in-flight request deduplication
 * - Request timeout protection and user-oriented error messages
 */

const API_BASE = '/api/locations';
const DEFAULT_TIMEOUT_MS = 10000;

const responseCache = new Map();
const inflightRequests = new Map();

export class LocationServiceError extends Error {
  constructor(userMessage, statusCode = 0) {
    super(userMessage);
    this.name = 'LocationServiceError';
    this.statusCode = statusCode;
  }
}

function normalizeItems(payload) {
  const rawList = Array.isArray(payload) ? payload : payload?.items;
  if (!Array.isArray(rawList)) {
    throw new LocationServiceError('Unable to load locations. Please try again.');
  }

  return rawList
    .map((entry) => ({
      code: String(entry?.code ?? '').trim(),
      name: String(entry?.name ?? '').trim(),
      ...(entry?.tier ? { tier: String(entry.tier) } : {})
    }))
    .filter((item) => item.code && item.name);
}

async function fetchWithCache(cacheKey, url, fallbackErrorMessage) {
  if (responseCache.has(cacheKey)) {
    return responseCache.get(cacheKey);
  }

  if (inflightRequests.has(cacheKey)) {
    return inflightRequests.get(cacheKey);
  }

  const requestPromise = (async () => {
    const controller = new AbortController();
    const timerId = globalThis.setTimeout(() => controller.abort(), DEFAULT_TIMEOUT_MS);

    try {
      const response = await fetch(url, {
        method: 'GET',
        headers: { Accept: 'application/json' },
        signal: controller.signal
      });

      if (!response.ok) {
        let serverMessage = fallbackErrorMessage;
        try {
          const errJson = await response.json();
          if (errJson?.error && typeof errJson.error === 'string') {
            serverMessage = errJson.error;
          }
        } catch {
          // Keep default user-facing fallback error message
        }
        throw new LocationServiceError(serverMessage, response.status);
      }

      const data = await response.json();
      const items = normalizeItems(data);
      responseCache.set(cacheKey, items);
      return items;
    } catch (err) {
      if (err instanceof LocationServiceError) {
        throw err;
      }
      throw new LocationServiceError(fallbackErrorMessage);
    } finally {
      globalThis.clearTimeout(timerId);
      inflightRequests.delete(cacheKey);
    }
  })();

  inflightRequests.set(cacheKey, requestPromise);
  return requestPromise;
}

export function clearLocationCache(prefix = '') {
  if (!prefix) {
    responseCache.clear();
    return;
  }
  for (const key of responseCache.keys()) {
    if (key.startsWith(prefix)) {
      responseCache.delete(key);
    }
  }
}

export function fetchStates() {
  return fetchWithCache(
    'states',
    `${API_BASE}/states`,
    'Unable to load states. Please try again.'
  );
}

export function fetchDistricts(stateCode) {
  const cleanState = String(stateCode ?? '').trim();
  if (!cleanState) {
    return Promise.resolve([]);
  }
  const params = new URLSearchParams({ state_id: cleanState });
  return fetchWithCache(
    `districts:${cleanState}`,
    `${API_BASE}/districts?${params.toString()}`,
    'Unable to load districts. Please try again.'
  );
}

export function fetchGoverningBodyTypes() {
  return fetchWithCache(
    'bodyTypes',
    `${API_BASE}/body-types`,
    'Unable to load governing body categories. Please try again.'
  );
}

export function fetchGoverningBodies({ stateCode, districtCode, bodyType }) {
  const cleanDistrict = String(districtCode ?? '').trim();
  const cleanType = String(bodyType ?? '').trim();
  const cleanState = String(stateCode ?? '').trim();

  if (!cleanDistrict || !cleanType) {
    return Promise.resolve([]);
  }

  const params = new URLSearchParams({
    district_id: cleanDistrict,
    type: cleanType
  });
  if (cleanState) {
    params.set('state_id', cleanState);
  }

  return fetchWithCache(
    `bodies:${cleanState}:${cleanDistrict}:${cleanType}`,
    `${API_BASE}/bodies?${params.toString()}`,
    'Unable to load governing bodies. Please try again.'
  );
}
