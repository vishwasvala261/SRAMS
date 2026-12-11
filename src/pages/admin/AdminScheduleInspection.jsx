import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useRouter } from '../../router.jsx';
import DashboardSidebar from '../../components/admin/dashboard/DashboardSidebar.jsx';
import DashboardHeader from '../../components/admin/dashboard/DashboardHeader.jsx';
import SearchableSelect from '../../components/admin/SearchableSelect.jsx';
import { AdminUiIcon } from '../../components/Icons.jsx';
import InspectionLocationPicker from '../../components/inspections/InspectionLocationPicker.jsx';
import { fetchDepartmentEngineers } from '../../services/engineerService.js';
import { createAdminAssignment, lookupRoadById } from '../../services/assignmentService.js';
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

  const [form, setForm] = useState(INITIAL_SCHEDULE_FORM);
  const [locationSelection, setLocationSelection] = useState(null);
  const [showLocationPicker, setShowLocationPicker] = useState(false);
  const [formErrors, setFormErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [isScheduling, setIsScheduling] = useState(false);
  const [lookupState, setLookupState] = useState({
    loading: false,
    message: '',
    source: ''
  });

  const engineerOptions = useMemo(
    () =>
      engineers.map((eng) => ({
        code: eng.engineer_id,
        name: `${eng.full_name} (${eng.engineer_id})`
      })),
    [engineers]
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

  useEffect(() => {
    if (user?.department_id) {
      loadEngineers();
    }
  }, [user?.department_id, loadEngineers]);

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

  const handleRoadLookup = async () => {
    const cleanRoadId = form.roadId.trim();
    if (!cleanRoadId) {
      setLookupState({
        loading: false,
        message: 'Enter a Road ID first to check location information.',
        source: 'manual'
      });
      return;
    }
    setLookupState({ loading: true, message: '', source: '' });
    const res = await lookupRoadById(cleanRoadId);
    setLookupState({
      loading: false,
      message: res.message || '',
      source: res.source || 'manual'
    });
    if (res.found && res.location && !form.location.trim()) {
      setForm((prev) => ({ ...prev, location: res.location }));
    }
  };

  const validateScheduleForm = () => {
    const errs = {};
    const manualPin = locationSelection?.location_match_status === 'unmatched' && locationSelection?.manual_pin_confirmed === true;
    const roadId = form.roadId.trim();
    if (!roadId && !manualPin) {
      errs.roadId = 'Road ID is required.';
    } else if (roadId && !/^[A-Za-z0-9][A-Za-z0-9\-_/\s]{0,63}$/.test(roadId)) {
      errs.roadId = 'Enter a valid alphanumeric Road ID.';
    }

    const roadName = form.roadName.trim();
    if (!roadName && !manualPin) {
      errs.roadName = 'Road Name is required.';
    } else if (roadName && (roadName.length < 2 || roadName.length > 150)) {
      errs.roadName = 'Road Name must be between 2 and 150 characters.';
    }

    const location = form.location.trim();
    if (!location) {
      errs.location = 'Location is required.';
    } else if (location.length < 3 || location.length > 255) {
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
        road_id: locationSelection?.location_match_status === 'unmatched' ? null : form.roadId.trim(),
        road_name: locationSelection?.location_match_status === 'unmatched' ? 'Unmatched manual pin' : form.roadName.trim(),
        location: locationSelection?.location_match_status === 'unmatched'
          ? `Manual pin ${locationSelection.latitude.toFixed(6)}, ${locationSelection.longitude.toFixed(6)}`
          : form.location.trim(),
        ...(locationSelection || {}),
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
                  Road ID <span className="req-star">*</span>
                </label>
                <div className="srams-asgn-lookup-row">
                  <input
                    ref={roadIdInputRef}
                    id="asgn-road-id"
                    type="text"
                    value={form.roadId}
                    onChange={(e) => handleFieldChange('roadId', e.target.value)}
                    placeholder="e.g. MH-PUN-RD-104"
                    maxLength={64}
                    aria-invalid={Boolean(formErrors.roadId)}
                    data-testid="schedule-road-id-input"
                  />
                  <button
                    type="button"
                    className="btn btn-outline btn-sm srams-asgn-lookup-btn"
                    onClick={handleRoadLookup}
                    disabled={lookupState.loading}
                    data-testid="road-lookup-btn"
                  >
                    {lookupState.loading ? 'Checking...' : 'Lookup Location'}
                  </button>
                  <button type="button" className="btn btn-teal btn-sm srams-asgn-map-btn" onClick={() => setShowLocationPicker(true)} aria-label="Choose inspection location on map" title="Choose inspection location on map" data-testid="pick-inspection-location-btn">
                    <AdminUiIcon name="map" size={16} /> Map
                  </button>
                </div>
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
                  onChange={(e) => handleFieldChange('roadName', e.target.value)}
                  placeholder="Enter official or local road name"
                  maxLength={150}
                  aria-invalid={Boolean(formErrors.roadName)}
                  data-testid="schedule-road-name-input"
                />
                {formErrors.roadName && <span className="field-error">{formErrors.roadName}</span>}
              </div>

              <div className="form-field srams-asgn-span-2">
                <label htmlFor="asgn-location">
                  Location <span className="req-star">*</span>
                </label>
                <input
                  id="asgn-location"
                  type="text"
                  value={form.location}
                  onChange={(e) => handleFieldChange('location', e.target.value)}
                  placeholder="Enter road stretch, ward, junction, or landmark location"
                  maxLength={255}
                  aria-invalid={Boolean(formErrors.location)}
                  data-testid="schedule-location-input"
                />
                {locationSelection && <span className="srams-asgn-lookup-hint">{locationSelection.location_match_status === 'unmatched' ? 'Manual pin — no verified road match' : `Matched road ${locationSelection.road_id}`} · {locationSelection.latitude.toFixed(6)}, {locationSelection.longitude.toFixed(6)}</span>}
                {lookupState.message && (
                  <span className="srams-asgn-lookup-hint" data-testid="road-lookup-feedback">
                    {lookupState.message}
                  </span>
                )}
                {formErrors.location && <span className="field-error">{formErrors.location}</span>}
              </div>

              <div className="form-field">
                <label htmlFor="asgn-engineer-select">
                  Engineer Assigned <span className="req-star">*</span>
                </label>
                <SearchableSelect
                  id="asgn-engineer-select"
                  value={form.assignedEngineerId}
                  options={engineerOptions}
                  placeholder="Select department Civil Engineer"
                  loadingText="Loading engineers..."
                  emptyText="No active Civil Engineers registered in this department."
                  isLoading={loadingEngineers}
                  hasError={Boolean(formErrors.assignedEngineerId)}
                  enableSearchThreshold={1}
                  searchPlaceholder="Search engineer by name or ID..."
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
        initialSelection={locationSelection}
        onClose={() => setShowLocationPicker(false)}
        onConfirm={(selected) => {
          setLocationSelection(selected);
          setForm((prev) => ({
            ...prev,
            roadId: selected.road_id || '',
            roadName: selected.road_id ? (selected.road_name || '') : 'Unmatched manual pin',
            location: selected.location,
          }));
          setShowLocationPicker(false);
        }}
      />
    </div>
  );
}
