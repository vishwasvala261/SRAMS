import React, { useCallback, useEffect, useMemo, useReducer, useRef, useState } from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useRouter } from '../../router.jsx';
import DashboardSidebar from '../../components/admin/dashboard/DashboardSidebar.jsx';
import DashboardHeader from '../../components/admin/dashboard/DashboardHeader.jsx';
import DashboardMapWorkspace from '../../components/admin/dashboard/DashboardMapWorkspace.jsx';
import RepairPriorityPanel from '../../components/admin/dashboard/RepairPriorityPanel.jsx';
import RoadSummaryCards from '../../components/admin/dashboard/RoadSummaryCards.jsx';
import { normalizeDashboardPriority } from '../../components/admin/dashboard/priorityConfig.js';
import RoadDetailDrawer from '../../components/admin/dashboard/RoadDetailDrawer.jsx';
import RoadInspectionPanel from '../../../srams-gis/react/RoadInspectionPanel.jsx';
import {
  fetchGisCoverage,
  fetchGisSummary,
  fetchJurisdictionReports,
  fetchParentRoadDetail,
  fetchParentRoads,
  fetchRoadSegmentDetail,
  fetchSegmentReports,
  searchRoadSegments,
  sramsGisClient,
} from '../../services/gisService.js';
import { fetchDepartmentEngineers } from '../../services/engineerService.js';
import { getStoredAuthToken } from '../../services/authService.js';
import {
  buildRoadFocusState,
  computeGeoJsonBounds,
  executeSequentialRoadSearch,
  formatRoadSearchEmptyMessage,
} from '../../utils/roadSearchUtils.js';
import {
  createTileRuntimeState,
  reduceTileRuntimeEvent,
  resolveTileProviderConfig,
} from '../../../srams-gis/core/tileProvider.ts';
import '../../styles/adminDashboard.css';

const CONDITION_LABEL_MAP = {
  red: 'Damaged',
  yellow: 'Moderate',
  green: 'Good',
  grey: 'Unassessed',
};

