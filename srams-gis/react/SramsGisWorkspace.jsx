import React, { useCallback, useEffect, useMemo, useReducer, useRef, useState } from 'react';
import GISMap from './GISMap.jsx';
import MapControls from './MapControls.jsx';
import MapSearch from './MapSearch.jsx';
import RegionSelector from './RegionSelector.jsx';
import RoadFilters from './RoadFilters.jsx';
import RoadConditionLegend from './RoadConditionLegend.jsx';
import RoadInspectionPanel from './RoadInspectionPanel.jsx';
import CitizenReportForm from './CitizenReportForm.jsx';
import GISCoverageIndicator from './GISCoverageIndicator.jsx';
import GISLoadingState from './GISLoadingState.jsx';
import GISErrorState from './GISErrorState.jsx';
import { INDIA_CENTER, INDIA_INITIAL_ZOOM, bboxToLatLngBounds } from '../core/constants.ts';
import { createGisClient } from '../core/gisClient.ts';
import {
  createTileRuntimeState,
  reduceTileRuntimeEvent,
  resolveTileProviderConfig,
} from '../core/tileProvider.ts';

export default function SramsGisWorkspace({
  gisClient: providedClient = null,
  apiBaseUrl = '/api/v1',
  getAuthToken = () => '',
  getCsrfToken = null,
  credentials = undefined,
  tileEnv = null,
  tileConfig = null,
  authPrincipal = null,
  assignedEngineers = [],
  onSessionExpired = null,
  initialCenter = INDIA_CENTER,
  initialZoom = INDIA_INITIAL_ZOOM,
  minZoom = 4,
  maxBounds = [
    [2.0, 62.0],
    [40.0, 102.0],
  ],
  initialRegionId = '',
  layers = { showBoundaries: true, showReports: true },
  theme = null,
  enableCitizenReporting = true,
  showOverviewStrip = true,
  className = '',
  onOverviewLoaded = null,
  onActiveRegionsChange = null,
  onReportSubmitted = null,
  onSummaryLoaded = null,
  onMaintenanceLoaded = null,
  onSegmentSelect = null,
  focusSegmentRequest = null,
}) {
  const getAuthTokenRef = useRef(getAuthToken);
  const getCsrfTokenRef = useRef(getCsrfToken);
  const onSessionExpiredRef = useRef(onSessionExpired);
  const onActiveRegionsChangeRef = useRef(onActiveRegionsChange);
  const onOverviewLoadedRef = useRef(onOverviewLoaded);
  const onReportSubmittedRef = useRef(onReportSubmitted);
  const onSummaryLoadedRef = useRef(onSummaryLoaded);
  const onMaintenanceLoadedRef = useRef(onMaintenanceLoaded);
  const onSegmentSelectRef = useRef(onSegmentSelect);
  getAuthTokenRef.current = getAuthToken;
  getCsrfTokenRef.current = getCsrfToken;
  onSessionExpiredRef.current = onSessionExpired;
  onActiveRegionsChangeRef.current = onActiveRegionsChange;
  onOverviewLoadedRef.current = onOverviewLoaded;
  onReportSubmittedRef.current = onReportSubmitted;
  onSummaryLoadedRef.current = onSummaryLoaded;
  onMaintenanceLoadedRef.current = onMaintenanceLoaded;
  onSegmentSelectRef.current = onSegmentSelect;

  const gisClient = useMemo(
    () =>
      providedClient ||
      createGisClient({
        baseUrl: apiBaseUrl,
        getAuthToken: () => getAuthTokenRef.current?.() || '',
        getCsrfToken: () => getCsrfTokenRef.current?.() || '',
        credentials,
        onUnauthorized: () => onSessionExpiredRef.current?.(),
        validateContracts: true,
      }),
    [providedClient, apiBaseUrl, credentials]
  );

  const [tileState, dispatchTile] = useReducer(
    reduceTileRuntimeEvent,
    null,
    () => createTileRuntimeState(tileConfig || resolveTileProviderConfig(tileEnv))
  );

  const [nationalOverview, setNationalOverview] = useState(null);
  const [showStatesDirectory, setShowStatesDirectory] = useState(false);

  const [zoom, setZoom] = useState(initialZoom);
  const [flyToTarget, setFlyToTarget] = useState(null);
  const [showBoundaries, setShowBoundaries] = useState(layers?.showBoundaries ?? true);
  const [showReports, setShowReports] = useState(layers?.showReports ?? true);

  const [states, setStates] = useState([]);
  const [regionLevels, setRegionLevels] = useState([[]]);
  const [selectedRegionPath, setSelectedRegionPath] = useState([]);
  const [loadingRegionLevel, setLoadingRegionLevel] = useState(-1);
  const regionLoadSequenceRef = useRef(0);
  const selectedStateId = selectedRegionPath.find((region) => ['state', 'union_territory'].includes(region.region_type))?.region_id || '';
  const selectedDistrictId = selectedRegionPath.find((region) => region.region_type === 'district')?.region_id || '';
  const selectedSubdivisionId = [...selectedRegionPath].reverse().find((region) => !['state', 'union_territory', 'district'].includes(region.region_type))?.region_id || '';
  const [selectedRegionFeature, setSelectedRegionFeature] = useState(null);

  const [allActiveRegions, setAllActiveRegions] = useState([]);
  const [activeViewportRegions, setActiveViewportRegions] = useState([]);
  const [viewportInCoverage, setViewportInCoverage] = useState(false);

  const [conditionFilter, setConditionFilter] = useState('');
  const [highwayFilter, setHighwayFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [tileCacheBuster, setTileCacheBuster] = useState(0);

  const [showReportForm, setShowReportForm] = useState(false);
  const [pickMapCoords, setPickMapCoords] = useState(false);
  const [pickedLocation, setPickedLocation] = useState(null);

  const [summary, setSummary] = useState(null);
  const [loadingRegions, setLoadingRegions] = useState(true);
  const [loadingSummary, setLoadingSummary] = useState(true);
  const [gisError, setGisError] = useState('');

  const [segmentDetail, setSegmentDetail] = useState(null);
  const [highlightedCorridor, setHighlightedCorridor] = useState(null);
  const [segmentReports, setSegmentReports] = useState([]);
  const [loadingSegment, setLoadingSegment] = useState(false);
  const [segmentError, setSegmentError] = useState('');
  const [maintenanceQueue, setMaintenanceQueue] = useState([]);
  const [maintenanceStatusFilter, setMaintenanceStatusFilter] = useState('');
  const [loadingQueue, setLoadingQueue] = useState(false);

  const segAbortRef = useRef(null);
  const summaryAbortRef = useRef(null);
  const coverageAbortRef = useRef(null);
  const coverageTimerRef = useRef(null);
  const initialRegionAppliedRef = useRef(false);
  const skipInitialViewportCovRef = useRef(true);

  const loadStates = useCallback(() => {
    setLoadingRegions(true);
    setGisError('');
    Promise.all([
      gisClient.fetchRegions({ regionType: 'state,union_territory', limit: 100 }),
      gisClient.fetchGisCoverage({ includeGeometry: true }).catch(() => ({ active_regions: [] })),
      gisClient.fetchNationalOverview().catch(() => null),
    ])
      .then(([regData, covData, overviewData]) => {
        const rootRegions = regData.items || [];
        setStates(rootRegions);
        setSelectedRegionPath([]);
        setRegionLevels([rootRegions]);
        const active = covData?.active_regions || [];
        setAllActiveRegions(active);
        setActiveViewportRegions(active);
        setViewportInCoverage(active.length > 0);
        onActiveRegionsChangeRef.current?.(active);
        if (overviewData) {
          setNationalOverview(overviewData);
          onOverviewLoadedRef.current?.(overviewData);
        }
      })
      .catch((err) => setGisError(err.message || 'Unable to load administrative regions.'))
      .finally(() => setLoadingRegions(false));
  }, [gisClient]);

  useEffect(() => {
    loadStates();
    return () => {
      if (coverageTimerRef.current) clearTimeout(coverageTimerRef.current);
      if (coverageAbortRef.current) coverageAbortRef.current.abort();
    };
  }, [loadStates]);

  const loadSummary = useCallback(() => {
    if (summaryAbortRef.current) {
      summaryAbortRef.current.abort();
    }
    const controller = new AbortController();
    summaryAbortRef.current = controller;
    setLoadingSummary(true);

    gisClient
      .fetchGisSummary(
        {
          regionId: selectedSubdivisionId || '',
          stateId: !selectedSubdivisionId ? selectedStateId : '',
          districtId: !selectedSubdivisionId ? selectedDistrictId : '',
        },
        { signal: controller.signal }
      )
      .then((data) => {
        setSummary(data);
        onSummaryLoadedRef.current?.(data);
      })
      .catch((err) => {
        if (err.name !== 'AbortError') {
          setGisError((prev) => prev || err.message || 'Unable to load GIS summary.');
        }
      })
      .finally(() => setLoadingSummary(false));
  }, [gisClient, selectedStateId, selectedDistrictId, selectedSubdivisionId]);

  useEffect(() => {
    loadSummary();
    return () => {
      if (summaryAbortRef.current) summaryAbortRef.current.abort();
    };
  }, [loadSummary]);

  const loadMaintenanceQueue = useCallback(() => {
    if (!authPrincipal) {
      setMaintenanceQueue([]);
      onMaintenanceLoadedRef.current?.({ items: [], total: 0 });
      return;
    }
    setLoadingQueue(true);
    gisClient
      .fetchMaintenanceQueue({ workStatus: maintenanceStatusFilter, limit: 25 })
      .then((res) => {
        setMaintenanceQueue(res.items || []);
        onMaintenanceLoadedRef.current?.(res);
      })
      .catch(() => {
        setMaintenanceQueue([]);
        onMaintenanceLoadedRef.current?.({ items: [], total: 0 });
      })
      .finally(() => setLoadingQueue(false));
  }, [authPrincipal, gisClient, maintenanceStatusFilter]);

  useEffect(() => {
    loadMaintenanceQueue();
  }, [loadMaintenanceQueue]);

  const handleViewportChange = useCallback(
    ({ zoom: nextZoom, bbox }) => {
      setZoom(nextZoom);
      if (!Array.isArray(bbox) || bbox.length !== 4) return;
      if (skipInitialViewportCovRef.current && nextZoom === initialZoom) {
        skipInitialViewportCovRef.current = false;
        return;
      }
      skipInitialViewportCovRef.current = false;
      if (coverageTimerRef.current) clearTimeout(coverageTimerRef.current);
      coverageTimerRef.current = setTimeout(() => {
        if (coverageAbortRef.current) coverageAbortRef.current.abort();
        const controller = new AbortController();
        coverageAbortRef.current = controller;
        gisClient
          .fetchGisCoverage({ bbox }, { signal: controller.signal })
          .then((data) => {
            setActiveViewportRegions(data.active_regions || []);
            setViewportInCoverage(Boolean(data.viewport_in_coverage));
          })
          .catch(() => {});
      }, 220);
    },
    [gisClient, initialZoom]
  );

  const focusRegion = useCallback(
    async (regionId, maxZoom) => {
      if (!regionId) {
        setSelectedRegionFeature(null);
        return;
      }
      try {
        const reg = await gisClient.fetchRegionDetail(regionId, { includeGeometry: true });
        setSelectedRegionFeature(reg);
        const bounds = bboxToLatLngBounds(reg.bbox);
        if (bounds) {
          setFlyToTarget({ bounds, maxZoom });
        }
      } catch (err) {
        setGisError(err.message || 'Unable to load region boundary.');
      }
    },
    [gisClient]
  );

  useEffect(() => {
    if (initialRegionId && !initialRegionAppliedRef.current) {
      initialRegionAppliedRef.current = true;
      focusRegion(initialRegionId, 12);
    }
  }, [initialRegionId, focusRegion]);

  const clearSegmentSelection = () => {
    setSegmentDetail(null);
    setHighlightedCorridor(null);
    setSegmentReports([]);
    setSegmentError('');
  };

  const handleSelectRegionLevel = async (levelIndex, regionId) => {
    const requestSequence = ++regionLoadSequenceRef.current;
    setLoadingRegionLevel(-1);
    const nextPath = selectedRegionPath.slice(0, levelIndex);
    const selected = regionId
      ? (regionLevels[levelIndex] || []).find((region) => region.region_id === regionId)
      : null;
    if (selected) nextPath.push(selected);
    setSelectedRegionPath(nextPath);
    setRegionLevels(regionLevels.slice(0, levelIndex + 1));
    clearSegmentSelection();

    if (!selected) {
      const parent = nextPath[nextPath.length - 1];
      if (parent) focusRegion(parent.region_id, Math.min(8 + nextPath.length * 2, 15));
      else {
        setSelectedRegionFeature(null);
        setFlyToTarget({ center: initialCenter, zoom: initialZoom });
      }
      return;
    }

    focusRegion(selected.region_id, Math.min(8 + (levelIndex + 1) * 2, 16));
    setLoadingRegionLevel(levelIndex + 1);
    try {
      const children = await gisClient.fetchRegionChildren(selected.region_id);
      if (requestSequence !== regionLoadSequenceRef.current) return;
      const childRegions = children.items || [];
      if (childRegions.length) {
        setRegionLevels([...regionLevels.slice(0, levelIndex + 1), childRegions]);
      }
    } catch {
      if (requestSequence === regionLoadSequenceRef.current) {
        setRegionLevels(regionLevels.slice(0, levelIndex + 1));
      }
    } finally {
      if (requestSequence === regionLoadSequenceRef.current) setLoadingRegionLevel(-1);
    }
  };

  const handleSelectSegment = useCallback(
    async (segmentId) => {
      if (!segmentId) return;
      if (segAbortRef.current) {
        segAbortRef.current.abort();
      }
      const controller = new AbortController();
      segAbortRef.current = controller;

      setLoadingSegment(true);
      setSegmentError('');
      try {
        const [detailData, reportsData] = await Promise.all([
          gisClient.fetchRoadSegmentDetail(segmentId, { signal: controller.signal }),
          gisClient.fetchSegmentReports(segmentId, { limit: 25 }, { signal: controller.signal }),
        ]);
        setSegmentDetail(detailData);
        setSegmentReports(reportsData.items || []);
        onSegmentSelectRef.current?.(detailData, reportsData.items || []);
      } catch (err) {
        if (err.name !== 'AbortError') {
          setSegmentError(err.message || 'Unable to load segment details.');
        }
      } finally {
        setLoadingSegment(false);
      }
    },
    [gisClient]
  );

  useEffect(() => {
    if (!focusSegmentRequest?.segmentId) return;
    const segId = focusSegmentRequest.segmentId;
    handleSelectSegment(segId);
    gisClient
      .fetchRoadSegmentsByIds([segId], { limit: 1 })
      .then((fc) => {
        setHighlightedCorridor(fc);
        const feat = fc?.features?.[0];
        const coords = feat?.geometry?.coordinates;
        if (Array.isArray(coords) && coords.length > 0) {
          let minLon = Infinity;
          let minLat = Infinity;
          let maxLon = -Infinity;
          let maxLat = -Infinity;
          for (const pt of coords) {
            if (Array.isArray(pt) && pt.length >= 2) {
              minLon = Math.min(minLon, pt[0]);
              minLat = Math.min(minLat, pt[1]);
              maxLon = Math.max(maxLon, pt[0]);
              maxLat = Math.max(maxLat, pt[1]);
            }
          }
          if (Number.isFinite(minLon) && Number.isFinite(minLat)) {
            setFlyToTarget({
              bounds: [
                [minLat, minLon],
                [maxLat, maxLon],
              ],
              maxZoom: 16,
            });
          }
        }
      })
      .catch(() => {});
  }, [focusSegmentRequest, gisClient, handleSelectSegment]);

  const handleSegmentUpdated = useCallback(
    (segmentId) => {
      setTileCacheBuster((v) => v + 1);
      loadSummary();
      loadMaintenanceQueue();
      if (segmentId) {
        handleSelectSegment(segmentId);
      }
    },
    [handleSelectSegment, loadMaintenanceQueue, loadSummary]
  );

  const handleReportSubmitted = useCallback(
    (submitted) => {
      setTileCacheBuster((v) => v + 1);
      loadSummary();
      if (submitted?.segment_id) {
        handleSelectSegment(submitted.segment_id);
      }
      onReportSubmittedRef.current?.(submitted);
    },
    [handleSelectSegment, loadSummary]
  );

  const handleSelectSearchResult = useCallback(
    (item) => {
      handleSelectSegment(item.segment_id);
      if (Array.isArray(item.segment_ids) && item.segment_ids.length > 0) {
        gisClient
          .fetchRoadSegmentsByIds(item.segment_ids, { limit: 500 })
          .then((fc) => setHighlightedCorridor(fc))
          .catch(() => setHighlightedCorridor(null));
      } else {
        setHighlightedCorridor(null);
      }
      const bounds = bboxToLatLngBounds(item.bbox);
      if (bounds) {
        setFlyToTarget({
          bounds,
          maxZoom: item.segment_count > 10 ? 14 : 17,
        });
      }
    },
    [gisClient, handleSelectSegment]
  );

  const primaryActiveRegion = allActiveRegions[0] || null;

  const handleClearRegionFilters = useCallback(() => {
    regionLoadSequenceRef.current += 1;
    setSelectedRegionPath([]);
    setRegionLevels([states]);
    setSelectedRegionFeature(null);
    setSegmentDetail(null);
    setHighlightedCorridor(null);
    setSegmentReports([]);
    setSegmentError('');
  }, [states]);

  const handleFocusActiveRegion = useCallback(() => {
    regionLoadSequenceRef.current += 1;
    setSelectedRegionPath([]);
    setRegionLevels([states]);
    setSelectedRegionFeature(null);
    const bounds = bboxToLatLngBounds(primaryActiveRegion?.bbox);
    if (bounds) {
      setFlyToTarget({ bounds, maxZoom: 13 });
    }
  }, [primaryActiveRegion, states]);

  const handleResetIndia = useCallback(() => {
    handleClearRegionFilters();
    setFlyToTarget({ center: initialCenter, zoom: initialZoom });
  }, [handleClearRegionFilters, initialCenter, initialZoom]);

  const handleSelectMapRegion = useCallback(
    (regId) => focusRegion(regId, 10),
    [focusRegion]
  );
  const handleMapClick = useCallback((coords) => setPickedLocation(coords), []);
  const handleTileLoad = useCallback(() => dispatchTile({ type: 'TILE_LOAD' }), []);
  const handleTileError = useCallback(() => dispatchTile({ type: 'TILE_ERROR' }), []);
  const handleVectorTileError = useCallback((msg) => setGisError(msg), []);
  const handleManualRetryPrimary = useCallback(
    () => dispatchTile({ type: 'MANUAL_RETRY_PRIMARY' }),
    []
  );
  const handleClearSegmentSelection = useCallback(() => {
    setSegmentDetail(null);
    setHighlightedCorridor(null);
    setSegmentReports([]);
    setSegmentError('');
    onSegmentSelectRef.current?.(null, []);
  }, []);

  const themeStyle = useMemo(() => {
    if (!theme || typeof theme !== 'object') return undefined;
    const style = {};
    if (theme.primaryColor) style['--gis-navy-900'] = theme.primaryColor;
    if (theme.accentColor) style['--gis-teal-600'] = theme.accentColor;
    if (theme.surfaceColor) style['--gis-bg-surface'] = theme.surfaceColor;
    if (theme.pageBackground) style['--gis-bg-page'] = theme.pageBackground;
    return style;
  }, [theme]);

  return (
    <div className={`srams-gis-workspace ${className}`.trim()} style={themeStyle}>
      {showOverviewStrip && (nationalOverview || summary) && (
        <div className="gis-overview-block">
          <div className="gis-overview-actions">
            {(loadingRegions || loadingSummary) && <GISLoadingState message="Syncing GIS coverage..." />}
            {nationalOverview?.states_summary?.length > 0 && (
              <button
                type="button"
                className="gis-btn gis-btn-teal gis-btn-sm"
                onClick={() => setShowStatesDirectory((v) => !v)}
              >
                {showStatesDirectory ? 'Hide National Directory' : 'India State Coverage Directory'}
              </button>
            )}
          </div>

          <div className="gis-kpi-strip" aria-label="National Geographic vs SRAMS Intelligence Coverage">
            <div className="gis-kpi-card">
              <span>India Admin Hierarchy</span>
              <strong>
                {nationalOverview
                  ? `${nationalOverview.hierarchy.states} States + ${nationalOverview.hierarchy.union_territories} UTs`
                  : `${states.length} States/UTs`}
              </strong>
              {nationalOverview && (
                <small>
                  {nationalOverview.coverage.geographic_availability_states_pct}% geo mapped (
                  {nationalOverview.hierarchy.districts.toLocaleString()} districts,{' '}
                  {nationalOverview.hierarchy.municipalities.toLocaleString()} ULBs)
                </small>
              )}
            </div>
            <div className="gis-kpi-card">
              <span>Active SRAMS Jurisdictions</span>
              <strong>{allActiveRegions.length}</strong>
              {nationalOverview && (
                <small style={{ color: '#15803d', fontWeight: 600 }}>
                  {nationalOverview.coverage.intelligence_coverage_municipalities_pct}% of{' '}
                  {nationalOverview.hierarchy.municipalities} mapped ULBs
                </small>
              )}
            </div>
            <div className="gis-kpi-card">
              <span>Awaiting Activation</span>
              <strong>
                {nationalOverview
                  ? nationalOverview.coverage.awaiting_activation_municipalities_count.toLocaleString()
                  : '—'}
              </strong>
              <small style={{ color: '#b45309' }}>
                Mapped boundaries without SRAMS road records
              </small>
            </div>
            {summary && (
              <>
                <div className="gis-kpi-card">
                  <span>Imported Road Segments</span>
                  <strong>{summary.total_segments.toLocaleString()}</strong>
                  <small>{summary.total_road_length_km.toLocaleString()} km active network</small>
                </div>
                <div className="gis-kpi-card">
                  <span>Assessed vs Unverified</span>
                  <strong>
                    {summary.assessed_segments.toLocaleString()} / {summary.unverified_segments.toLocaleString()}
                  </strong>
                  <small>
                    G {summary.green_segments} · Y {summary.yellow_segments} · R {summary.red_segments}
                  </small>
                </div>
              </>
            )}
          </div>

          {showStatesDirectory && nationalOverview?.states_summary && (
            <div className="gis-states-drawer">
              <div className="gis-states-drawer-head">
                <strong>
                  India Geographic Boundaries vs SRAMS Road Intelligence (
                  {nationalOverview.hierarchy.states_and_union_territories} States/UTs)
                </strong>
                <span className="gis-muted-note">
                  Click any State/UT to inspect districts and activation status.
                </span>
              </div>
              <div className="gis-states-grid">
                {nationalOverview.states_summary.map((st) => (
                  <button
                    key={st.region_id}
                    type="button"
                    className={`gis-state-chip tier-${st.intelligence_tier} ${
                      selectedStateId === st.region_id ? 'is-selected' : ''
                    }`}
                    onClick={() => {
                      handleSelectRegionLevel(0, st.region_id);
                      setShowStatesDirectory(false);
                    }}
                  >
                    <strong>{st.name}</strong>
                    <span>
                      {st.has_active_roads
                        ? `${st.active_segment_count.toLocaleString()} segs (${st.active_road_length_km} km)`
                        : `${st.district_count} districts · Awaiting`}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      <div className="gis-workspace-grid">
        <div className="gis-sidebar">
          <GISErrorState
            message={gisError}
            onRetry={() => {
              setTileCacheBuster((v) => v + 1);
              loadStates();
              loadSummary();
            }}
          />
          <RegionSelector
            regionLevels={regionLevels}
            selectedRegionPath={selectedRegionPath}
            loadingRegions={loadingRegions}
            loadingRegionLevel={loadingRegionLevel}
            onSelectRegionLevel={handleSelectRegionLevel}
          />
          <MapSearch
            gisClient={gisClient}
            selectedStateId={selectedStateId}
            selectedDistrictId={selectedDistrictId}
            selectedSubdivisionId={selectedSubdivisionId}
            selectedRegionFeature={selectedRegionFeature}
            conditionFilter={conditionFilter}
            highwayFilter={highwayFilter}
            priorityFilter={priorityFilter}
            authPrincipal={authPrincipal}
            onSelectSearchResult={handleSelectSearchResult}
            onClearRegionFilters={handleClearRegionFilters}
          />
          <RoadFilters
            conditionFilter={conditionFilter}
            highwayFilter={highwayFilter}
            priorityFilter={priorityFilter}
            onChangeCondition={setConditionFilter}
            onChangeHighway={setHighwayFilter}
            onChangePriority={setPriorityFilter}
          />
          {authPrincipal && (
            <div className="gis-card gis-oversight-card">
              <div className="gis-inspect-header" style={{ marginBottom: '0.45rem' }}>
                <h3 className="gis-card-title" style={{ marginBottom: 0 }}>
                  Maintenance Oversight Queue
                </h3>
                <button
                  type="button"
                  className="gis-btn-inline"
                  onClick={loadMaintenanceQueue}
                  disabled={loadingQueue}
                >
                  {loadingQueue ? 'Syncing...' : 'Refresh'}
                </button>
              </div>
              <select
                className="gis-input"
                aria-label="Filter maintenance work status"
                value={maintenanceStatusFilter}
                onChange={(e) => setMaintenanceStatusFilter(e.target.value)}
                style={{ marginBottom: '0.55rem' }}
              >
                <option value="">All Work Orders</option>
                <option value="reported">Reported / Open</option>
                <option value="scheduled">Repair Scheduled</option>
                <option value="in_progress">Work In Progress</option>
                <option value="completed">Completed</option>
              </select>
              {maintenanceQueue.length === 0 ? (
                <p className="gis-muted-note">No maintenance work orders logged in this status yet.</p>
              ) : (
                <ul className="gis-history-list">
                  {maintenanceQueue.map((item) => (
                    <li key={item.action_id} className="gis-history-item">
                      <button
                        type="button"
                        className="gis-btn-inline"
                        style={{ textAlign: 'left', width: '100%' }}
                        onClick={() => item.segment_id && handleSelectSegment(item.segment_id)}
                      >
                        <strong>{item.road_name || item.road_ref || item.segment_id?.slice(0, 8)}</strong>
                      </button>
                      <div className="hit-meta">
                        <span>{item.work_status}</span>
                        <span>{item.new_condition?.toUpperCase()}</span>
                        {item.assigned_engineer_code && <span>{item.assigned_engineer_code}</span>}
                        {item.scheduled_date && <span>{item.scheduled_date}</span>}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
          {enableCitizenReporting && showReportForm && (
            <CitizenReportForm
              gisClient={gisClient}
              pickedLocation={pickedLocation}
              onPickModeChange={setPickMapCoords}
              onReportSubmitted={handleReportSubmitted}
              onClose={() => {
                setShowReportForm(false);
                setPickMapCoords(false);
              }}
            />
          )}
          <RoadConditionLegend />
        </div>

        <div className="gis-map-column">
          <MapControls
            zoom={zoom}
            showBoundaries={showBoundaries}
            showReports={showReports}
            showReportForm={showReportForm}
            enableCitizenReporting={enableCitizenReporting}
            activeRegionLabel={primaryActiveRegion?.region_name || ''}
            onToggleBoundaries={() => setShowBoundaries((v) => !v)}
            onToggleReports={() => setShowReports((v) => !v)}
            onToggleReportForm={() => {
              setShowReportForm((v) => !v);
              setPickMapCoords(false);
            }}
            onFocusActiveRegion={handleFocusActiveRegion}
            onResetIndia={handleResetIndia}
          />
          <GISCoverageIndicator
            viewportInCoverage={viewportInCoverage}
            activeViewportRegions={activeViewportRegions}
            allActiveRegions={allActiveRegions}
            selectedSegment={segmentDetail?.segment || null}
            selectedRegionFeature={selectedRegionFeature}
            tileConfig={tileState.activeConfig}
            tileState={tileState}
            authPrincipal={authPrincipal}
            onRetryPrimaryTiles={handleManualRetryPrimary}
            onFocusActiveRegion={handleFocusActiveRegion}
          />
          <GISMap
            gisClient={gisClient}
            tileConfig={tileState.activeConfig}
            tileState={tileState}
            initialCenter={initialCenter}
            initialZoom={initialZoom}
            minZoom={minZoom}
            maxBounds={maxBounds}
            conditionFilter={conditionFilter}
            highwayFilter={highwayFilter}
            priorityFilter={priorityFilter}
            tileCacheBuster={tileCacheBuster}
            showBoundaries={showBoundaries}
            showReports={showReports}
            activeCoverageRegions={allActiveRegions}
            selectedSegmentFeature={segmentDetail?.segment || null}
            highlightedCorridor={highlightedCorridor}
            selectedRegionFeature={selectedRegionFeature}
            reports={segmentReports}
            pickedLocation={pickedLocation}
            flyToTarget={flyToTarget}
            onSelectSegment={handleSelectSegment}
            onSelectMapRegion={handleSelectMapRegion}
            onViewportChange={handleViewportChange}
            onMapClick={pickMapCoords ? handleMapClick : null}
            onTileLoad={handleTileLoad}
            onTileError={handleTileError}
            onVectorTileError={handleVectorTileError}
          />
          <RoadInspectionPanel
            detail={segmentDetail}
            reports={segmentReports}
            loading={loadingSegment}
            error={segmentError}
            viewportInCoverage={viewportInCoverage}
            authPrincipal={authPrincipal}
            assignedEngineers={assignedEngineers}
            gisClient={gisClient}
            onSegmentUpdated={handleSegmentUpdated}
            onClose={handleClearSegmentSelection}
          />
        </div>
      </div>
    </div>
  );
}
