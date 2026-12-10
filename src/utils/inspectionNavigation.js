const STORAGE_KEYS = {
  admin: 'srams_admin_inspections_return',
  engineer: 'srams_engineer_inspections_return'
};

const SAFE_PREFIXES = {
  admin: '/admin/inspections',
  engineer: '/engineer/inspections'
};

export function saveInspectionReturnPath(portal, path) {
  const key = STORAGE_KEYS[portal];
  const prefix = SAFE_PREFIXES[portal];
  if (!key || !prefix || typeof path !== 'string') return;
  if (!path.startsWith(prefix)) return;
  try {
    window.sessionStorage.setItem(key, path);
  } catch {
    // Ignore storage unavailability
  }
}

export function getInspectionReturnPath(portal, fallback) {
  const key = STORAGE_KEYS[portal];
  const prefix = SAFE_PREFIXES[portal];
  if (!key || !prefix) return fallback;
  try {
    const stored = window.sessionStorage.getItem(key) || '';
    if (stored.startsWith(prefix)) {
      return stored;
    }
  } catch {
    // Ignore storage unavailability
  }
  return fallback;
}

export function formatIstTimestamp(isoString) {
  if (!isoString) return '—';
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return isoString;
  try {
    return new Intl.DateTimeFormat('en-IN', {
      timeZone: 'Asia/Kolkata',
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true
    }).format(parsed);
  } catch {
    return isoString;
  }
}