export default function AdminDashboard() {
  const { user, logout } = useAuth();
  const { navigate } = useRouter();

  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isDetailDrawerOpen, setIsDetailDrawerOpen] = useState(false);
  const [isSigningOut, setIsSigningOut] = useState(false);

  const [gisContext, setGisContext] = useState(null);
  const [gisLoading, setGisLoading] = useState(true);
  const [gisError, setGisError] = useState('');
  const [selectedSegmentFeature, setSelectedSegmentFeature] = useState(null);
  const [selectedSegmentDetail, setSelectedSegmentDetail] = useState(null);
  const [selectedSegmentReports, setSelectedSegmentReports] = useState([]);
  const [searchMode, setSearchMode] = useState('roads');
  const [searchResults, setSearchResults] = useState([]);
  const [searchStatus, setSearchStatus] = useState('');
  const [authorizedJurisdiction, setAuthorizedJurisdiction] = useState('');
  const [roadsLoading, setRoadsLoading] = useState(false);
  const [roadsError, setRoadsError] = useState('');
  const [roadQuery, setRoadQuery] = useState('');
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [activeResultIdx, setActiveResultIdx] = useState(-1);
  const [selectedParentRoad, setSelectedParentRoad] = useState(null);
  const [highlightedCorridor, setHighlightedCorridor] = useState(null);
  const [geometryNotice, setGeometryNotice] = useState('');
  const [drawerMode, setDrawerMode] = useState('segment');
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState('');
  const [flyToTarget, setFlyToTarget] = useState(null);
  const [gisSummary, setGisSummary] = useState(null);
  const [activeCoverageRegions, setActiveCoverageRegions] = useState([]);
  const [maintenanceItems, setMaintenanceItems] = useState([]);
  const [priorityFallbackItems, setPriorityFallbackItems] = useState([]);
  const [jurisdictionReports, setJurisdictionReports] = useState([]);
  const [assignedEngineers, setAssignedEngineers] = useState([]);
  const [showReportsLayer, setShowReportsLayer] = useState(true);

  const searchSeqRef = useRef(0);
  const searchAbortRef = useRef(null);
  const detailSeqRef = useRef(0);
  const searchContainerRef = useRef(null);
  const debounceTimerRef = useRef(null);
  const initialRoadsLoadedRef = useRef(false);
  const skipNextDebounceRef = useRef(false);

  const [tileState, dispatchTile] = useReducer(
    reduceTileRuntimeEvent,
    null,
    () => createTileRuntimeState(resolveTileProviderConfig())
  );

  useEffect(() => {
    let active = true;
    const token = getStoredAuthToken();
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    setGisLoading(true);
    fetch('/api/v1/gis/principal', { credentials: 'include', headers })
      .then((res) => res.json().then((body) => ({ ok: res.ok, body })))
      .then(({ ok, body }) => {
        if (!active) return;
        if (ok && body?.success && body?.data?.gis_context) {
          setGisContext(body.data.gis_context);
          setGisError('');
        } else {
          setGisContext({ gis_configured: false, initial_viewport: null });
          setGisError(body?.error?.message || '');
        }
      })
      .catch(() => {
        if (!active) return;
        setGisContext({ gis_configured: false, initial_viewport: null });
        setGisError('Unable to load department GIS configuration.');
      })
      .finally(() => {
        if (active) setGisLoading(false);
      });
    return () => {
      active = false;
    };
  }, [user?.department_id]);

  const refreshDashboardTelemetry = useCallback(async () => {
    if (!user?.department_id) return;
    const [summaryRes, coverageRes, maintRes, reportsRes] = await Promise.all([
      fetchGisSummary().catch(() => null),
      fetchGisCoverage().catch(() => null),
      sramsGisClient.fetchMaintenanceQueue({ limit: 25 }).catch(() => null),
      fetchJurisdictionReports({ limit: 50 }).catch(() => null),
    ]);
    if (summaryRes) setGisSummary(summaryRes);
    if (Array.isArray(coverageRes?.regions)) {
      setActiveCoverageRegions(
        coverageRes.regions.filter((r) => r.activation_status === 'active')
      );
    }
    const maintList = Array.isArray(maintRes?.items) ? maintRes.items : [];
    setMaintenanceItems(maintList);
    setJurisdictionReports(Array.isArray(reportsRes?.items) ? reportsRes.items : []);

    if (maintList.length === 0 && (summaryRes?.assessed_segments || 0) > 0) {
      const [critRes, highRes] = await Promise.all([
        searchRoadSegments({ priority: 'critical', groupBy: 'segment', limit: 15 }).catch(() => null),
        searchRoadSegments({ priority: 'high', groupBy: 'segment', limit: 15 }).catch(() => null),
      ]);
      const merged = [
        ...(Array.isArray(critRes?.items) ? critRes.items : []),
        ...(Array.isArray(highRes?.items) ? highRes.items : []),
      ];
      setPriorityFallbackItems(merged);
    } else {
      setPriorityFallbackItems([]);
    }
  }, [user?.department_id]);

  useEffect(() => {
    refreshDashboardTelemetry();
    if (!user?.department_id) {
      setAssignedEngineers([]);
      return undefined;
    }
    let active = true;
    fetchDepartmentEngineers()
      .then((items) => {
        if (!active || !Array.isArray(items)) return;
        setAssignedEngineers(
          items.map((eng) => ({
            ...eng,
            engineer_code: eng.engineer_code || eng.engineer_id,
          }))
        );
      })
      .catch(() => {
        if (active) setAssignedEngineers([]);
      });
    return () => {
      active = false;
    };
  }, [user?.department_id, refreshDashboardTelemetry]);

  const priorityRecords = useMemo(() => {
    const source = maintenanceItems.length > 0 ? maintenanceItems : priorityFallbackItems;
    return source.map((item) => {
      const priority = normalizeDashboardPriority(item.new_priority ?? item.maintenance_priority);
      const rawCond = String(
        item.segment_condition || item.new_condition || item.condition || 'grey'
      ).toLowerCase();
      return {
        id: item.action_id || item.segment_id,
        segmentId: item.segment_id,
        roadName:
          item.road_name ||
          item.road_ref ||
          `Segment ${String(item.segment_id || '').slice(0, 8)}`,
        priority,
        condition: CONDITION_LABEL_MAP[rawCond] || 'Unassessed',
      };
    });
  }, [maintenanceItems, priorityFallbackItems]);

  const countsByPriority = useMemo(() => {
    const counts = { immediate: 0, high: 0, moderate: 0, low: 0 };
    if (priorityRecords.length > 0) {
      priorityRecords.forEach((rec) => {
        if (Object.prototype.hasOwnProperty.call(counts, rec.priority)) {
          counts[rec.priority] += 1;
        }
      });
      return counts;
    }
    if (gisSummary) {
      counts.high = Number(gisSummary.high_priority_segments || 0);
      return counts;
    }
    return undefined;
  }, [priorityRecords, gisSummary]);

  const runRoadSearch = useCallback(
    async (queryText = '', modeOverride = null) => {
      const targetMode = modeOverride || searchMode;
      setRoadsLoading(true);
      setRoadsError('');
      try {
        const outcome = await executeSequentialRoadSearch({
          mode: targetMode,
          query: queryText,
          limit: 15,
          seqRef: searchSeqRef,
          abortRef: searchAbortRef,
          fetchParentRoadsFn: fetchParentRoads,
          searchRoadSegmentsFn: searchRoadSegments,
        });
        if (outcome.stale || outcome.aborted) {
          return;
        }
        setSearchResults(outcome.items);
        setSearchStatus(outcome.searchStatus);
        if (outcome.authorizedJurisdiction) {
          setAuthorizedJurisdiction(outcome.authorizedJurisdiction);
        }
        setActiveResultIdx(-1);
      } catch (err) {
        setRoadsError(err?.message || 'Unable to search roads right now. Please try again.');
        setSearchResults([]);
        setSearchStatus('');
      } finally {
        setRoadsLoading(false);
      }
    },
    [searchMode]
  );

  useEffect(() => {
    if (!gisContext?.gis_configured) {
      initialRoadsLoadedRef.current = false;
      return undefined;
    }

    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current);
      debounceTimerRef.current = null;
    }

    if (!initialRoadsLoadedRef.current && roadQuery === '' && searchMode === 'roads') {
      initialRoadsLoadedRef.current = true;
      runRoadSearch('', 'roads');
      return undefined;
    }

    if (skipNextDebounceRef.current) {
      skipNextDebounceRef.current = false;
      return undefined;
    }

    debounceTimerRef.current = setTimeout(() => {
      runRoadSearch(roadQuery, searchMode);
    }, 250);

    return () => {
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
        debounceTimerRef.current = null;
      }
    };
  }, [gisContext?.gis_configured, roadQuery, searchMode, runRoadSearch]);

  useEffect(() => {
    const handleOutsideClick = (event) => {
      if (
        searchContainerRef.current &&
        !searchContainerRef.current.contains(event.target)
      ) {
        setIsSearchOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutsideClick);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
      if (searchAbortRef.current && typeof searchAbortRef.current.abort === 'function') {
        searchAbortRef.current.abort();
      }
    };
  }, []);

  const handleSelectParentRoad = useCallback(async (roadId) => {
    if (!roadId) return;
    const reqSeq = detailSeqRef.current + 1;
    detailSeqRef.current = reqSeq;
    setIsSearchOpen(false);
    setDetailLoading(true);
    setDetailError('');
    setGeometryNotice('');
    setSelectedSegmentFeature(null);
    setSelectedSegmentDetail(null);
    setSelectedSegmentReports([]);
    setDrawerMode('road');
    setIsDetailDrawerOpen(true);
    try {
      const data = await fetchParentRoadDetail(roadId);
      if (detailSeqRef.current !== reqSeq) return;
      setSelectedParentRoad(data);
      const focus = buildRoadFocusState(data);
      setHighlightedCorridor(focus.highlightFeatureCollection);
      if (focus.flyToTarget) {
        setFlyToTarget(focus.flyToTarget);
      }
      setGeometryNotice(focus.geometryWarning);
    } catch (err) {
      if (detailSeqRef.current !== reqSeq) return;
      setDetailError(err?.message || 'Unable to load parent road details.');
    } finally {
      if (detailSeqRef.current === reqSeq) {
        setDetailLoading(false);
      }
    }
  }, []);

  const handleSelectSegment = useCallback(async (segmentId, { clearParentRoad = false } = {}) => {
    if (!segmentId) return;
    const reqSeq = detailSeqRef.current + 1;
    detailSeqRef.current = reqSeq;
    setIsSearchOpen(false);
    setDetailLoading(true);
    setDetailError('');
    setGeometryNotice('');
    setSelectedSegmentDetail(null);
    setSelectedSegmentReports([]);
    if (clearParentRoad) {
      setSelectedParentRoad(null);
      setHighlightedCorridor(null);
    }
    setDrawerMode('segment');
    setIsDetailDrawerOpen(true);
    try {
      const [detail, repData] = await Promise.all([
        fetchRoadSegmentDetail(segmentId),
        fetchSegmentReports(segmentId).catch(() => ({ items: [] })),
      ]);
      if (detailSeqRef.current !== reqSeq) return;
      if (detail?.segment) {
        setSelectedSegmentFeature(detail.segment);
        setSelectedSegmentDetail(detail);
        setSelectedSegmentReports(Array.isArray(repData?.items) ? repData.items : []);
        const bounds = computeGeoJsonBounds(detail.segment);
        if (bounds) {
          const [minLon, minLat, maxLon, maxLat] = bounds;
          setFlyToTarget(
            minLon === maxLon && minLat === maxLat
              ? { center: [minLat, minLon], zoom: 17 }
              : {
                  bounds: [
                    [minLat, minLon],
                    [maxLat, maxLon],
                  ],
                  maxZoom: 18,
                }
          );
        } else {
          setGeometryNotice('No map geometry is available for this road segment.');
        }
      }
    } catch (err) {
      if (detailSeqRef.current !== reqSeq) return;
      setDetailError(err?.message || 'Unable to load road segment details.');
    } finally {
      if (detailSeqRef.current === reqSeq) {
        setDetailLoading(false);
      }
    }
  }, []);

  const handleSearchResultSelect = useCallback(
    (item) => {
      if (!item) return;
      if (searchMode === 'segments' || (!item.road_id && item.segment_id)) {
        handleSelectSegment(item.segment_id, { clearParentRoad: true });
      } else if (item.road_id) {
        handleSelectParentRoad(item.road_id);
      }
    },
    [searchMode, handleSelectParentRoad, handleSelectSegment]
  );

  const handleSearchKeyDown = (event) => {
    if (event.key === 'Escape') {
      setIsSearchOpen(false);
      setActiveResultIdx(-1);
      return;
    }
    if (!isSearchOpen || searchResults.length === 0) return;
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      setActiveResultIdx((prev) => (prev + 1) % searchResults.length);
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setActiveResultIdx((prev) => (prev <= 0 ? searchResults.length - 1 : prev - 1));
    } else if (event.key === 'Enter' && activeResultIdx >= 0 && searchResults[activeResultIdx]) {
      event.preventDefault();
      handleSearchResultSelect(searchResults[activeResultIdx]);
    }
  };

  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth >= 768) {
        setIsMobileSidebarOpen(false);
      }
    };

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setIsMobileSidebarOpen(false);
      }
    };

    window.addEventListener('resize', handleResize);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      window.removeEventListener('resize', handleResize);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, []);

  if (!user) {
    return null;
  }

  const handleNavigateModule = (item) => {
    if (item?.path) {
      navigate(item.path);
      return;
    }
    if (item?.id === 'road-management') {
      navigate('/gis');
    } else if (item?.id === 'maintenance') {
      document.getElementById('repair-priority-heading')?.scrollIntoView({ behavior: 'smooth' });
    } else if (item?.id === 'complaints') {
      setShowReportsLayer(true);
      document.getElementById('road-condition-map-heading')?.scrollIntoView({ behavior: 'smooth' });
    } else if (item?.id === 'reports-analytics') {
      document.getElementById('srams-priority-summary-heading')?.scrollIntoView({ behavior: 'smooth' });
    }
  };

  const handleOpenProfile = () => {
    navigate('/admin/portal');
  };

  const handleOpenAccountSettings = () => {
    navigate('/admin/portal#portal-account-heading');
  };

  const handleLogout = async () => {
    if (isSigningOut) return;
    setIsSigningOut(true);
    try {
      await logout();
      navigate('/admin/login', { replace: true });
    } finally {
      setIsSigningOut(false);
    }
  };

  return (
    <div className="srams-dashboard-shell" data-testid="admin-dashboard-shell">
      <DashboardSidebar
        user={user}
        activeItemId="dashboard"
        isCollapsed={isSidebarCollapsed}
        isMobileOpen={isMobileSidebarOpen}
        onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        onNavigateItem={handleNavigateModule}
        onOpenProfile={handleOpenProfile}
        onOpenAccountSettings={handleOpenAccountSettings}
      />

      <div className="srams-dashboard-main-column">
        <DashboardHeader
          title="Road Condition & Maintenance Priority Dashboard"
          subtitle="Monitor road conditions and maintenance priorities across your jurisdiction."
          user={user}
          isSigningOut={isSigningOut}
          onOpenMobileMenu={() => setIsMobileSidebarOpen(true)}
          onOpenProfile={handleOpenProfile}
          onOpenAccountSettings={handleOpenAccountSettings}
          onLogout={handleLogout}
        />

        <main className="srams-dashboard-content">
          <div className="srams-primary-workspace-grid">
            <DashboardMapWorkspace
              gisClient={sramsGisClient}
              gisContext={gisContext}
              gisLoading={gisLoading}
              gisError={gisError}
              tileState={tileState}
              activeCoverageRegions={activeCoverageRegions}
              reports={jurisdictionReports}
              showReports={showReportsLayer}
              selectedSegmentFeature={selectedSegmentFeature}
              highlightedCorridor={highlightedCorridor}
              flyToTarget={flyToTarget}
              headerActions={
                gisContext?.gis_configured ? (
                  <div
                    className="srams-corridor-toolbar"
                    data-testid="parent-road-selector"
                    ref={searchContainerRef}
                  >
                    <div className="srams-corridor-controls-row">
                      <form
                        className="srams-corridor-search-form"
                        onSubmit={(e) => {
                          e.preventDefault();
                          if (debounceTimerRef.current) {
                            clearTimeout(debounceTimerRef.current);
                            debounceTimerRef.current = null;
                          }
                          setIsSearchOpen(true);
                          runRoadSearch(roadQuery, searchMode);
                        }}
                      >
                        <input
                          type="search"
                          value={roadQuery}
                          onFocus={() => setIsSearchOpen(true)}
                          onChange={(e) => {
                            setRoadQuery(e.target.value);
                            setIsSearchOpen(true);
                          }}
                          onKeyDown={handleSearchKeyDown}
                          placeholder={
                            searchMode === 'segments'
                              ? 'Search road segments by name, NH/SH ref, or UUID...'
                              : 'Search roads by name or road code...'
                          }
                          className="srams-corridor-search-input"
                          aria-label={
                            searchMode === 'segments'
                              ? 'Search road segments'
                              : 'Search roads by name or road code'
                          }
                          aria-expanded={isSearchOpen}
                          aria-autocomplete="list"
                        />
                        {roadQuery && (
                          <button
                            type="button"
                            className="srams-corridor-clear-btn"
                            aria-label="Clear search query"
                            onClick={() => {
                              skipNextDebounceRef.current = true;
                              setRoadQuery('');
                              setRoadsError('');
                              setSearchResults([]);
                              setActiveResultIdx(-1);
                              setIsSearchOpen(false);
                              setSelectedParentRoad(null);
                              setSelectedSegmentFeature(null);
                              setHighlightedCorridor(null);
                              setGeometryNotice('');
                              if (debounceTimerRef.current) {
                                clearTimeout(debounceTimerRef.current);
                                debounceTimerRef.current = null;
                              }
                              runRoadSearch('', searchMode);
                            }}
                          >
                            ×
                          </button>
                        )}
                        <button
                          type="submit"
                          className="srams-corridor-search-btn"
                          disabled={roadsLoading}
                        >
                          {roadsLoading ? 'Searching...' : 'Find'}
                        </button>
                      </form>

                      <div
                        className="srams-search-mode-switch"
                        role="group"
                        aria-label="Search entity type"
                      >
                        <button
                          type="button"
                          className={`srams-search-mode-btn ${searchMode === 'roads' ? 'is-active' : ''}`}
                          onClick={() => {
                            if (searchMode !== 'roads') {
                              setSearchMode('roads');
                              setRoadsError('');
                              setSearchResults([]);
                              setIsSearchOpen(true);
                            }
                          }}
                        >
                          Parent Roads
                        </button>
                        <button
                          type="button"
                          className={`srams-search-mode-btn ${searchMode === 'segments' ? 'is-active' : ''}`}
                          onClick={() => {
                            if (searchMode !== 'segments') {
                              setSearchMode('segments');
                              setRoadsError('');
                              setSearchResults([]);
                              setIsSearchOpen(true);
                            }
                          }}
                        >
                          Segments
                        </button>
                      </div>
                    </div>

                    {isSearchOpen && (
                      <div
                        className="srams-corridor-dropdown"
                        role="listbox"
                        aria-label={
                          searchMode === 'segments'
                            ? 'Matching road segments'
                            : 'Matching parent roads'
                        }
                      >
                        {roadsLoading && (
                          <div className="srams-corridor-dropdown-state">
                            Searching {searchMode === 'segments' ? 'road segments' : 'parent roads'}...
                          </div>
                        )}
                        {!roadsLoading && roadsError && (
                          <div className="srams-corridor-dropdown-error" role="alert">
                            {roadsError}
                          </div>
                        )}
                        {!roadsLoading && !roadsError && searchResults.length === 0 && (
                          <div className="srams-corridor-dropdown-state">
                            {formatRoadSearchEmptyMessage({
                              mode: searchMode,
                              query: roadQuery,
                              searchStatus,
                              authorizedJurisdiction,
                            })}
                          </div>
                        )}
                        {!roadsLoading &&
                          !roadsError &&
                          searchResults.map((item, idx) => {
                            if (searchMode === 'segments') {
                              const isSelected = selectedSegmentFeature?.id === item.segment_id;
                              return (
                                <button
                                  key={item.segment_id}
                                  type="button"
                                  role="option"
                                  aria-selected={isSelected || activeResultIdx === idx}
                                  className={`srams-corridor-result-item ${
                                    isSelected || activeResultIdx === idx ? 'is-active' : ''
                                  }`}
                                  onClick={() => handleSearchResultSelect(item)}
                                >
                                  <div className="srams-corridor-result-main">
                                    <strong>{item.road_name || item.road_ref || 'Unnamed Segment'}</strong>
                                    <span className="srams-corridor-result-badge is-segment">
                                      Segment
                                    </span>
                                  </div>
                                  <div className="srams-corridor-result-meta">
                                    <span>{item.highway || 'road'}</span>
                                    <span>{item.segment_length_m ? `${item.segment_length_m} m` : ''}</span>
                                    <span>{(item.condition || 'grey').toUpperCase()}</span>
                                  </div>
                                </button>
                              );
                            }

                            const isSelected = selectedParentRoad?.road?.road_id === item.road_id;
                            const segCount = item.summary?.segment_count ?? 0;
                            const localizedSub = [item.road_name_mr, item.road_name_gu]
                              .filter(Boolean)
                              .join(' · ');
                            return (
                              <button
                                key={item.road_id}
                                type="button"
                                role="option"
                                aria-selected={isSelected || activeResultIdx === idx}
                                className={`srams-corridor-result-item ${
                                  isSelected || activeResultIdx === idx ? 'is-active' : ''
                                }`}
                                onClick={() => handleSearchResultSelect(item)}
                              >
                                <div className="srams-corridor-result-main">
                                  <strong>{item.road_name || item.road_code}</strong>
                                  <span className="srams-corridor-result-code">{item.road_code}</span>
                                </div>
                                {localizedSub && (
                                  <div className="srams-corridor-result-sub">{localizedSub}</div>
                                )}
                                <div className="srams-corridor-result-meta">
                                  <span>{item.road_type || 'Road'}</span>
                                  <span>
                                    {segCount} {segCount === 1 ? 'segment' : 'segments'}
                                  </span>
                                </div>
                              </button>
                            );
                          })}
                      </div>
                    )}

                    {geometryNotice && (
                      <div className="srams-corridor-geometry-notice" role="status">
                        {geometryNotice}
                      </div>
                    )}
                  </div>
                ) : null
              }
              onSelectSegment={handleSelectSegment}
              onTileLoad={() => dispatchTile({ type: 'TILE_LOAD' })}
              onTileError={(err) => dispatchTile({ type: 'TILE_ERROR', error: err })}
            />
            <RepairPriorityPanel
              records={priorityRecords}
              onSelectRecord={(rec) =>
                rec?.segmentId && handleSelectSegment(rec.segmentId, { clearParentRoad: true })
              }
            />
          </div>

          <RoadSummaryCards countsByPriority={countsByPriority} gisSummary={gisSummary} />
        </main>
      </div>

      <RoadDetailDrawer
        isOpen={isDetailDrawerOpen}
        onClose={() => setIsDetailDrawerOpen(false)}
        title={
          drawerMode === 'road'
            ? selectedParentRoad?.road?.road_name ||
              selectedParentRoad?.road?.road_code ||
              'Complete Road Overview'
            : selectedSegmentDetail?.segment?.properties?.road_name || 'Road Segment Details'
        }
      >
        {drawerMode === 'road' ? (
          <div className="srams-drawer-road-view" data-testid="parent-road-detail-view">
            <div className="srams-entity-badge-row">
              <span className="srams-entity-badge is-parent-road">Complete Parent Road</span>
              {selectedParentRoad?.road?.road_code && (
                <span className="srams-entity-code">{selectedParentRoad.road.road_code}</span>
              )}
            </div>

            {detailLoading && <p className="srams-drawer-muted">Loading parent road and segments...</p>}
            {detailError && <p className="srams-drawer-error">{detailError}</p>}
            {!detailLoading && geometryNotice && (
              <p className="srams-drawer-muted">{geometryNotice}</p>
            )}

            {!detailLoading && selectedParentRoad?.road && (
              <>
                <div className="srams-road-summary-box">
                  <div>
                    <span className="srams-road-stat-label">Segments</span>
                    <strong>{selectedParentRoad.summary?.segment_count ?? 0}</strong>
                  </div>
                  <div>
                    <span className="srams-road-stat-label">Total Length</span>
                    <strong>
                      {((selectedParentRoad.summary?.total_length_m || 0) / 1000).toFixed(2)} km
                    </strong>
                  </div>
                  <div>
                    <span className="srams-road-stat-label">Road Class</span>
                    <strong>{selectedParentRoad.road.road_type || 'Unspecified'}</strong>
                  </div>
                </div>

                <h3 className="srams-drawer-subheading">
                  Road Segments ({selectedParentRoad.segments?.features?.length || 0})
                </h3>
                <div className="srams-road-segment-list">
                  {(selectedParentRoad.segments?.features || []).map((feat, idx) => {
                    const p = feat.properties || {};
                    const isSelectedSeg = selectedSegmentFeature?.id === p.segment_id;
                    return (
                      <button
                        key={p.segment_id}
                        type="button"
                        className={`srams-road-segment-item ${isSelectedSeg ? 'is-selected' : ''}`}
                        onClick={() => handleSelectSegment(p.segment_id)}
                      >
                        <div className="srams-road-segment-item-top">
                          <strong>Segment #{idx + 1}</strong>
                          <span className={`srams-seg-cond is-${p.condition || 'grey'}`}>
                            {(p.condition || 'grey').toUpperCase()}
                          </span>
                        </div>
                        <div className="srams-road-segment-item-meta">
                          <span>{p.segment_length_m} m</span>
                          <span>Priority: {p.maintenance_priority || 'unassessed'}</span>
                        </div>
                      </button>
                    );
                  })}
                  {(!selectedParentRoad.segments?.features ||
                    selectedParentRoad.segments.features.length === 0) && (
                    <p className="srams-drawer-muted">No segments linked to this road yet.</p>
                  )}
                </div>
              </>
            )}
          </div>
        ) : (
          <div className="srams-drawer-segment-view" data-testid="road-segment-detail-view">
            <div className="srams-entity-badge-row">
              <span className="srams-entity-badge is-segment">Individual Road Segment</span>
              {(selectedSegmentDetail?.parent_road || selectedParentRoad?.road) && (
                <button
                  type="button"
                  className="srams-parent-road-back-btn"
                  onClick={() =>
                    handleSelectParentRoad(
                      selectedSegmentDetail?.parent_road?.road_id || selectedParentRoad?.road?.road_id
                    )
                  }
                >
                  Parent Road:{' '}
                  {selectedSegmentDetail?.parent_road?.road_name ||
                    selectedSegmentDetail?.parent_road?.road_code ||
                    selectedParentRoad?.road?.road_name ||
                    selectedParentRoad?.road?.road_code}
                </button>
              )}
            </div>
            <RoadInspectionPanel
              detail={selectedSegmentDetail}
              reports={selectedSegmentReports}
              loading={detailLoading}
              error={detailError}
              viewportInCoverage={Boolean(gisContext?.gis_configured)}
              authPrincipal={user}
              assignedEngineers={assignedEngineers}
              gisClient={sramsGisClient}
              onSegmentUpdated={(segId) => {
                handleSelectSegment(segId);
                refreshDashboardTelemetry();
              }}
              onClose={() => setIsDetailDrawerOpen(false)}
            />
          </div>
        )}
      </RoadDetailDrawer>
    </div>
  );
}
