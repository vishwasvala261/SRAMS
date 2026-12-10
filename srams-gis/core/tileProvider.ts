/**
 * Framework-agnostic External OSM-Derived Basemap Provider Adapter & Runtime Fallback State Machine.
 *
 * Security & Usage Policy:
 * - Reads Vite build-time env vars (`VITE_*`) only when present or accepts an explicit env object.
 * - API keys are never logged and never interpolated when empty/undefined.
 * - Switches deterministically from MapTiler -> OpenStreetMap dev fallback after bounded errors
 *   and halts in `unavailable` if fallback tiles also fail repeatedly (zero infinite retry loops).
 */

import { DEFAULT_OSM_ATTRIBUTION, DEFAULT_OSM_TILE_URL } from './constants.ts';
import type {
  TileProviderConfig,
  TileRuntimeEvent,
  TileRuntimeState,
} from '../contracts/index.ts';

export const MAPTILER_ATTRIBUTION =
  '&copy; <a href="https://www.maptiler.com/copyright/" target="_blank" rel="noreferrer">MapTiler</a> ' +
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors';

export const MAPTILER_256_TEMPLATE =
  'https://api.maptiler.com/maps/streets-v2/256/{z}/{x}/{y}.png?key={apiKey}';

export const DEFAULT_OSM_CONFIG_WARNING =
  'MapTiler API key (VITE_MAPTILER_API_KEY) is not configured. Using OpenStreetMap development tiles under OSM usage policy (attribution required; do not bulk-download or use unkeyed OSM servers in high-volume production).';

export const MAX_PRIMARY_TILE_ERRORS = 3;
export const MAX_FALLBACK_TILE_ERRORS = 3;
export const MAX_MANUAL_RETRIES = 2;

export function buildOsmFallbackConfig(customAttr = ''): TileProviderConfig {
  return {
    providerId: 'osm',
    providerLabel: 'OpenStreetMap (Dev Fallback)',
    url: DEFAULT_OSM_TILE_URL,
    attribution: customAttr || DEFAULT_OSM_ATTRIBUTION,
    maxZoom: 19,
    minZoom: 4,
    tileSize: 256,
    zoomOffset: 0,
    crossOrigin: false,
    isFallbackProvider: true,
    configWarning: '',
  };
}

export function createTileRuntimeState(initialConfig: TileProviderConfig | null = null): TileRuntimeState {
  const primaryConfig = initialConfig || resolveTileProviderConfig();
  const fallbackConfig = buildOsmFallbackConfig();
  const startsAsFallback = Boolean(primaryConfig.isFallbackProvider);
  return {
    primaryConfig,
    fallbackConfig,
    activeConfig: primaryConfig,
    mode: startsAsFallback ? 'config_fallback' : 'primary',
    primaryErrorCount: 0,
    fallbackErrorCount: 0,
    manualRetriesUsed: 0,
    tileLoadCount: 0,
    fallbackReason: primaryConfig.configWarning || '',
    statusMessage: '',
  };
}

export function reduceTileRuntimeEvent(
  state: TileRuntimeState,
  event: TileRuntimeEvent
): TileRuntimeState {
  if (!state || !event) return state;

  if (event.type === 'TILE_LOAD') {
    const nextCount = state.tileLoadCount + 1;
    if (state.mode === 'primary' && state.primaryErrorCount > 0) {
      return { ...state, tileLoadCount: nextCount, primaryErrorCount: 0, statusMessage: '' };
    }
    if (
      (state.mode === 'runtime_fallback' || state.mode === 'config_fallback') &&
      state.fallbackErrorCount > 0
    ) {
      return { ...state, tileLoadCount: nextCount, fallbackErrorCount: 0, statusMessage: '' };
    }
    return { ...state, tileLoadCount: nextCount };
  }

  if (event.type === 'TILE_ERROR') {
    if (state.mode === 'primary') {
      const nextErr = state.primaryErrorCount + 1;
      if (nextErr >= MAX_PRIMARY_TILE_ERRORS) {
        const reason = `Primary basemap (${state.primaryConfig.providerLabel}) failed after ${nextErr} consecutive tile errors; switched cleanly to OpenStreetMap fallback tiles.`;
        return {
          ...state,
          mode: 'runtime_fallback',
          activeConfig: {
            ...state.fallbackConfig,
            configWarning: reason,
          },
          primaryErrorCount: nextErr,
          fallbackErrorCount: 0,
          fallbackReason: reason,
          statusMessage: reason,
        };
      }
      return { ...state, primaryErrorCount: nextErr };
    }

    if (state.mode === 'runtime_fallback' || state.mode === 'config_fallback') {
      const nextErr = state.fallbackErrorCount + 1;
      if (nextErr >= MAX_FALLBACK_TILE_ERRORS) {
        const msg =
          'External basemap tiles are temporarily unreachable from both primary and OSM fallback providers. Retrying halted to prevent tile error loops.';
        return {
          ...state,
          mode: 'unavailable',
          fallbackErrorCount: nextErr,
          statusMessage: msg,
        };
      }
      return { ...state, fallbackErrorCount: nextErr };
    }

    // Terminal 'unavailable' state: no-op (prevents infinite error loops)
    return state;
  }

  if (event.type === 'MANUAL_RETRY_PRIMARY') {
    if (state.primaryConfig.isFallbackProvider || state.manualRetriesUsed >= MAX_MANUAL_RETRIES) {
      return state;
    }
    return {
      ...state,
      mode: 'primary',
      activeConfig: state.primaryConfig,
      primaryErrorCount: 0,
      fallbackErrorCount: 0,
      manualRetriesUsed: state.manualRetriesUsed + 1,
      fallbackReason: '',
      statusMessage: '',
    };
  }

  return state;
}

