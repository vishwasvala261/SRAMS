import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AdminUiIcon } from '../../components/Icons.jsx';
import EngineerPortalShell from '../../components/engineer/portal/EngineerPortalShell.jsx';
import InspectionPhotoUploader from '../../components/engineer/inspections/InspectionPhotoUploader.jsx';
import InspectionLocationPicker from '../../components/inspections/InspectionLocationPicker.jsx';
import InspectionReviewScreen from '../../components/engineer/inspections/InspectionReviewScreen.jsx';
import InspectionSubmissionSuccess from '../../components/engineer/inspections/InspectionSubmissionSuccess.jsx';
import InspectionWizardStepper from '../../components/engineer/inspections/InspectionWizardStepper.jsx';
import {
  DAMAGE_SEVERITY_OPTIONS,
  DAMAGE_TYPE_OPTIONS,
  MAINTENANCE_ACTION_OPTIONS,
  MIN_INSPECTION_PHOTOS,
  PRIORITY_OPTIONS,
  SAFETY_CONDITION_OPTIONS,
  SAFETY_HAZARD_OPTIONS,
  WIZARD_STEPS,
  createEmptyInspectionForm,
  mapInspectionRecordToForm,
  validateInspectionForm,
  validateInspectionStep
} from '../../components/engineer/inspections/inspectionOptions.js';
import {
  deleteInspectionPhoto,
  fetchEngineerInspection,
  fetchInspectionInitContext,
  replaceInspectionPhoto,
  saveInspectionDraft,
  submitInspection,
  uploadInspectionPhotos
} from '../../services/inspectionService.js';
import { checkRoadAssignmentWarning } from '../../services/assignmentService.js';
import { useRouter } from '../../router.jsx';
import { saveInspectionReturnPath } from '../../utils/inspectionNavigation.js';

function toggleCheckboxValue(currentList = [], value) {
  if (currentList.includes(value)) {
    return currentList.filter((item) => item !== value);
  }
  return [...currentList, value];
}

const STEP_INDEX_BY_FIELD = {
  road_id: 1,
  road_name: 1,
  road_location: 1,
  road_segment_id: 1,
  additional_location_details: 1,
  photographs: 2,
  is_damage_present: 3,
  damage_types: 3,
  other_damage_type: 3,
  damage_severity: 3,
  safety_condition: 4,
  safety_hazards: 4,
  other_safety_hazard: 4,
  safety_remarks: 4,
  proposed_maintenance_action: 5,
  other_maintenance_action: 5,
  proposed_maintenance_deadline: 5,
  recommended_priority: 6,
  priority_justification: 6
};

