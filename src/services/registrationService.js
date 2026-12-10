/**
 * Department registration API client.
 *
 * Sends the completed form to Flask and returns the backend's confirmed result.
 * Success is only reported when the backend responds 201 (i.e. the database
 * transaction has committed). The password is sent over the request body only and
 * is never stored or returned.
 */

const REGISTER_URL = '/api/departments/register';
const CHECK_MUNICIPAL_BODY_URL = '/api/departments/check-municipal-body';
const REQUEST_TIMEOUT_MS = 30000;

export async function checkMunicipalBodyAvailability({
  stateCode,
  districtCode,
  governingBodyType,
  governingBodyName
}) {
  if (!stateCode || !districtCode || !governingBodyType || !governingBodyName) {
    return { exists: false, message: null };
  }
  const params = new URLSearchParams({
    state_id: stateCode,
    district_id: districtCode,
    governing_body_type: governingBodyType,
    governing_body_name: governingBodyName
  });
  try {
    const response = await fetch(`${CHECK_MUNICIPAL_BODY_URL}?${params.toString()}`, {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });
    if (!response.ok) return { exists: false, message: null };
    const body = await response.json();
    return {
      exists: Boolean(body?.exists),
      message: body?.message || null
    };
  } catch {
    return { exists: false, message: null };
  }
}

const GENERIC_ERROR = 'Unable to complete registration. Please try again.';

// Backend field name -> { form section, form field, wizard step }
const FIELD_MAP = {
  state_id: { section: 'jurisdiction', field: 'state', step: 1 },
  district_id: { section: 'jurisdiction', field: 'district', step: 1 },
  governing_body_type: { section: 'jurisdiction', field: 'governingBodyType', step: 1 },
  governing_body_id: { section: 'jurisdiction', field: 'governingBodyName', step: 1 },
  department_name: { section: 'department', field: 'departmentName', step: 2 },
  department_head: { section: 'department', field: 'headOfficer', step: 2 },
  official_email: { section: 'department', field: 'officialEmail', step: 2 },
  contact_number: { section: 'department', field: 'contactNumber', step: 2 },
  password: { section: 'credentials', field: 'password', step: 3 },
  confirm_password: { section: 'credentials', field: 'confirmPassword', step: 3 }
};

export class RegistrationError extends Error {
  constructor(message, { status = 0, fieldErrors = {}, step = null } = {}) {
    super(message);
    this.name = 'RegistrationError';
    this.status = status;
    this.fieldErrors = fieldErrors; // keyed by frontend field names
    this.step = step; // earliest wizard step that contains an offending field
  }
}

export function buildRegistrationPayload(formData) {
  const { jurisdiction, department, credentials } = formData;
  return {
    state_id: jurisdiction.stateCode,
    district_id: jurisdiction.districtCode,
    governing_body_type: jurisdiction.governingBodyType,
    governing_body_id: jurisdiction.governingBodyCode,
    department_name: department.departmentName.trim(),
    department_head: department.headOfficer.trim(),
    official_email: department.officialEmail.trim(),
    contact_number: department.contactNumber.trim(),
    password: credentials.password,
    confirm_password: credentials.confirmPassword
  };
}

function mapBackendFieldErrors(fields = {}) {
  const fieldErrors = {};
  let earliestStep = null;
  Object.entries(fields).forEach(([backendField, message]) => {
    const target = FIELD_MAP[backendField];
    if (!target) return;
    fieldErrors[target.field] = message;
    if (earliestStep === null || target.step < earliestStep) earliestStep = target.step;
  });
  return { fieldErrors, step: earliestStep };
}

function isValidSuccessBody(body) {
  return (
    body &&
    body.success === true &&
    body.department &&
    typeof body.department.department_id === 'string' &&
    Array.isArray(body.administrators) &&
    body.administrators.length === 4 &&
    body.administrators.every((a) => typeof a.administration_id === 'string' && a.role)
  );
}

export async function registerDepartment(formData) {
  const controller = new AbortController();
  const timerId = globalThis.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  let response;
  try {
    response = await fetch(REGISTER_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(buildRegistrationPayload(formData)),
      signal: controller.signal
    });
  } catch {
    throw new RegistrationError(GENERIC_ERROR);
  } finally {
    globalThis.clearTimeout(timerId);
  }

  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok) {
    const { fieldErrors, step } = mapBackendFieldErrors(body?.error?.fields);
    const message =
      typeof body?.error?.message === 'string' && body.error.message ? body.error.message : GENERIC_ERROR;
    throw new RegistrationError(message, { status: response.status, fieldErrors, step });
  }

  // Never trust a 2xx that does not carry the full confirmed result.
  if (!isValidSuccessBody(body)) {
    throw new RegistrationError(GENERIC_ERROR, { status: response.status });
  }

  return {
    message: body.message,
    department: body.department,
    administrators: body.administrators
  };
}