function readViteEnv(): Record<string, string | undefined> {
  try {
    return (typeof import.meta !== 'undefined' && (import.meta as { env?: Record<string, string> }).env)
      ? ((import.meta as { env?: Record<string, string> }).env as Record<string, string>)
      : {};
  } catch {
    return {};
  }
}

function clampMaxZoom(raw: unknown, fallback = 19): number {
  const n = Number(raw);
  if (Number.isFinite(n) && n >= 10 && n <= 22) return Math.floor(n);
  return fallback;
}

export function resolveTileProviderConfig(
  envOverride: Record<string, string | undefined> | null = null
): TileProviderConfig {
  const env = envOverride || readViteEnv();
  const requestedProvider =
    String(env.VITE_GIS_TILE_PROVIDER || 'maptiler')
      .trim()
      .toLowerCase() || 'maptiler';
  const apiKey = String(env.VITE_MAPTILER_API_KEY || '').trim();
  const customTemplate = String(env.VITE_GIS_TILE_URL_TEMPLATE || '').trim();
  const customAttr = String(env.VITE_GIS_TILE_ATTRIBUTION || '').trim();
  const configuredMaxZoom = clampMaxZoom(env.VITE_GIS_TILE_MAX_ZOOM, 20);

  if (customTemplate) {
    const needsKey = customTemplate.includes('{apiKey}');
    if (!needsKey || apiKey) {
      const resolvedUrl = needsKey
        ? customTemplate.replace('{apiKey}', encodeURIComponent(apiKey))
        : customTemplate;
      if (resolvedUrl.includes('{z}') && resolvedUrl.includes('{x}') && resolvedUrl.includes('{y}')) {
        return {
          providerId: requestedProvider,
          providerLabel: requestedProvider === 'maptiler' ? 'MapTiler Cloud' : 'Configured Tile Provider',
          url: resolvedUrl,
          attribution:
            customAttr || (requestedProvider === 'maptiler' ? MAPTILER_ATTRIBUTION : DEFAULT_OSM_ATTRIBUTION),
          maxZoom: configuredMaxZoom,
          minZoom: 4,
          tileSize: 256,
          zoomOffset: 0,
          crossOrigin: true,
          isFallbackProvider: false,
          configWarning: '',
        };
      }
    }
    return {
      ...buildOsmFallbackConfig(customAttr),
      configWarning:
        'Configured custom tile URL template is incomplete or missing an API key; using OpenStreetMap development tiles under OSM usage policy.',
    };
  }

  if (requestedProvider === 'maptiler') {
    if (apiKey) {
      return {
        providerId: 'maptiler',
        providerLabel: 'MapTiler Cloud',
        url: MAPTILER_256_TEMPLATE.replace('{apiKey}', encodeURIComponent(apiKey)),
        attribution: customAttr || MAPTILER_ATTRIBUTION,
        maxZoom: configuredMaxZoom,
        minZoom: 4,
        tileSize: 256,
        zoomOffset: 0,
        crossOrigin: true,
        isFallbackProvider: false,
        configWarning: '',
      };
    }

    return {
      ...buildOsmFallbackConfig(customAttr),
      configWarning: DEFAULT_OSM_CONFIG_WARNING,
    };
  }

  if (requestedProvider === 'osm') {
    return {
      ...buildOsmFallbackConfig(customAttr),
      maxZoom: clampMaxZoom(env.VITE_GIS_TILE_MAX_ZOOM, 19),
      configWarning:
        'Development OSM tile provider selected. Ensure compliance with OpenStreetMap tile usage policy before production traffic.',
    };
  }

  return {
    ...buildOsmFallbackConfig(customAttr),
    configWarning: `Tile provider '${requestedProvider}' requires VITE_GIS_TILE_URL_TEMPLATE; using OpenStreetMap development fallback.`,
  };
}

export function getTileAttributionNotice(tileConfig: TileProviderConfig | null | undefined): string {
  if (!tileConfig) return '';
  if (tileConfig.isFallbackProvider) {
    return tileConfig.configWarning || 'Using OpenStreetMap development basemap tiles.';
  }
  return `Basemap provided by ${tileConfig.providerLabel} (OSM-derived visualization only).`;
}
