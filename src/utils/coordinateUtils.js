/**
 * GPS coordinate parser & validator for SRAMS Inspection Location Picker.
 * Supports:
 * - "18.5204, 73.8567"
 * - "18.5204 73.8567"
 * - "18.5204,73.8567"
 * Interprets the first number as latitude [-90, 90] and the second as longitude [-180, 180].
 */

const SINGLE_NUMBER_RE = /^[+-]?(?:\d+\.?\d*|\.\d+)$/;
const VALID_PAIR_CHARS_RE = /^[0-9+\-.,\s]+$/;

export function parseGpsCoordinates(rawInput) {
  const trimmed = String(rawInput ?? '').trim();
  if (!trimmed) {
    return {
      valid: false,
      lat: null,
      lon: null,
      error: 'Enter GPS coordinates (e.g. 18.5204, 73.8567).'
    };
  }

  if (!VALID_PAIR_CHARS_RE.test(trimmed)) {
    return {
      valid: false,
      lat: null,
      lon: null,
      error: 'Coordinates may only contain numbers, decimal points, signs, and a comma or space separator.'
    };
  }

  let parts;
  if (trimmed.includes(',')) {
    const commaParts = trimmed.split(',');
    if (commaParts.length !== 2) {
      return {
        valid: false,
        lat: null,
        lon: null,
        error: 'Enter exactly two coordinates: latitude and longitude (e.g. 18.5204, 73.8567).'
      };
    }
    parts = [commaParts[0].trim(), commaParts[1].trim()];
  } else {
    parts = trimmed.split(/\s+/).filter(Boolean);
    if (parts.length !== 2) {
      return {
        valid: false,
        lat: null,
        lon: null,
        error: 'Enter both latitude and longitude (e.g. 18.5204, 73.8567).'
      };
    }
  }

  const [rawLat, rawLon] = parts;
  if (!rawLat || !rawLon) {
    return {
      valid: false,
      lat: null,
      lon: null,
      error: 'Enter both latitude and longitude (e.g. 18.5204, 73.8567).'
    };
  }

  if (!SINGLE_NUMBER_RE.test(rawLat) || !SINGLE_NUMBER_RE.test(rawLon)) {
    return {
      valid: false,
      lat: null,
      lon: null,
      error: 'Invalid coordinate format. Use decimal degrees such as 18.5204, 73.8567.'
    };
  }

  const lat = Number(rawLat);
  const lon = Number(rawLon);
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
    return {
      valid: false,
      lat: null,
      lon: null,
      error: 'Coordinates must be valid finite numbers.'
    };
  }

  if (lat < -90 || lat > 90) {
    return {
      valid: false,
      lat: null,
      lon: null,
      error: 'Latitude must be between -90 and 90.'
    };
  }

  if (lon < -180 || lon > 180) {
    return {
      valid: false,
      lat: null,
      lon: null,
      error: 'Longitude must be between -180 and 180.'
    };
  }

  return {
    valid: true,
    lat,
    lon,
    error: ''
  };
}
