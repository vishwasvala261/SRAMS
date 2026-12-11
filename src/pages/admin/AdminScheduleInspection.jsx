import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useRouter } from '../../router.jsx';
import DashboardSidebar from '../../components/admin/dashboard/DashboardSidebar.jsx';
import DashboardHeader from '../../components/admin/dashboard/DashboardHeader.jsx';
import SearchableSelect from '../../components/admin/SearchableSelect.jsx';
import { AdminUiIcon } from '../../components/Icons.jsx';
import InspectionLocationPicker from '../../components/inspections/InspectionLocationPicker.jsx';
import { fetchDepartmentEngineers } from '../../services/engineerService.js';
import { createAdminAssignment, fetchAssignedRoads } from '../../services/assignmentService.js';
import '../../styles/adminDashboard.css';

function getCurrentLocalDateTimeInput() {
  const now = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(
    now.getHours()
  )}:${pad(now.getMinutes())}`;
}

const INITIAL_SCHEDULE_FORM = {
  roadId: '',
  roadName: '',
  roadType: '',
  location: '',
  assignedEngineerId: '',
  deadline: ''
};

export default function AdminScheduleInspection() {
  const { user, logout } = useAuth();
  const { navigate } = useRouter();
  const roadIdInputRef = useRef(null);

  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isSigningOut, setIsSigningOut] = useState(false);

  const [engineers, setEngineers] = useState([]);
  const [loadingEngineers, setLoadingEngineers] = useState(true);

  const [assignedRoads, setAssignedRoads] = useState([]);
  const [loadingAssignedRoads, setLoadingAssignedRoads] = useState(true);
  const [assignedRoadsError, setAssignedRoadsError] = useState('');
  const [selectedAssignedRoad, setSelectedAssignedRoad] = useState(null);

  const [form, setForm] = useState(INITIAL_SCHEDULE_FORM);
  const [locationSelection, setLocationSelection] = useState(null);
  const [showLocationPicker, setShowLocationPicker] = useState(false);
  const [formErrors, setFormErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [isScheduling, setIsScheduling] = useState(false);

  const engineerOptions = useMemo(
    () =>
      engineers.map((eng) => ({
        code: eng.engineer_id,
        name: `${eng.full_name} (${eng.engineer_id})`
      })),
    [engineers]
  );

  const assignedRoadOptions = useMemo(
    () =>
      assignedRoads.map((road) => ({
        code: road.road_id,
        name: road.road_code ? `${road.road_name} (${road.road_code})` : road.road_name,
        road,
        searchText: [
          road.road_name,
          road.road_code,
          road.road_id,
          road.road_type,
          road.admin_region_name,
          road.location
        ]
          .filter(Boolean)
          .join(' ')
      })),
    [assignedRoads]
  );

  const loadEngineers = useCallback(async () => {
    setLoadingEngineers(true);
    try {
      const list = await fetchDepartmentEngineers();
      setEngineers(list);
    } catch {
      setEngineers([]);
    } finally {
      setLoadingEngineers(false);
    }
  }, []);

  const loadAssignedRoads = useCallback(async (signal) => {
    setLoadingAssignedRoads(true);
    setAssignedRoadsError('');
    try {
      const data = await fetchAssignedRoads({ signal });
      setAssignedRoads(Array.isArray(data?.items) ? data.items : []);
    } catch (err) {
      if (err?.name === 'AbortError') return;
      setAssignedRoads([]);
      setAssignedRoadsError(
        err?.message || 'Unable to load previously assigned roads right now.'
      );
    } finally {
      if (!signal?.aborted) {
        setLoadingAssignedRoads(false);
      }
    }
  }, []);

  useEffect(() => {
    if (!user?.department_id) return undefined;
    const controller = new AbortController();
    loadEngineers();
    loadAssignedRoads(controller.signal);
    return () => controller.abort();
  }, [user?.department_id, loadEngineers, loadAssignedRoads]);

  useEffect(() => {
    globalThis.setTimeout(() => {
      roadIdInputRef.current?.focus();
    }, 20);
  }, []);

  if (!user) return null;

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

  const handleFieldChange = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    if (field === 'roadId' && locationSelection && value.trim() !== (locationSelection.road_id || '')) {
      setLocationSelection(null);
    }
    setFormErrors((prev) => {
      if (!prev[field]) return prev;
      const next = { ...prev };
      delete next[field];
      return next;
    });
  };

  const applyAssignedSegment = (road, segment) => {
    const roadName = segment.road_name || road.road_name || '';
    const roadType = segment.road_type || road.road_type || '';
    const locationText = segment.location || road.location || '';
    setLocationSelection({
      road_id: road.road_id,
      road_code: road.road_code || null,
      road_name: roadName,
      road_type: roadType,
      road_segment_id: segment.road_segment_id || segment.segment_id,
      latitude: segment.latitude,
      longitude: segment.longitude,
      location: locationText,
      location_match_status: 'matched',
      location_source: 'road_segment',
      admin_region_id: segment.admin_region_id || null,
      admin_region_name: segment.admin_region_name || null,
      match_distance_m: segment.match_distance_m ?? 0,
      jurisdiction_valid: true
    });
    setForm((prev) => ({
      ...prev,
      roadId: road.road_id || '',
      roadName,
      roadType,
      location: locationText
    }));
    setFormErrors((prev) => {
      const next = { ...prev };
      delete next.roadId;
      delete next.roadName;
      delete next.location;
      return next;
    });
  };

  const handleSelectAssignedRoad = (option) => {
    const road = option?.road;
    if (!road) return;
    const segments = Array.isArray(road.segments) ? road.segments : [];
    const defaultSeg =
      segments.find((seg) => seg.segment_id === road.default_segment_id) || segments[0] || null;
    if (!defaultSeg || !defaultSeg.segment_id) {
      setSelectedAssignedRoad(null);
      setLocationSelection(null);
      setFormErrors((prev) => ({
        ...prev,
        roadId: 'Selected road has no active verifiable road segment. Please pick a location on the map.'
      }));
      return;
    }
    setSelectedAssignedRoad(road);
    setSubmitError('');
    applyAssignedSegment(road, defaultSeg);
  };

  const handleSelectAssignedSegment = (segmentId) => {
    if (!selectedAssignedRoad) return;
    const segments = Array.isArray(selectedAssignedRoad.segments)
      ? selectedAssignedRoad.segments
      : [];
    const chosen = segments.find((seg) => seg.segment_id === segmentId);
    if (!chosen) return;
    applyAssignedSegment(selectedAssignedRoad, chosen);
  };

  const handleClearLocation = () => {
    setSelectedAssignedRoad(null);
    setLocationSelection(null);
    setForm((prev) => ({
      ...prev,
      roadId: '',
      roadName: '',
      roadType: '',
      location: ''
    }));
  };

  const validateScheduleForm = () => {
    const errs = {};
    const hasValidatedMapMatch = Boolean(
      locationSelection &&
        locationSelection.location_match_status === 'matched' &&
        locationSelection.road_id &&
        locationSelection.road_segment_id &&
        locationSelection.latitude != null &&
        locationSelection.longitude != null
    );
    if (!hasValidatedMapMatch) {
      errs.location =
        'Select a previously assigned road or pick and confirm a valid road location on the map.';
    }

    const roadName = form.roadName.trim();
    if (!roadName) {
      errs.roadName = 'Road Name is required from the map selection.';
    } else if (roadName.length < 2 || roadName.length > 150) {
      errs.roadName = 'Road Name must be between 2 and 150 characters.';
    }

    const location = form.location.trim();
    if (!location && !errs.location) {
      errs.location = 'Location is required.';
    } else if (location && (location.length < 3 || location.length > 255)) {
      errs.location = 'Location must be between 3 and 255 characters.';
    }

    if (!form.assignedEngineerId) {
      errs.assignedEngineerId = 'Select a Civil Engineer to assign.';
    }

    if (!form.deadline) {
      errs.deadline = 'Inspection Deadline date and time is required.';
    } else {
      const chosen = new Date(form.deadline);
      if (Number.isNaN(chosen.getTime()) || chosen.getTime() <= Date.now()) {
        errs.deadline = 'Inspection Deadline must be in the future.';
      }
    }
    return errs;
  };

  const handleScheduleSubmit = async (event) => {
    event.preventDefault();
    if (isScheduling) return;
    setSubmitError('');

    const clientErrors = validateScheduleForm();
    if (Object.keys(clientErrors).length > 0) {
      setFormErrors(clientErrors);
      setSubmitError('Please correct the highlighted fields before scheduling the inspection.');
      return;
    }

    setIsScheduling(true);
    setFormErrors({});
    try {
      const res = await createAdminAssignment({
        road_id: locationSelection.road_id || null,
        road_name: form.roadName.trim(),
        location: form.location.trim(),
        road_segment_id: locationSelection.road_segment_id,
        latitude: locationSelection.latitude,
        longitude: locationSelection.longitude,
        location_match_status: 'matched',
        location_source: locationSelection.location_source || 'map_pin',
        admin_region_id: locationSelection.admin_region_id || null,
        admin_region_name: locationSelection.admin_region_name || null,
        match_distance_m: locationSelection.match_distance_m,
        assigned_engineer_id: form.assignedEngineerId,
        deadline: form.deadline
      });
      const asgnId = res?.assignment?.assignment_id || '';
      const engName = res?.assignment?.assigned_engineer_name || '';
      const query = asgnId
        ? `?scheduled=${encodeURIComponent(asgnId)}${
            engName ? `&engineer=${encodeURIComponent(engName)}` : ''
          }`
        : '';
      navigate(`/admin/inspections${query}`);
    } catch (err) {
      const mapped = {};
      if (err?.fieldErrors) {
        if (err.fieldErrors.road_id) mapped.roadId = err.fieldErrors.road_id;
        if (err.fieldErrors.road_name) mapped.roadName = err.fieldErrors.road_name;
        if (err.fieldErrors.location) mapped.location = err.fieldErrors.location;
        if (err.fieldErrors.road_segment_id && !mapped.location) {
          mapped.location = err.fieldErrors.road_segment_id;
        }
        if (err.fieldErrors.assigned_engineer_id) {
          mapped.assignedEngineerId = err.fieldErrors.assigned_engineer_id;
        }
        if (err.fieldErrors.deadline) mapped.deadline = err.fieldErrors.deadline;
      }
      setFormErrors(mapped);
      setSubmitError(
        err?.message || 'Unable to schedule the inspection right now. Please try again.'
      );
    } finally {
      setIsScheduling(false);
    }
  };

  return (
    <div className="srams-dashboard-shell" data-testid="admin-schedule-inspection-shell">
      <DashboardSidebar
        user={user}
        activeItemId="inspections"
        isCollapsed={isSidebarCollapsed}
        isMobileOpen={isMobileSidebarOpen}
        onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        onNavigateItem={(item) => item?.path && navigate(item.path)}
        onOpenProfile={() => navigate('/admin/portal')}
        onOpenAccountSettings={() => navigate('/admin/portal#portal-account-heading')}
      />

      <div className="srams-dashboard-main-column">
        <DashboardHeader
          title="Schedule New Inspection"
          subtitle="Assign a road stretch to a registered Civil Engineer within your department."
          user={user}
          isSigningOut={isSigningOut}
          onOpenMobileMenu={() => setIsMobileSidebarOpen(true)}
          onOpenProfile={() => navigate('/admin/portal')}
          onOpenAccountSettings={() => navigate('/admin/portal#portal-account-heading')}
          onLogout={handleLogout}
        />

        <main className="srams-dashboard-content srams-asgn-workspace">
          <div className="srams-eng-toolbar srams-asgn-toolbar">
            <div className="srams-eng-toolbar-info">
              <button
                type="button"
                className="btn btn-outline btn-sm srams-asgn-back-btn"
                onClick={() => navigate('/admin/inspections')}
                data-testid="back-to-inspections-btn"
              >
                <AdminUiIcon name="arrow-left" size={15} />
                <span>Back to Inspections</span>
              </button>
            </div>

            <div className="srams-eng-toolbar-actions">
              <span className="srams-eng-dept-tag">
                <AdminUiIcon name="department" size={15} />
                <span>{user.department_name}</span>
              </span>
            </div>
          </div>

          <section
            className="srams-workspace-card srams-asgn-card srams-asgn-schedule-panel"
            aria-labelledby="schedule-inspection-page-heading"
            data-testid="schedule-inspection-section"
          >
            <div className="srams-workspace-header">
              <div>
                <h2 id="schedule-inspection-page-heading" className="srams-workspace-title">
                  Schedule New Inspection
                </h2>
                <p className="srams-asgn-card-sub">
                  Enter the road details, select one engineer from {user.department_name}, and set an inspection deadline.
                </p>
              </div>
            </div>

            {submitError && (
              <div
                className="form-alert is-error"
                role="alert"
                data-testid="schedule-inspection-banner"
              >
                <AdminUiIcon name="alert" size={18} />
                <span>{submitError}</span>
              </div>
            )}

            <form className="srams-asgn-form-grid" onSubmit={handleScheduleSubmit} noValidate>
              <div className="form-field">
                <label htmlFor="asgn-road-id">
                  Parent Road ID <span className="req-star">*</span>
                </label>
                <div className="srams-asgn-lookup-row">
                  <SearchableSelect
                    id="asgn-road-id"
                    triggerRef={roadIdInputRef}
                    triggerTestId="schedule-road-id-input"
                    value={form.roadId}
                    selectedLabel={
                      locationSelection?.road_id
                        ? locationSelection.road_code
                          ? `${locationSelection.road_name || 'Selected road'} (${locationSelection.road_code}) · ${locationSelection.road_id}`
                          : locationSelection.road_id
                        : ''
                    }
                    options={assignedRoadOptions}
                    placeholder="Select previously assigned road or pick on map"
                    loadingText="Loading assigned roads..."
                    emptyText={
                      assignedRoadsError
                        ? 'Unable to load assigned roads.'
                        : 'No previously assigned roads available.'
                    }
                    noResultsText="No matching assigned roads found."
                    isLoading={loadingAssignedRoads}
                    hasError={Boolean(formErrors.roadId)}
                    enableSearchThreshold={1}
                    searchPlaceholder="Search by Road Name, Road Code, or Parent Road ID..."
                    renderOption={(option) => {
                      const r = option.road;
                      return (
                        <div className="srams-assigned-road-option">
                          <div className="srams-assigned-road-primary">
                            <span className="srams-assigned-road-name">{r.road_name}</span>
                            {r.road_code && (
                              <span className="srams-assigned-road-code">{r.road_code}</span>
                            )}
                          </div>
                          <div className="srams-assigned-road-secondary">
                            <span>Parent Road ID: {r.road_id}</span>
                            {r.road_type && <span> · {r.road_type}</span>}
                            {r.segment_count > 1 && <span> · {r.segment_count} segments</span>}
                          </div>
                        </div>
                      );
                    }}
                    onSelect={handleSelectAssignedRoad}
                  />
                  <button
                    type="button"
                    className="btn btn-teal btn-sm srams-asgn-map-btn"
                    onClick={() => setShowLocationPicker(true)}
                    aria-label="Choose inspection location on map"
                    title="Choose inspection location on map"
                    data-testid="pick-inspection-location-btn"
                  >
                    <AdminUiIcon name="map" size={16} /> {locationSelection ? 'Change Pin' : 'Pick on Map'}
                  </button>
                  {locationSelection && (
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      onClick={handleClearLocation}
                      data-testid="clear-inspection-location-btn"
                    >
                      Clear
                    </button>
                  )}
                </div>
                {assignedRoadsError && (
                  <span className="srams-asgn-lookup-hint">{assignedRoadsError} You can still pick a road on the map.</span>
                )}
                {formErrors.roadId && <span className="field-error">{formErrors.roadId}</span>}
              </div>

              <div className="form-field">
                <label htmlFor="asgn-road-name">
                  Road Name <span className="req-star">*</span>
                </label>
                <input
                  id="asgn-road-name"
                  type="text"
                  value={form.roadName}
                  readOnly
                  placeholder="Populated from selected or matched SRAMS road"
                  maxLength={150}
                  aria-invalid={Boolean(formErrors.roadName)}
                  data-testid="schedule-road-name-input"
                />
                {formErrors.roadName && <span className="field-error">{formErrors.roadName}</span>}
              </div>

              {selectedAssignedRoad?.segments?.length > 1 && (
                <div className="form-field srams-asgn-span-2">
                  <label htmlFor="asgn-road-segment-select">
                    Road Segment ({selectedAssignedRoad.segments.length} segments on this road)
                  </label>
                  <select
                    id="asgn-road-segment-select"
                    value={locationSelection?.road_segment_id || ''}
                    onChange={(e) => handleSelectAssignedSegment(e.target.value)}
                    data-testid="schedule-road-segment-select"
                  >
                    {selectedAssignedRoad.segments.map((seg, idx) => (
                      <option key={seg.segment_id} value={seg.segment_id}>
                        {`Segment ${idx + 1}: ${seg.segment_id}`}
                        {seg.segment_length_m ? ` (${seg.segment_length_m} m)` : ''}
                        {seg.previously_assigned ? ' — Previously assigned' : ''}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="form-field srams-asgn-span-2">
                <label htmlFor="asgn-location">
                  Location <span className="req-star">*</span>
                </label>
                <input
                  id="asgn-location"
                  type="text"
                  value={form.location}
                  readOnly
                  placeholder="Select an existing road above or click 'Pick on Map' to drop a pin"
                  maxLength={255}
                  aria-invalid={Boolean(formErrors.location)}
                  data-testid="schedule-location-input"
                />
                {locationSelection && (
                  <div className="srams-asgn-road-details" data-testid="selected-road-details">
                    <span className="srams-asgn-lookup-hint" data-testid="road-lookup-feedback">
                      <strong>Segment:</strong> {locationSelection.road_segment_id}
                      {' · '}
                      <strong>Road Type:</strong> {locationSelection.road_type || form.roadType || '—'}
                      {locationSelection.road_code ? (
                        <>
                          {' · '}
                          <strong>Code:</strong> {locationSelection.road_code}
                        </>
                      ) : null}
                      {' · '}
                      <strong>Coordinates:</strong> {Number(locationSelection.latitude).toFixed(6)},{' '}
                      {Number(locationSelection.longitude).toFixed(6)}
                      {locationSelection.admin_region_name ? (
                        <>
                          {' · '}
                          <strong>Jurisdiction:</strong> {locationSelection.admin_region_name}
                        </>
                      ) : null}
                      {locationSelection.match_distance_m != null &&
                      locationSelection.location_source === 'map_pin'
                        ? ` · ${locationSelection.match_distance_m} m`
                        : ''}
                    </span>
                  </div>
                )}
                {formErrors.location && <span className="field-error">{formErrors.location}</span>}
              </div>

              <div className="form-field">
                <label htmlFor="asgn-engineer-select">
                  Engineer Assigned <span className="req-star">*</span>
                </label>
                <SearchableSelect
                  id="asgn-engineer-select"
                  triggerTestId="schedule-engineer-select"
                  value={form.assignedEngineerId}
                  options={engineerOptions}
                  placeholder="Select department Civil Engineer"
                  loadingText="Loading engineers..."
                  emptyText="No active Civil Engineers registered in this department."
                  isLoading={loadingEngineers}
                  hasError={Boolean(formErrors.assignedEngineerId)}
                  enableSearchThreshold={1}
                  searchPlaceholder="Search engineer by name or ID..."
                  placement="top"
                  usePortal
                  popoverClassName="srams-asgn-popover"
                  onSelect={(opt) => handleFieldChange('assignedEngineerId', opt.code)}
                />
                {formErrors.assignedEngineerId && (
                  <span className="field-error">{formErrors.assignedEngineerId}</span>
                )}
              </div>

              <div className="form-field">
                <label htmlFor="asgn-deadline">
                  Inspection Deadline <span className="req-star">*</span>
                </label>
                <input
                  id="asgn-deadline"
                  type="datetime-local"
                  value={form.deadline}
                  min={getCurrentLocalDateTimeInput()}
                  onChange={(e) => handleFieldChange('deadline', e.target.value)}
                  aria-invalid={Boolean(formErrors.deadline)}
                  data-testid="schedule-deadline-input"
                />
                {formErrors.deadline && <span className="field-error">{formErrors.deadline}</span>}
              </div>

              <div className="srams-asgn-form-footer srams-asgn-span-2">
                <button
                  type="button"
                  className="btn btn-outline srams-asgn-cancel-btn"
                  onClick={() => navigate('/admin/inspections')}
                  disabled={isScheduling}
                  data-testid="cancel-schedule-inspection-btn"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-teal srams-asgn-submit-btn"
                  disabled={isScheduling}
                  data-testid="schedule-inspection-submit-btn"
                >
                  <AdminUiIcon name="plus" size={16} />
                  <span>{isScheduling ? 'Scheduling Inspection...' : 'Schedule Inspection'}</span>
                </button>
              </div>
            </form>
          </section>
        </main>
      </div>
      <InspectionLocationPicker
        open={showLocationPicker}
        useDashboardMapConfig
        initialSelection={locationSelection}
        onClose={() => setShowLocationPicker(false)}
        onConfirm={(selected) => {
          setSelectedAssignedRoad(null);
          setLocationSelection({
            ...selected,
            location_source: selected.location_source || 'map_pin',
          });
          setForm((prev) => ({
            ...prev,
            roadId: selected.road_id || '',
            roadName: selected.road_name || '',
            roadType: selected.road_type || '',
            location: selected.location || '',
          }));
          setFormErrors((prev) => {
            const next = { ...prev };
            delete next.roadId;
            delete next.roadName;
            delete next.location;
            return next;
          });
          setShowLocationPicker(false);
        }}
      />
    </div>
  );
}
