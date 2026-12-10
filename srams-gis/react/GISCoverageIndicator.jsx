import React from 'react';
import {
  COVERAGE_STATES,
  formatCoverageNotice,
  formatInactiveSelectionNotice,
  resolveCoverageDisplayState,
} from '../core/constants.ts';
import { MAX_MANUAL_RETRIES } from '../core/tileProvider.ts';

const STATE_BADGE_LABELS = {
  [COVERAGE_STATES.MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE]: 'External Map Only (Unactivated Region)',
  [COVERAGE_STATES.ROAD_IMPORTED_UNVERIFIED]: 'SRAMS Road Network Active (Unverified)',
  [COVERAGE_STATES.ROAD_ASSESSED_GREEN]: 'SRAMS Road Assessed: GREEN',
  [COVERAGE_STATES.ROAD_ASSESSED_YELLOW]: 'SRAMS Road Assessed: YELLOW',
  [COVERAGE_STATES.ROAD_ASSESSED_RED]: 'SRAMS Road Assessed: RED',
};

export default function GISCoverageIndicator({
  viewportInCoverage = false,
  activeViewportRegions = [],
  allActiveRegions = [],
  selectedSegment = null,
  selectedRegionFeature = null,
  tileConfig = null,
  tileState = null,
  authPrincipal = null,
  onRetryPrimaryTiles = null,
  onFocusActiveRegion = null,
}) {
  const isSelectedInactiveRegion =
    Boolean(selectedRegionFeature) &&
    selectedRegionFeature.activation_status !== 'active' &&
    selectedRegionFeature.intelligence_tier !== 'active';

  const displayState = resolveCoverageDisplayState({
    viewportInCoverage: isSelectedInactiveRegion && !selectedSegment ? false : viewportInCoverage,
    selectedSegment,
  });

  const activeNames =
    activeViewportRegions.length > 0
      ? activeViewportRegions.map((r) => r.region_name).join(', ')
      : allActiveRegions.map((r) => r.region_name).join(', ');
  const primaryActive = allActiveRegions[0] || null;

  const activeTileCfg = tileState?.activeConfig || tileConfig;
  const tileMode = tileState?.mode || (activeTileCfg?.isFallbackProvider ? 'config_fallback' : 'primary');
  const canRetryPrimary =
    tileState &&
    !tileState.primaryConfig?.isFallbackProvider &&
    (tileMode === 'runtime_fallback' || tileMode === 'unavailable') &&
    tileState.manualRetriesUsed < MAX_MANUAL_RETRIES;
  const retriesLeft = tileState ? Math.max(0, MAX_MANUAL_RETRIES - tileState.manualRetriesUsed) : 0;

  return (
    <div className="gis-coverage-bar" role="status" aria-live="polite">
      <div className="gis-coverage-primary">
        <span
          className={`gis-coverage-badge ${
            displayState === COVERAGE_STATES.MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE
              ? 'is-external-only'
              : 'is-activated'
          }`}
          data-coverage-state={displayState}
        >
          {STATE_BADGE_LABELS[displayState]}
        </span>

        <p className="gis-coverage-message">
          {isSelectedInactiveRegion ? (
            <>{formatInactiveSelectionNotice(selectedRegionFeature)}</>
          ) : viewportInCoverage ? (
            <>
              SRAMS road intelligence active for{' '}
              <strong>{activeNames || 'activated jurisdiction'}</strong>. Click any road
              segment to inspect condition, assessments, and citizen report history.
            </>
          ) : (
            <>{formatCoverageNotice(allActiveRegions)}</>
          )}
        </p>

        {!viewportInCoverage && primaryActive && typeof onFocusActiveRegion === 'function' && (
          <button
            type="button"
            className="gis-btn gis-btn-teal gis-btn-sm"
            onClick={onFocusActiveRegion}
          >
            Focus {primaryActive.region_name}
          </button>
        )}
      </div>

      <div className="gis-provider-meta">
        {activeTileCfg && (
          <span
            className={`gis-provider-pill ${
              tileMode === 'unavailable'
                ? 'is-unavailable'
                : activeTileCfg.isFallbackProvider
                ? 'is-fallback'
                : 'is-keyed'
            }`}
          >
            Basemap:{' '}
            {tileMode === 'unavailable'
              ? 'Basemap Unreachable'
              : tileMode === 'runtime_fallback'
              ? `${activeTileCfg.providerLabel} (Auto-Fallback)`
              : activeTileCfg.providerLabel}
          </span>
        )}

        {canRetryPrimary && typeof onRetryPrimaryTiles === 'function' && (
          <button type="button" className="gis-btn-inline" onClick={onRetryPrimaryTiles}>
            Retry {tileState.primaryConfig.providerLabel} ({retriesLeft} left)
          </button>
        )}

        <span className={`gis-auth-pill ${authPrincipal ? 'is-admin' : 'is-public'}`}>
          {authPrincipal
            ? authPrincipal.role_type === 'civil_engineer'
              ? `Engineer: ${authPrincipal.engineer_code} (${authPrincipal.governing_body_name})`
              : `Admin: ${authPrincipal.administration_id} (${authPrincipal.governing_body_name})`
            : 'Public / Civilian Mode (Unauthenticated)'}
        </span>

        {(tileState?.statusMessage || tileState?.fallbackReason || activeTileCfg?.configWarning) && (
          <span className="gis-provider-warn">
            {tileState?.statusMessage || tileState?.fallbackReason || activeTileCfg?.configWarning}
          </span>
        )}
      </div>
    </div>
  );
}