export default function NewInspection() {
  const { navigate } = useRouter();
  const cardTopRef = useRef(null);

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  const [stepIndex, setStepIndex] = useState(0);
  const [maxReachedIndex, setMaxReachedIndex] = useState(0);
  const [submittedRecord, setSubmittedRecord] = useState(null);

  const [initContext, setInitContext] = useState(null);
  const [assignmentContext, setAssignmentContext] = useState(null);
  const [activeRoadWarning, setActiveRoadWarning] = useState('');
  const [inspectionId, setInspectionId] = useState('');
  const [form, setForm] = useState(createEmptyInspectionForm);
  const [showLocationPicker, setShowLocationPicker] = useState(false);
  const [capturingActualLocation, setCapturingActualLocation] = useState(false);
  const [photos, setPhotos] = useState([]);

  const [fieldErrors, setFieldErrors] = useState({});
  const [banner, setBanner] = useState({ type: '', text: '' });
  const [savingDraft, setSavingDraft] = useState(false);
  const [uploadingPhotos, setUploadingPhotos] = useState(false);
  const [busyPhotoId, setBusyPhotoId] = useState('');
  const [showSubmitConfirm, setShowSubmitConfirm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const submittingRef = useRef(false);
  const [isDirty, setIsDirty] = useState(false);
  const [pendingNavTarget, setPendingNavTarget] = useState('');

  const currentStep = WIZARD_STEPS[stepIndex] || WIZARD_STEPS[0];
  const isSubmittedScreen = Boolean(submittedRecord);

  const captureActualLocation = () => {
    if (!navigator.geolocation) {
      setBanner({ type: 'error', text: 'This device does not provide GPS location.' });
      return;
    }
    setCapturingActualLocation(true);
    navigator.geolocation.getCurrentPosition(
      ({ coords, timestamp }) => {
        setForm((prev) => ({
          ...prev,
          actual_latitude: coords.latitude,
          actual_longitude: coords.longitude,
          actual_gps_accuracy_m: coords.accuracy,
          actual_location_captured_at: new Date(timestamp || Date.now()).toISOString(),
          actual_location_source: 'gps',
        }));
        setIsDirty(true);
        setBanner({ type: 'success', text: `Actual inspection GPS captured (±${Math.round(coords.accuracy)} m). This is stored separately from the assigned target.` });
        setCapturingActualLocation(false);
      },
      (error) => {
        setBanner({ type: 'error', text: error.message || 'Unable to capture GPS. Check device location permission and try again.' });
        setCapturingActualLocation(false);
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
    );
  };

  const completedFlags = useMemo(() => {
    const inspDate = initContext?.inspection_date;
    return [
      Boolean(initContext),
      Object.keys(validateInspectionStep('B', form, photos.length, inspDate)).length === 0,
      photos.length >= MIN_INSPECTION_PHOTOS,
      Object.keys(validateInspectionStep('D', form, photos.length, inspDate)).length === 0,
      Object.keys(validateInspectionStep('E', form, photos.length, inspDate)).length === 0,
      Object.keys(validateInspectionStep('F', form, photos.length, inspDate)).length === 0,
      Object.keys(validateInspectionStep('G', form, photos.length, inspDate)).length === 0,
      isSubmittedScreen
    ];
  }, [initContext, form, photos.length, isSubmittedScreen]);

  const scrollWizardToTop = () => {
    if (cardTopRef.current && typeof cardTopRef.current.scrollIntoView === 'function') {
      cardTopRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  const initializeFresh = async () => {
    setLoading(true);
    setLoadError('');
    setBanner({ type: '', text: '' });
    setFieldErrors({});
    setInspectionId('');
    setAssignmentContext(null);
    setActiveRoadWarning('');
    setForm(createEmptyInspectionForm());
    setPhotos([]);
    setSubmittedRecord(null);
    setStepIndex(0);
    setMaxReachedIndex(0);
    setIsDirty(false);

    try {
      const ctx = await fetchInspectionInitContext();
      setInitContext(ctx);
      setAssignmentContext(ctx?.assignment || null);
    } catch (err) {
      setLoadError(err?.message || 'Unable to start a new inspection right now.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    const params = new URLSearchParams(window.location.search);
    const draftId = (params.get('draft') || '').trim();
    const assignmentIdParam = (params.get('assignment') || '').trim();

    async function loadInitial() {
      setLoading(true);
      setLoadError('');
      try {
        if (draftId) {
          const existing = await fetchEngineerInspection(draftId);
          if (!active) return;
          const ctx = {
            inspection_date: existing.inspection_date,
            inspection_time: existing.inspection_time,
            initiated_at: existing.initiated_at,
            engineer_id: existing.engineer_id,
            engineer_name: existing.engineer_name,
            department_id: existing.department_id,
            department_name: existing.department_name
          };
          const mappedForm = mapInspectionRecordToForm(existing);
          const photoList = existing.photographs || [];

          setInitContext(ctx);
          setAssignmentContext(existing.assignment || null);
          if (existing.assignment) {
            mappedForm.road_id = existing.assignment.road_id;
            mappedForm.road_name = existing.assignment.road_name;
            mappedForm.road_location = existing.assignment.location;
          }
          setInspectionId(existing.inspection_id);
          setForm(mappedForm);
          setPhotos(photoList);
          setIsDirty(false);

          if (existing.status === 'SUBMITTED') {
            navigate(`/engineer/inspections/${encodeURIComponent(existing.inspection_id)}`, {
              replace: true
            });
            return;
          } else {
            // Compute how far the saved draft can reach without bypassing required validation
            let highestValidReach = 1;
            const stepOrder = ['B', 'C', 'D', 'E', 'F', 'G'];
            for (let i = 0; i < stepOrder.length; i += 1) {
              const stepId = stepOrder[i];
              const errs = validateInspectionStep(
                stepId,
                mappedForm,
                photoList.length,
                ctx.inspection_date
              );
              if (Object.keys(errs).length === 0) {
                highestValidReach = Math.min(7, i + 2);
              } else {
                break;
              }
            }
            setStepIndex(0);
            setMaxReachedIndex(highestValidReach);
          }
        } else {
          const ctx = await fetchInspectionInitContext(assignmentIdParam);
          if (!active) return;
          setInitContext(ctx);
          if (ctx?.assignment) {
            setAssignmentContext(ctx.assignment);
            setForm((prev) => ({
              ...prev,
              assignment_id: ctx.assignment.assignment_id,
              road_id: ctx.assignment.road_id || '',
              road_name: ctx.assignment.road_name || '',
              road_location: ctx.assignment.location || '',
              road_segment_id: ctx.assignment.road_segment_id || '',
              latitude: ctx.assignment.latitude ?? null,
              longitude: ctx.assignment.longitude ?? null,
              location_match_status: ctx.assignment.location_match_status || '',
              location_source: ctx.assignment.location_source || '',
              admin_region_id: ctx.assignment.admin_region_id || '',
              admin_region_name: ctx.assignment.admin_region_name || '',
              match_distance_m: ctx.assignment.match_distance_m ?? null
            }));
          } else {
            setAssignmentContext(null);
          }
          setStepIndex(0);
          setMaxReachedIndex(0);
        }
      } catch (err) {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load inspection form right now.');
      } finally {
        if (active) setLoading(false);
      }
    }

    loadInitial();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const handleBeforeUnload = (event) => {
      if (isDirty && !isSubmittedScreen) {
        event.preventDefault();
        event.returnValue = '';
      }
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => window.removeEventListener('beforeunload', handleBeforeUnload);
  }, [isDirty, isSubmittedScreen]);

  const handleRequestNavigate = (targetPath) => {
    if (isDirty && !isSubmittedScreen) {
      setPendingNavTarget(targetPath);
      return;
    }
    navigate(targetPath);
  };

  const updateField = (name, value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    setIsDirty(true);
    setFieldErrors((prev) => {
      if (!prev[name]) return prev;
      const next = { ...prev };
      delete next[name];
      return next;
    });
  };

  const handleDamagePresentChange = (present) => {
    setForm((prev) => ({
      ...prev,
      is_damage_present: present,
      damage_types: present ? prev.damage_types : [],
      damage_severity: present ? prev.damage_severity : '',
      other_damage_type: present ? prev.other_damage_type : ''
    }));
    setIsDirty(true);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.is_damage_present;
      if (!present) {
        delete next.damage_types;
        delete next.damage_severity;
        delete next.other_damage_type;
      }
      return next;
    });
  };

  const handleToggleDamageType = (type) => {
    setForm((prev) => {
      const updated = toggleCheckboxValue(prev.damage_types, type);
      return {
        ...prev,
        damage_types: updated,
        other_damage_type: updated.includes('Other') ? prev.other_damage_type : ''
      };
    });
    setIsDirty(true);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.damage_types;
      delete next.other_damage_type;
      return next;
    });
  };

  const handleSafetyConditionChange = (cond) => {
    setForm((prev) => ({
      ...prev,
      safety_condition: cond,
      safety_hazards: cond === 'Unsafe' ? prev.safety_hazards : [],
      other_safety_hazard: cond === 'Unsafe' ? prev.other_safety_hazard : ''
    }));
    setIsDirty(true);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.safety_condition;
      if (cond === 'Safe') {
        delete next.safety_hazards;
        delete next.other_safety_hazard;
        delete next.safety_remarks;
      }
      return next;
    });
  };

  const handleToggleSafetyHazard = (hazard) => {
    setForm((prev) => {
      const updated = toggleCheckboxValue(prev.safety_hazards, hazard);
      return {
        ...prev,
        safety_hazards: updated,
        other_safety_hazard: updated.includes('Other') ? prev.other_safety_hazard : ''
      };
    });
    setIsDirty(true);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.safety_hazards;
      delete next.other_safety_hazard;
      return next;
    });
  };

  const handleMaintenanceActionChange = (action) => {
    setForm((prev) => ({
      ...prev,
      proposed_maintenance_action: action,
      other_maintenance_action: action === 'Other (Specify)' ? prev.other_maintenance_action : '',
      proposed_maintenance_deadline:
        action === 'No Maintenance Required' ? '' : prev.proposed_maintenance_deadline
    }));
    setIsDirty(true);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.proposed_maintenance_action;
      if (action !== 'Other (Specify)') delete next.other_maintenance_action;
      if (action === 'No Maintenance Required') delete next.proposed_maintenance_deadline;
      return next;
    });
  };

  const buildDraftUrl = (inspId, asgnId) =>
    asgnId
      ? `/engineer/inspections/form?assignment=${encodeURIComponent(asgnId)}&draft=${encodeURIComponent(
          inspId
        )}`
      : `/engineer/inspections/form?draft=${encodeURIComponent(inspId)}`;

  const buildPayload = () => ({
    ...(inspectionId ? { inspection_id: inspectionId } : {}),
    ...(assignmentContext?.assignment_id ? { assignment_id: assignmentContext.assignment_id } : {}),
    ...form
  });

  const syncFromServerRecord = (record) => {
    setInspectionId(record.inspection_id);
    setPhotos(record.photographs || []);
    if (record.assignment) {
      setAssignmentContext(record.assignment);
    }
    if (typeof record.active_assignment_warning === 'string') {
      setActiveRoadWarning(record.active_assignment_warning);
    }
    setInitContext((prev) => ({
      ...(prev || {}),
      inspection_date: record.inspection_date,
      inspection_time: record.inspection_time,
      initiated_at: record.initiated_at,
      engineer_id: record.engineer_id,
      engineer_name: record.engineer_name,
      department_id: record.department_id,
      department_name: record.department_name
    }));
  };

  const ensureDraftCreated = async () => {
    if (inspectionId) return inspectionId;
    const saved = await saveInspectionDraft(buildPayload());
    syncFromServerRecord(saved);
    window.history.replaceState(
      {},
      '',
      buildDraftUrl(saved.inspection_id, saved.assignment_id || assignmentContext?.assignment_id)
    );
    return saved.inspection_id;
  };

  const handleSaveDraft = async () => {
    if (savingDraft || submitting || uploadingPhotos) return;
    setSavingDraft(true);
    setBanner({ type: '', text: '' });
    setFieldErrors({});
    try {
      const saved = await saveInspectionDraft(buildPayload());
      syncFromServerRecord(saved);
      setIsDirty(false);
      window.history.replaceState(
        {},
        '',
        buildDraftUrl(saved.inspection_id, saved.assignment_id || assignmentContext?.assignment_id)
      );
      setBanner({
        type: 'success',
        text: `Draft ${saved.inspection_id} saved. You can continue your inspection or resume it later from My Inspections.`
      });
    } catch (err) {
      if (err?.fieldErrors && Object.keys(err.fieldErrors).length > 0) {
        setFieldErrors(err.fieldErrors);
      }
      setBanner({
        type: 'error',
        text: err?.message || 'Unable to save draft right now. Please try again.'
      });
    } finally {
      setSavingDraft(false);
    }
  };

  const handleUploadPhotos = async (files) => {
    setUploadingPhotos(true);
    setBanner({ type: '', text: '' });
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.photographs;
      return next;
    });
    try {
      const activeDraftId = await ensureDraftCreated();
      const updated = await uploadInspectionPhotos(activeDraftId, files);
      syncFromServerRecord(updated);
      if ((updated.photographs?.length || 0) >= MIN_INSPECTION_PHOTOS) {
        setFieldErrors((prev) => {
          if (!prev.photographs) return prev;
          const next = { ...prev };
          delete next.photographs;
          return next;
        });
        setBanner((prev) => (prev.type === 'error' ? { type: '', text: '' } : prev));
      }
    } catch (err) {
      setFieldErrors((prev) => ({
        ...prev,
        photographs: err?.fieldErrors?.photographs || err?.message || 'Unable to upload photographs.'
      }));
    } finally {
      setUploadingPhotos(false);
    }
  };

  const handleReplacePhoto = async (photoId, file) => {
    if (!inspectionId) return;
    setBusyPhotoId(photoId);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.photographs;
      return next;
    });
    try {
      const updated = await replaceInspectionPhoto(inspectionId, photoId, file);
      syncFromServerRecord(updated);
    } catch (err) {
      setFieldErrors((prev) => ({
        ...prev,
        photographs: err?.fieldErrors?.photographs || err?.message || 'Unable to replace photograph.'
      }));
    } finally {
      setBusyPhotoId('');
    }
  };

  const handleDeletePhoto = async (photoId) => {
    if (!inspectionId) return;
    setBusyPhotoId(photoId);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.photographs;
      return next;
    });
    try {
      const updated = await deleteInspectionPhoto(inspectionId, photoId);
      syncFromServerRecord(updated);
    } catch (err) {
      setFieldErrors((prev) => ({
        ...prev,
        photographs: err?.fieldErrors?.photographs || err?.message || 'Unable to remove photograph.'
      }));
    } finally {
      setBusyPhotoId('');
    }
  };

  const handleNextStep = () => {
    if (uploadingPhotos) return;
    const stepErrors = validateInspectionStep(
      currentStep.id,
      form,
      photos.length,
      initContext?.inspection_date
    );
    if (Object.keys(stepErrors).length > 0) {
      setFieldErrors((prev) => ({ ...prev, ...stepErrors }));
      setBanner({
        type: 'error',
        text:
          stepErrors.photographs ||
          'Please complete the required fields in this section before continuing.'
      });
      return;
    }

    setBanner({ type: '', text: '' });
    setFieldErrors({});
    const nextIdx = Math.min(WIZARD_STEPS.length - 1, stepIndex + 1);
    setStepIndex(nextIdx);
    setMaxReachedIndex((prev) => Math.max(prev, nextIdx));
    scrollWizardToTop();
  };

  const handleBackStep = () => {
    if (stepIndex === 0) return;
    setBanner({ type: '', text: '' });
    setFieldErrors({});
    setStepIndex((prev) => Math.max(0, prev - 1));
    scrollWizardToTop();
  };

  const handleJumpToStep = (targetIndex) => {
    if (targetIndex === stepIndex || uploadingPhotos) return;
    // Moving backwards is always allowed; moving forwards requires intermediate required steps to validate
    if (targetIndex < stepIndex) {
      setBanner({ type: '', text: '' });
      setFieldErrors({});
      setStepIndex(targetIndex);
      scrollWizardToTop();
      return;
    }

    // Validate steps from current up to targetIndex - 1
    for (let idx = stepIndex; idx < targetIndex; idx += 1) {
      const stepId = WIZARD_STEPS[idx].id;
      const errs = validateInspectionStep(
        stepId,
        form,
        photos.length,
        initContext?.inspection_date
      );
      if (Object.keys(errs).length > 0) {
        setStepIndex(idx);
        setFieldErrors(errs);
        setBanner({
          type: 'error',
          text: `Please complete Section ${stepId} before moving ahead.`
        });
        scrollWizardToTop();
        return;
      }
    }

    setBanner({ type: '', text: '' });
    setFieldErrors({});
    setStepIndex(targetIndex);
    setMaxReachedIndex((prev) => Math.max(prev, targetIndex));
    scrollWizardToTop();
  };

  const handleOpenSubmitConfirmation = () => {
    if (submitting || savingDraft || uploadingPhotos) return;
    setBanner({ type: '', text: '' });

    const allErrors = validateInspectionForm(form, photos.length, initContext?.inspection_date);
    if (Object.keys(allErrors).length > 0) {
      setFieldErrors(allErrors);
      const firstErrorKey = Object.keys(allErrors)[0];
      const targetStep = STEP_INDEX_BY_FIELD[firstErrorKey];
      if (typeof targetStep === 'number') {
        setStepIndex(targetStep);
      }
      setBanner({
        type: 'error',
        text:
          allErrors.photographs && Object.keys(allErrors).length === 1
            ? allErrors.photographs
            : 'Please resolve all highlighted requirements before submitting the inspection.'
      });
      scrollWizardToTop();
      return;
    }

    setShowSubmitConfirm(true);
  };

  const handleConfirmSubmit = async () => {
    if (submittingRef.current || submitting) return;
    submittingRef.current = true;
    setSubmitting(true);
    setBanner({ type: '', text: '' });
    try {
      const activeDraftId = await ensureDraftCreated();
      const submitted = await submitInspection(activeDraftId, {
        ...form,
        ...(assignmentContext?.assignment_id
          ? { assignment_id: assignmentContext.assignment_id }
          : {})
      });
      syncFromServerRecord(submitted);
      setSubmittedRecord(submitted);
      setShowSubmitConfirm(false);
      setIsDirty(false);
      window.history.replaceState({}, '', '/engineer/inspections/form');
    } catch (err) {
      setShowSubmitConfirm(false);
      if (err?.fieldErrors && Object.keys(err.fieldErrors).length > 0) {
        setFieldErrors(err.fieldErrors);
        const firstKey = Object.keys(err.fieldErrors)[0];
        const target = STEP_INDEX_BY_FIELD[firstKey];
        if (typeof target === 'number') {
          setStepIndex(target);
        }
      }
      setBanner({
        type: 'error',
        text: err?.message || 'Unable to submit the inspection right now. Please try again.'
      });
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  };

  const previousRoute = assignmentContext
    ? '/engineer/inspections/scheduled'
    : '/engineer/inspections/new';
  const previousLabel = assignmentContext
    ? 'Back to Scheduled Inspections'
    : 'Back to New Inspection';

  return (
    <EngineerPortalShell
      activeItemId="new-inspection"
      title={assignmentContext ? 'Scheduled Road Inspection' : 'Independent Road Inspection'}
      subtitle={
        assignmentContext
          ? `Assigned road assessment (${assignmentContext.assignment_id}) — road details prefilled from assignment.`
          : 'Step-by-step road condition assessment, photographic documentation, and maintenance recommendation.'
      }
      onRequestNavigate={handleRequestNavigate}
    >
      <div className="srams-wiz-container" ref={cardTopRef} data-testid="new-inspection-page">
        {/* Top Header Bar */}
        <div className="srams-wiz-page-header">
          <div className="srams-wiz-header-left">
            <button
              type="button"
              className="srams-insp-back-link"
              onClick={() => handleRequestNavigate(previousRoute)}
              data-testid="back-to-portal-btn"
            >
              <AdminUiIcon name="arrow-left" size={15} />
              <span>{previousLabel}</span>
            </button>
            <div className="srams-wiz-title-group">
              <h2>New Inspection</h2>
              <p>
                {assignmentContext
                  ? `Scheduled Assignment Mode (${assignmentContext.assignment_id})`
                  : 'Independent Inspection Mode — complete each section sequentially and review before submission.'}
              </p>
            </div>
          </div>

          {!isSubmittedScreen && !loading && !loadError && (
            <div className="srams-wiz-header-actions">
              {inspectionId && (
                <span className="srams-insp-draft-chip" data-testid="active-draft-id-chip">
                  Draft: <strong>{inspectionId}</strong>
                </span>
              )}
              <button
                type="button"
                className="srams-insp-btn-secondary srams-wiz-header-save-btn"
                disabled={savingDraft || submitting || uploadingPhotos}
                onClick={handleSaveDraft}
                data-testid="header-save-draft-btn"
              >
                {savingDraft ? 'Saving...' : 'Save Draft'}
              </button>
            </div>
          )}
        </div>

        {loading ? (
          <div className="portal-card srams-insp-state-card" data-testid="new-inspection-loading">
            <p>Preparing your inspection workspace...</p>
          </div>
        ) : loadError ? (
          <div className="portal-card srams-insp-state-card" role="alert">
            <h3>Unable to Open New Inspection</h3>
            <p>{loadError}</p>
            <button
              type="button"
              className="srams-insp-btn-secondary"
              onClick={() => navigate('/engineer/dashboard')}
            >
              Return to Dashboard
            </button>
          </div>
        ) : isSubmittedScreen ? (
          <>
            <InspectionReviewScreen
              initContext={initContext}
              inspectionId={submittedRecord.inspection_id}
              form={form}
              photos={photos}
            />
            <InspectionSubmissionSuccess
              inspection={submittedRecord}
              onViewInspection={() => {
                saveInspectionReturnPath('engineer', '/engineer/inspections?tab=SUBMITTED');
                navigate(
                  `/engineer/inspections/${encodeURIComponent(submittedRecord.inspection_id)}`
                );
              }}
              onViewMyInspections={() => navigate('/engineer/inspections?tab=SUBMITTED')}
              onReturnPortal={() => navigate('/engineer/dashboard')}
              onStartNewInspection={() => {
                navigate('/engineer/inspections/new');
              }}
            />
          </>
        ) : (
          <>
            <InspectionWizardStepper
              currentStepIndex={stepIndex}
              maxReachedIndex={maxReachedIndex}
              completedFlags={completedFlags}
              onSelectStep={handleJumpToStep}
            />

            {banner.text && (
              <div
                className={`form-alert ${banner.type === 'success' ? 'is-success' : 'is-error'}`}
                role={banner.type === 'error' ? 'alert' : 'status'}
                data-testid="inspection-form-banner"
              >
                <AdminUiIcon name={banner.type === 'success' ? 'check' : 'alert'} size={18} />
                <span>{banner.text}</span>
              </div>
            )}

            {assignmentContext && (
              <div
                className="srams-asgn-wizard-banner"
                data-testid="scheduled-assignment-banner"
              >
                <div className="srams-asgn-wizard-banner-main">
                  <span className="srams-asgn-status-pill is-pending">
                    Scheduled Assignment: {assignmentContext.assignment_id}
                  </span>
                  <strong>
                    {assignmentContext.road_id
                      ? `${assignmentContext.road_id} — ${assignmentContext.road_name}`
                      : `Manual pin — ${assignmentContext.location_match_status || 'unmatched'}`}
                  </strong>
                  <span>{assignmentContext.location}</span>
                </div>
                <div className="srams-asgn-wizard-deadline">
                  <span>Scheduled Inspection Deadline</span>
                  <strong>{assignmentContext.deadline_display}</strong>
                </div>
              </div>
            )}

            {/* Single Focused Section Card */}
            <section
              key={currentStep.id}
              className="portal-card srams-wiz-card"
              aria-labelledby="wizard-step-heading"
              data-testid={`wizard-card-section-${currentStep.id.toLowerCase()}`}
            >
              <header className="srams-wiz-card-header">
                <div className="srams-wiz-card-title-row">
                  <div className="srams-wiz-card-icon" aria-hidden="true">
                    <AdminUiIcon name={currentStep.icon} size={20} />
                  </div>
                  <div>
                    <div className="srams-wiz-card-kicker">
                      Section {currentStep.id} &bull; Step {currentStep.number} of{' '}
                      {WIZARD_STEPS.length}
                    </div>
                    <h3 id="wizard-step-heading">{currentStep.title}</h3>
                    <p className="srams-wiz-card-subtitle">{currentStep.subtitle}</p>
                  </div>
                </div>
              </header>

              <div className="srams-wiz-card-body">
                {/* SECTION A: Inspection Information (Read-only Info Card) */}
                {currentStep.id === 'A' && (
                  <div className="srams-wiz-info-dossier" data-testid="inspection-section-a">
                    <div className="srams-wiz-dossier-banner">
                      <span className="srams-wiz-verified-pill">
                        <AdminUiIcon name="lock" size={14} />
                        <span>Auto-Populated System Record</span>
                      </span>
                      <p>
                        Inspection date, time, and department credentials are automatically anchored
                        to your authenticated engineer session.
                      </p>
                    </div>

                    <div className="srams-insp-readonly-grid">
                      <div className="srams-insp-readonly-field">
                        <span>
                          <AdminUiIcon name="calendar" size={13} /> Inspection Date
                        </span>
                        <strong data-testid="insp-info-date">
                          {initContext?.inspection_date || '—'}
                        </strong>
                      </div>
                      <div className="srams-insp-readonly-field">
                        <span>
                          <AdminUiIcon name="clock" size={13} /> Inspection Time
                        </span>
                        <strong data-testid="insp-info-time">
                          {initContext?.inspection_time || '—'}
                        </strong>
                      </div>
                      <div className="srams-insp-readonly-field">
                        <span>
                          <AdminUiIcon name="user" size={13} /> Engineer Name
                        </span>
                        <strong data-testid="insp-info-eng-name">
                          {initContext?.engineer_name || '—'}
                        </strong>
                      </div>
                      <div className="srams-insp-readonly-field">
                        <span>
                          <AdminUiIcon name="clipboard" size={13} /> Engineer ID
                        </span>
                        <strong
                          className="srams-wiz-mono"
                          data-testid="insp-info-eng-id"
                        >
                          {initContext?.engineer_id || '—'}
                        </strong>
                      </div>
                      <div className="srams-insp-readonly-field srams-insp-span-2">
                        <span>
                          <AdminUiIcon name="department" size={13} /> Assigned Department
                        </span>
                        <strong data-testid="insp-info-dept">
                          {initContext?.department_name || '—'}
                        </strong>
                      </div>
                    </div>
                  </div>
                )}

                {/* SECTION B: Road Information */}
                {currentStep.id === 'B' && (
                  <div className="srams-insp-grid-2" data-testid="inspection-section-b">
                    {assignmentContext && (
                      <div className="srams-wiz-priority-notice srams-insp-span-2">
                        <AdminUiIcon name="lock" size={16} />
                        <span>
                          Road details are prefilled from assignment{' '}
                          <strong>{assignmentContext.assignment_id}</strong>. To adjust scheduled
                          road details, update the assignment from My Inspections.
                        </span>
                      </div>
                    )}

                    {!assignmentContext && activeRoadWarning && (
                      <div
                        className="form-alert srams-asgn-warning-alert srams-insp-span-2"
                        role="status"
                        data-testid="active-road-warning"
                      >
                        <AdminUiIcon name="alert" size={18} />
                        <span>{activeRoadWarning}</span>
                      </div>
                    )}

                    <div className="srams-insp-span-2 srams-inspection-map-location">
                      {assignmentContext ? (
                        <button type="button" className="btn btn-outline btn-sm" disabled={!form.road_segment_id} onClick={() => setShowLocationPicker(true)}>
                          Open Assigned Location on Map
                        </button>
                      ) : (
                        <button type="button" className="btn btn-teal btn-sm" onClick={() => setShowLocationPicker(true)}>
                          Select Location on Map
                        </button>
                      )}
                      {form.latitude != null && <span>{form.location_match_status === 'unmatched' ? 'Assigned target: manual pin — no verified road match' : `Assigned target: ${form.road_segment_id || 'road location'}`} · {form.latitude.toFixed(6)}, {form.longitude?.toFixed?.(6)} · {form.admin_region_name || 'Region unavailable'}</span>}
                      <div className="srams-actual-location-capture">
                        <strong>Actual inspection location</strong>
                        <span>{form.actual_latitude != null ? `${form.actual_latitude.toFixed(6)}, ${form.actual_longitude.toFixed(6)} · accuracy ±${Math.round(form.actual_gps_accuracy_m || 0)} m` : 'Not captured'}</span>
                        <button type="button" className="btn btn-outline btn-sm" onClick={captureActualLocation} disabled={capturingActualLocation || Boolean(assignmentContext?.status === 'SUBMITTED')}>
                          {capturingActualLocation ? 'Capturing GPS…' : 'Capture Actual GPS'}
                        </button>
                        <small>Saved separately from the assigned target; low-accuracy readings are flagged for review.</small>
                      </div>
                    </div>

                    <div className="form-field">
                      <label htmlFor="insp-road-id">
                        Road ID {form.location_match_status !== 'unmatched' && <span className="req-star">*</span>}
                      </label>
                      <input
                        id="insp-road-id"
                        type="text"
                        value={form.road_id}
                        disabled={Boolean(assignmentContext)}
                        onChange={(e) => {
                          updateField('road_id', e.target.value);
                          setActiveRoadWarning('');
                        }}
                        onBlur={async () => {
                          if (!assignmentContext && form.road_id.trim()) {
                            const check = await checkRoadAssignmentWarning(form.road_id);
                            setActiveRoadWarning(check.warning || '');
                          }
                        }}
                        placeholder="e.g. MH-PUN-RD-104"
                        maxLength={64}
                        aria-invalid={Boolean(fieldErrors.road_id)}
                        data-testid="insp-road-id"
                      />
                      {fieldErrors.road_id && (
                        <span className="field-error">{fieldErrors.road_id}</span>
                      )}
                    </div>

                    <div className="form-field">
                      <label htmlFor="insp-road-name">Road Name (Optional)</label>
                      <input
                        id="insp-road-name"
                        type="text"
                        value={form.road_name}
                        disabled={Boolean(assignmentContext)}
                        onChange={(e) => updateField('road_name', e.target.value)}
                        placeholder="Enter road or stretch name if known"
                        maxLength={150}
                        aria-invalid={Boolean(fieldErrors.road_name)}
                        data-testid="insp-road-name"
                      />
                      {fieldErrors.road_name && (
                        <span className="field-error">{fieldErrors.road_name}</span>
                      )}
                    </div>

                    <div className="form-field srams-insp-span-2">
                      <label htmlFor="insp-road-location">
                        Road Location <span className="req-star">*</span>
                      </label>
                      <input
                        id="insp-road-location"
                        type="text"
                        value={form.road_location}
                        disabled={Boolean(assignmentContext)}
                        onChange={(e) => updateField('road_location', e.target.value)}
                        placeholder="Enter ward, street intersection, kilometer marker, or stretch location"
                        maxLength={255}
                        aria-invalid={Boolean(fieldErrors.road_location)}
                        data-testid="insp-road-location"
                      />
                      {fieldErrors.road_location && (
                        <span className="field-error">{fieldErrors.road_location}</span>
                      )}
                    </div>

                    <div className="form-field srams-insp-span-2">
                      <label htmlFor="insp-additional-location">
                        Additional Location Details (Optional)
                      </label>
                      <textarea
                        id="insp-additional-location"
                        rows={3}
                        value={form.additional_location_details}
                        onChange={(e) => updateField('additional_location_details', e.target.value)}
                        placeholder="Nearest landmark, carriageway side, bridge/culvert approach, or segment boundary"
                        maxLength={500}
                        data-testid="insp-additional-location"
                      />
                    </div>
                  </div>
                )}

                {/* SECTION C: Photographic Evidence */}
                {currentStep.id === 'C' && (
                  <InspectionPhotoUploader
                    photos={photos}
                    uploading={uploadingPhotos}
                    busyPhotoId={busyPhotoId}
                    disabled={savingDraft || submitting}
                    error={fieldErrors.photographs || ''}
                    onUploadFiles={handleUploadPhotos}
                    onReplacePhoto={handleReplacePhoto}
                    onDeletePhoto={handleDeletePhoto}
                  />
                )}

                {/* SECTION D: Damage Assessment */}
                {currentStep.id === 'D' && (
                  <div className="srams-wiz-section-stack" data-testid="inspection-section-d">
                    <div className="srams-insp-subblock">
                      <span className="srams-insp-label">
                        Is Damage Present? <span className="req-star">*</span>
                      </span>
                      <div
                        className="srams-wiz-binary-grid"
                        role="radiogroup"
                        aria-label="Is Damage Present"
                      >
                        {[
                          {
                            label: 'Yes — Damage Observed',
                            sub: 'Potholes, cracks, rutting, or surface wear present',
                            value: true,
                            testId: 'damage-present-yes'
                          },
                          {
                            label: 'No — Intact Surface',
                            sub: 'No visible structural or pavement distress observed',
                            value: false,
                            testId: 'damage-present-no'
                          }
                        ].map((opt) => {
                          const selected = form.is_damage_present === opt.value;
                          return (
                            <button
                              key={opt.testId}
                              type="button"
                              role="radio"
                              aria-checked={selected}
                              className={`srams-wiz-choice-card ${selected ? 'is-selected' : ''}`}
                              onClick={() => handleDamagePresentChange(opt.value)}
                              data-testid={opt.testId}
                            >
                              <div className="srams-wiz-choice-top">
                                <strong>{opt.label}</strong>
                                <span className="srams-wiz-radio-dot" aria-hidden="true" />
                              </div>
                              <span>{opt.sub}</span>
                            </button>
                          );
                        })}
                      </div>
                      {fieldErrors.is_damage_present && (
                        <span className="field-error">{fieldErrors.is_damage_present}</span>
                      )}
                    </div>

                    {form.is_damage_present === true && (
                      <>
                        <div className="srams-insp-subblock" data-testid="damage-conditional-fields">
                          <span className="srams-insp-label">
                            Damage Type (Select all applicable) <span className="req-star">*</span>
                          </span>
                          <div className="srams-insp-checkbox-grid">
                            {DAMAGE_TYPE_OPTIONS.map((type) => {
                              const checked = form.damage_types.includes(type);
                              return (
                                <label
                                  key={type}
                                  className={`srams-insp-check-card ${checked ? 'is-checked' : ''}`}
                                >
                                  <input
                                    type="checkbox"
                                    checked={checked}
                                    onChange={() => handleToggleDamageType(type)}
                                  />
                                  <span>{type}</span>
                                </label>
                              );
                            })}
                          </div>
                          {fieldErrors.damage_types && (
                            <span className="field-error">{fieldErrors.damage_types}</span>
                          )}
                        </div>

                        {form.damage_types.includes('Other') && (
                          <div className="form-field srams-insp-subblock">
                            <label htmlFor="insp-other-damage">
                              Specify Other Damage Type <span className="req-star">*</span>
                            </label>
                            <input
                              id="insp-other-damage"
                              type="text"
                              value={form.other_damage_type}
                              onChange={(e) => updateField('other_damage_type', e.target.value)}
                              placeholder="Describe observed damage type"
                              maxLength={150}
                              aria-invalid={Boolean(fieldErrors.other_damage_type)}
                              data-testid="insp-other-damage-input"
                            />
                            {fieldErrors.other_damage_type && (
                              <span className="field-error">{fieldErrors.other_damage_type}</span>
                            )}
                          </div>
                        )}

                        <div className="srams-insp-subblock">
                          <span className="srams-insp-label">
                            Overall Damage Severity (One overall rating){' '}
                            <span className="req-star">*</span>
                          </span>
                          <div className="srams-wiz-severity-grid" role="radiogroup">
                            {DAMAGE_SEVERITY_OPTIONS.map((sev) => {
                              const selected = form.damage_severity === sev;
                              return (
                                <button
                                  key={sev}
                                  type="button"
                                  role="radio"
                                  aria-checked={selected}
                                  className={`srams-insp-toggle-pill is-${sev.toLowerCase()} ${
                                    selected ? 'is-selected' : ''
                                  }`}
                                  onClick={() => updateField('damage_severity', sev)}
                                  data-testid={`damage-severity-${sev.toLowerCase()}`}
                                >
                                  {sev}
                                </button>
                              );
                            })}
                          </div>
                          {fieldErrors.damage_severity && (
                            <span className="field-error">{fieldErrors.damage_severity}</span>
                          )}
                        </div>
                      </>
                    )}

                    <div className="form-field srams-insp-subblock">
                      <label htmlFor="insp-damage-remarks">Damage Remarks (Optional)</label>
                      <textarea
                        id="insp-damage-remarks"
                        rows={3}
                        value={form.damage_remarks}
                        onChange={(e) => updateField('damage_remarks', e.target.value)}
                        placeholder="Additional observations about distress spread, depth, or affected chainage"
                        maxLength={2000}
                        data-testid="insp-damage-remarks"
                      />
                    </div>
                  </div>
                )}

                {/* SECTION E: Safety Assessment */}
                {currentStep.id === 'E' && (
                  <div className="srams-wiz-section-stack" data-testid="inspection-section-e">
                    <div className="srams-insp-subblock">
                      <span className="srams-insp-label">
                        Road Safety Condition <span className="req-star">*</span>
                      </span>
                      <div className="srams-wiz-binary-grid" role="radiogroup">
                        {SAFETY_CONDITION_OPTIONS.map((cond) => {
                          const selected = form.safety_condition === cond;
                          const isUnsafe = cond === 'Unsafe';
                          return (
                            <button
                              key={cond}
                              type="button"
                              role="radio"
                              aria-checked={selected}
                              className={`srams-wiz-choice-card ${
                                isUnsafe ? 'is-safety-unsafe' : 'is-safety-safe'
                              } ${selected ? 'is-selected' : ''}`}
                              onClick={() => handleSafetyConditionChange(cond)}
                              data-testid={`safety-condition-${cond.toLowerCase()}`}
                            >
                              <div className="srams-wiz-choice-top">
                                <strong>
                                  <AdminUiIcon
                                    name={isUnsafe ? 'emergency' : 'shield'}
                                    size={16}
                                  />{' '}
                                  {cond}
                                </strong>
                                <span className="srams-wiz-radio-dot" aria-hidden="true" />
                              </div>
                              <span>
                                {isUnsafe
                                  ? 'Active hazards threaten road users (hazards & remarks mandatory)'
                                  : 'No immediate road user safety hazards observed'}
                              </span>
                            </button>
                          );
                        })}
                      </div>
                      {fieldErrors.safety_condition && (
                        <span className="field-error">{fieldErrors.safety_condition}</span>
                      )}
                    </div>

                    {form.safety_condition === 'Unsafe' && (
                      <>
                        <div
                          className="srams-insp-subblock"
                          data-testid="safety-conditional-fields"
                        >
                          <span className="srams-insp-label">
                            Safety Hazards Observed (Select all applicable){' '}
                            <span className="req-star">*</span>
                          </span>
                          <div className="srams-insp-checkbox-grid">
                            {SAFETY_HAZARD_OPTIONS.map((hazard) => {
                              const checked = form.safety_hazards.includes(hazard);
                              return (
                                <label
                                  key={hazard}
                                  className={`srams-insp-check-card ${checked ? 'is-checked' : ''}`}
                                >
                                  <input
                                    type="checkbox"
                                    checked={checked}
                                    onChange={() => handleToggleSafetyHazard(hazard)}
                                  />
                                  <span>{hazard}</span>
                                </label>
                              );
                            })}
                          </div>
                          {fieldErrors.safety_hazards && (
                            <span className="field-error">{fieldErrors.safety_hazards}</span>
                          )}
                        </div>

                        {form.safety_hazards.includes('Other') && (
                          <div className="form-field srams-insp-subblock">
                            <label htmlFor="insp-other-hazard">
                              Specify Other Safety Hazard <span className="req-star">*</span>
                            </label>
                            <input
                              id="insp-other-hazard"
                              type="text"
                              value={form.other_safety_hazard}
                              onChange={(e) => updateField('other_safety_hazard', e.target.value)}
                              placeholder="Describe observed safety hazard"
                              maxLength={150}
                              aria-invalid={Boolean(fieldErrors.other_safety_hazard)}
                              data-testid="insp-other-hazard-input"
                            />
                            {fieldErrors.other_safety_hazard && (
                              <span className="field-error">{fieldErrors.other_safety_hazard}</span>
                            )}
                          </div>
                        )}
                      </>
                    )}

                    <div className="form-field srams-insp-subblock">
                      <label htmlFor="insp-safety-remarks">
                        Safety Remarks{' '}
                        {form.safety_condition === 'Unsafe' ? (
                          <span className="req-star">* (Required when Unsafe)</span>
                        ) : (
                          '(Optional)'
                        )}
                      </label>
                      <textarea
                        id="insp-safety-remarks"
                        rows={3}
                        value={form.safety_remarks}
                        onChange={(e) => updateField('safety_remarks', e.target.value)}
                        placeholder={
                          form.safety_condition === 'Unsafe'
                            ? 'Explain traffic exposure, immediate risks, and cautionary signage needs'
                            : 'Optional safety observations'
                        }
                        maxLength={2000}
                        aria-invalid={Boolean(fieldErrors.safety_remarks)}
                        data-testid="insp-safety-remarks"
                      />
                      {fieldErrors.safety_remarks && (
                        <span className="field-error">{fieldErrors.safety_remarks}</span>
                      )}
                    </div>
                  </div>
                )}

                {/* SECTION F: Maintenance Planning */}
                {currentStep.id === 'F' && (
                  <div className="srams-insp-grid-2" data-testid="inspection-section-f">
                    <div className="form-field">
                      <label htmlFor="insp-maint-action">
                        Proposed Maintenance Action (Select One) <span className="req-star">*</span>
                      </label>
                      <select
                        id="insp-maint-action"
                        value={form.proposed_maintenance_action}
                        onChange={(e) => handleMaintenanceActionChange(e.target.value)}
                        aria-invalid={Boolean(fieldErrors.proposed_maintenance_action)}
                        data-testid="insp-maint-action"
                      >
                        <option value="">Select recommended action</option>
                        {MAINTENANCE_ACTION_OPTIONS.map((action) => (
                          <option key={action} value={action}>
                            {action}
                          </option>
                        ))}
                      </select>
                      {fieldErrors.proposed_maintenance_action && (
                        <span className="field-error">
                          {fieldErrors.proposed_maintenance_action}
                        </span>
                      )}
                    </div>

                    <div className="form-field">
                      <label htmlFor="insp-maint-deadline">
                        Proposed Maintenance Deadline{' '}
                        {form.proposed_maintenance_action !== 'No Maintenance Required' ? (
                          <span className="req-star">*</span>
                        ) : (
                          '(Not Required)'
                        )}
                      </label>
                      <input
                        id="insp-maint-deadline"
                        type="date"
                        value={form.proposed_maintenance_deadline}
                        min={initContext?.inspection_date || undefined}
                        disabled={form.proposed_maintenance_action === 'No Maintenance Required'}
                        onChange={(e) =>
                          updateField('proposed_maintenance_deadline', e.target.value)
                        }
                        aria-invalid={Boolean(fieldErrors.proposed_maintenance_deadline)}
                        data-testid="insp-maint-deadline"
                      />
                      {fieldErrors.proposed_maintenance_deadline && (
                        <span className="field-error">
                          {fieldErrors.proposed_maintenance_deadline}
                        </span>
                      )}
                    </div>

                    {form.proposed_maintenance_action === 'Other (Specify)' && (
                      <div className="form-field srams-insp-span-2">
                        <label htmlFor="insp-other-maint">
                          Specify Maintenance Action <span className="req-star">*</span>
                        </label>
                        <input
                          id="insp-other-maint"
                          type="text"
                          value={form.other_maintenance_action}
                          onChange={(e) => updateField('other_maintenance_action', e.target.value)}
                          placeholder="Enter recommended engineering intervention"
                          maxLength={150}
                          aria-invalid={Boolean(fieldErrors.other_maintenance_action)}
                          data-testid="insp-other-maint-input"
                        />
                        {fieldErrors.other_maintenance_action && (
                          <span className="field-error">
                            {fieldErrors.other_maintenance_action}
                          </span>
                        )}
                      </div>
                    )}

                    <div className="form-field srams-insp-span-2">
                      <label htmlFor="insp-maint-remarks">Maintenance Remarks (Optional)</label>
                      <textarea
                        id="insp-maint-remarks"
                        rows={3}
                        value={form.maintenance_remarks}
                        onChange={(e) => updateField('maintenance_remarks', e.target.value)}
                        placeholder="Material recommendations, traffic management notes, or execution sequence"
                        maxLength={2000}
                        data-testid="insp-maint-remarks"
                      />
                    </div>
                  </div>
                )}

                {/* SECTION G: Recommended Priority & Urgency */}
                {currentStep.id === 'G' && (
                  <div className="srams-wiz-section-stack" data-testid="inspection-section-g">
                    <div className="srams-wiz-priority-notice">
                      <AdminUiIcon name="info" size={16} />
                      <span>
                        This selection records your <strong>engineer-recommended priority</strong>.
                        Final SRAMS system priority is computed separately during departmental assessment.
                      </span>
                    </div>

                    <div className="srams-insp-subblock">
                      <span className="srams-insp-label">
                        Recommended Priority <span className="req-star">*</span>
                      </span>
                      <div
                        className="srams-insp-priority-grid"
                        role="radiogroup"
                        aria-label="Recommended Priority"
                      >
                        {PRIORITY_OPTIONS.map((opt) => {
                          const selected = form.recommended_priority === opt.value;
                          return (
                            <button
                              key={opt.value}
                              type="button"
                              role="radio"
                              aria-checked={selected}
                              className={`srams-insp-priority-card ${
                                selected ? 'is-selected' : ''
                              }`}
                              style={{
                                backgroundColor: opt.bg,
                                color: opt.fg,
                                borderColor: selected ? opt.fg : 'rgba(15, 41, 66, 0.12)',
                                boxShadow: selected ? `0 0 0 2px ${opt.fg}` : 'none'
                              }}
                              onClick={() => updateField('recommended_priority', opt.value)}
                              data-testid={`priority-option-${opt.value.toLowerCase()}`}
                            >
                              <div className="srams-insp-priority-top">
                                <span className="srams-wiz-priority-title">
                                  <AdminUiIcon name={opt.icon} size={17} />
                                  <strong>{opt.title}</strong>
                                </span>
                                {selected && (
                                  <span
                                    className="srams-insp-priority-check"
                                    style={{
                                      backgroundColor: opt.fg,
                                      color: opt.bg
                                    }}
                                  >
                                    Selected
                                  </span>
                                )}
                              </div>
                              <p style={{ color: opt.fg }}>{opt.description}</p>
                            </button>
                          );
                        })}
                      </div>
                      {fieldErrors.recommended_priority && (
                        <span className="field-error">{fieldErrors.recommended_priority}</span>
                      )}
                    </div>

                    <div className="form-field srams-insp-subblock">
                      <label htmlFor="insp-priority-justification">
                        Priority Justification <span className="req-star">*</span>
                      </label>
                      <textarea
                        id="insp-priority-justification"
                        rows={3}
                        value={form.priority_justification}
                        onChange={(e) => updateField('priority_justification', e.target.value)}
                        placeholder="Explain traffic volume, structural risk, safety impact, or urgency factors justifying this priority"
                        maxLength={2000}
                        aria-invalid={Boolean(fieldErrors.priority_justification)}
                        data-testid="insp-priority-justification"
                      />
                      {fieldErrors.priority_justification && (
                        <span className="field-error">{fieldErrors.priority_justification}</span>
                      )}
                    </div>
                  </div>
                )}

                {/* SECTION H: Final Review & Submission */}
                {currentStep.id === 'H' && (
                  <InspectionReviewScreen
                    initContext={initContext}
                    inspectionId={inspectionId}
                    form={form}
                    photos={photos}
                    errorMessage={banner.type === 'error' ? banner.text : ''}
                    onEditSection={(idx) => handleJumpToStep(idx)}
                  />
                )}
              </div>

              {/* Unified Card Bottom Navigation */}
              <footer className="srams-wiz-card-footer" data-testid="wizard-card-footer">
                <div className="srams-wiz-footer-left">
                  {stepIndex > 0 && (
                    <button
                      type="button"
                      className="srams-insp-btn-secondary"
                      disabled={savingDraft || submitting || uploadingPhotos}
                      onClick={handleBackStep}
                      data-testid="wizard-back-btn"
                    >
                      <AdminUiIcon name="arrow-left" size={16} />
                      <span>Back</span>
                    </button>
                  )}
                </div>

                <div className="srams-wiz-footer-right">
                  {currentStep.id === 'H' ? (
                    <>
                      <button
                        type="button"
                        className="srams-insp-btn-secondary"
                        disabled={savingDraft || submitting || uploadingPhotos}
                        onClick={handleSaveDraft}
                        data-testid="save-inspection-draft-btn"
                      >
                        {savingDraft ? 'Saving Draft...' : 'Save Draft'}
                      </button>
                      <button
                        type="button"
                        className="srams-insp-btn-primary"
                        disabled={savingDraft || submitting || uploadingPhotos}
                        onClick={handleOpenSubmitConfirmation}
                        data-testid="submit-inspection-btn"
                      >
                        <AdminUiIcon name="check" size={16} />
                        <span>Submit Inspection</span>
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        type="button"
                        className="srams-insp-btn-ghost"
                        disabled={savingDraft || submitting || uploadingPhotos}
                        onClick={handleSaveDraft}
                        data-testid="save-inspection-draft-btn"
                      >
                        {savingDraft ? 'Saving Draft...' : 'Save Draft'}
                      </button>
                      <button
                        type="button"
                        className="srams-insp-btn-primary"
                        disabled={savingDraft || submitting || uploadingPhotos}
                        onClick={handleNextStep}
                        data-testid="wizard-next-btn"
                      >
                        <span>Next</span>
                        <AdminUiIcon name="arrow-right" size={16} />
                      </button>
                    </>
                  )}
                </div>
              </footer>
            </section>
          </>
        )}
      </div>

      {/* Submission Confirmation Modal */}
      {showSubmitConfirm && (
        <div
          className="srams-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="confirm-submit-title"
          data-testid="confirm-submit-modal"
        >
          <div className="srams-modal-panel srams-insp-confirm-modal">
            <h3 id="confirm-submit-title">Confirm Inspection Submission</h3>
            <p>
              You are about to submit inspection record{' '}
              <strong>{form.road_id || 'for this road'}</strong> with{' '}
              <strong>{photos.length}</strong> attached photographs. Once submitted, this record can
              no longer be edited as a draft.
            </p>
            <div className="srams-insp-confirm-actions">
              <button
                type="button"
                className="srams-insp-btn-secondary"
                disabled={submitting}
                onClick={() => setShowSubmitConfirm(false)}
                data-testid="cancel-submit-modal-btn"
              >
                Cancel
              </button>
              <button
                type="button"
                className="srams-insp-btn-primary"
                disabled={submitting}
                onClick={handleConfirmSubmit}
                data-testid="confirm-submit-inspection-btn"
              >
                {submitting ? 'Submitting...' : 'Confirm & Submit'}
              </button>
            </div>
          </div>
        </div>
      )}
      <InspectionLocationPicker
        open={showLocationPicker}
        readOnly={Boolean(assignmentContext)}
        staffRole="engineer"
        initialSelection={assignmentContext ? assignmentContext : form}
        onClose={() => setShowLocationPicker(false)}
        onConfirm={(selected) => {
          setForm((prev) => ({
            ...prev,
            road_id: selected.road_id,
            road_name: selected.road_name,
            road_location: selected.location,
            road_segment_id: selected.road_segment_id,
            latitude: selected.latitude,
            longitude: selected.longitude,
            location_match_status: selected.location_match_status,
            location_source: selected.location_source,
            admin_region_id: selected.admin_region_id,
            admin_region_name: selected.admin_region_name,
            match_distance_m: selected.match_distance_m,
          }));
          setIsDirty(true);
          setShowLocationPicker(false);
        }}
      />

      {/* Unsaved changes confirmation modal */}
      {pendingNavTarget && (
        <div
          className="srams-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="unsaved-leave-title"
          data-testid="unsaved-changes-modal"
        >
          <div className="srams-modal-panel srams-insp-confirm-modal">
            <h3 id="unsaved-leave-title">Leave Without Saving?</h3>
            <p>
              You have unsaved changes in this inspection form. Save a draft first if you want to
              resume later, or leave now and discard unsaved edits.
            </p>
            <div className="srams-insp-confirm-actions">
              <button
                type="button"
                className="srams-insp-btn-secondary"
                onClick={() => setPendingNavTarget('')}
              >
                Stay on Form
              </button>
              <button
                type="button"
                className="srams-insp-btn-primary"
                onClick={() => {
                  const target = pendingNavTarget;
                  setPendingNavTarget('');
                  setIsDirty(false);
                  navigate(target);
                }}
              >
                Leave Page
              </button>
            </div>
          </div>
        </div>
      )}
    </EngineerPortalShell>
  );
}
