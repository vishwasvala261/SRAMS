/**
 * Persistent In-App Notifications API Client for Admin & Engineer Portals.
 */

import { ensureAdminCsrfToken } from './authService.js';
import { ensureEngineerCsrfToken } from './engineerAuthService.js';

const REQUEST_TIMEOUT_MS = 15000;

async function notifFetch(url, options = {}) {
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

async function parseNotifResponse(response, fallback = 'Unable to load notifications.') {
  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  if (!response.ok || !body?.success) {
    throw new Error(body?.error?.message || fallback);
  }
  return body;
}

/* Engineer Notifications */
export async function listEngineerNotifications() {
  const response = await notifFetch('/api/engineer/notifications', {
    method: 'GET',
    headers: { Accept: 'application/json' }
  });
  return parseNotifResponse(response, 'Unable to load notifications right now.');
}

export async function markEngineerNotificationRead(notificationId) {
  const csrfToken = await ensureEngineerCsrfToken();
  const response = await notifFetch(
    `/api/engineer/notifications/${encodeURIComponent(notificationId)}/read`,
    {
      method: 'PATCH',
      headers: {
        Accept: 'application/json',
        ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
      }
    }
  );
  return parseNotifResponse(response, 'Unable to update notification.');
}

export async function markAllEngineerNotificationsRead() {
  const csrfToken = await ensureEngineerCsrfToken();
  const response = await notifFetch('/api/engineer/notifications/read-all', {
    method: 'PATCH',
    headers: {
      Accept: 'application/json',
      ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
    }
  });
  return parseNotifResponse(response, 'Unable to update notifications.');
}

/* Admin Notifications */
export async function listAdminNotifications() {
  const response = await notifFetch('/api/admin/notifications', {
    method: 'GET',
    headers: { Accept: 'application/json' }
  });
  return parseNotifResponse(response, 'Unable to load notifications right now.');
}

export async function markAdminNotificationRead(notificationId) {
  const csrfToken = await ensureAdminCsrfToken();
  const response = await notifFetch(
    `/api/admin/notifications/${encodeURIComponent(notificationId)}/read`,
    {
      method: 'PATCH',
      headers: {
        Accept: 'application/json',
        ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
      }
    }
  );
  return parseNotifResponse(response, 'Unable to update notification.');
}

export async function markAllAdminNotificationsRead() {
  const csrfToken = await ensureAdminCsrfToken();
  const response = await notifFetch('/api/admin/notifications/read-all', {
    method: 'PATCH',
    headers: {
      Accept: 'application/json',
      ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
    }
  });
  return parseNotifResponse(response, 'Unable to update notifications.');
}
