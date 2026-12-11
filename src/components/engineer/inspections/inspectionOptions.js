export const MIN_INSPECTION_PHOTOS = 5;
export const MAX_INSPECTION_PHOTOS = 20;
export const MAX_PHOTO_SIZE_BYTES = 5 * 1024 * 1024;
export const ALLOWED_PHOTO_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.webp'];

export const DAMAGE_TYPE_OPTIONS = [
  'Potholes',
  'Cracks',
  'Surface Deterioration',
  'Edge Damage',
  'Rutting',
  'Uneven Surface',
  'Other'
];

export const DAMAGE_SEVERITY_OPTIONS = ['Minor', 'Moderate', 'Severe', 'Critical'];

export const SAFETY_CONDITION_OPTIONS = ['Safe', 'Unsafe'];

export const SAFETY_HAZARD_OPTIONS = [
  'Poor Visibility',
  'Waterlogging',
  'Open Drainage',
  'Exposed Manholes',
  'Dangerous Road Edges',
  'Loose Debris',
  'Other'
];

export const MAINTENANCE_ACTION_OPTIONS = [
  'Pothole Patching',
  'Crack Sealing',
  'Surface Resurfacing',
  'Road Reconstruction',
  'Drainage Repair',
  'Immediate Safety Measures',
  'Other (Specify)',
  'No Maintenance Required'
];

export const WIZARD_STEPS = [
  {
    id: 'A',
    number: 1,
    shortLabel: 'Inspection',
    title: 'Inspection Information',
    subtitle: 'System-recorded timestamp and your authenticated department assignment.',
    icon: 'clipboard'
  },
  {
    id: 'B',
    number: 2,
    shortLabel: 'Road',
    title: 'Road Information',
    subtitle: 'Enter the Road ID, stretch location, and landmark reference details.',
    icon: 'road'
  },
  {
    id: 'C',
    number: 3,
    shortLabel: 'Photos',
    title: 'Photographic Evidence',
    subtitle: 'Upload clear road photographs documenting surface and surrounding conditions.',
    icon: 'camera'
  },
  {
    id: 'D',
    number: 4,
    shortLabel: 'Damage',
    title: 'Damage Assessment',
    subtitle: 'Indicate whether damage exists and specify distress types and overall severity.',
    icon: 'alert'
  },
  {
    id: 'E',
    number: 5,
    shortLabel: 'Safety',
    title: 'Safety Assessment',
    subtitle: 'Evaluate active road safety hazards independently from maintenance urgency.',
    icon: 'shield'
  },
  {
    id: 'F',
    number: 6,
    shortLabel: 'Maintenance',
    title: 'Maintenance Planning',
    subtitle: 'Propose one engineering maintenance action and a recommended completion deadline.',
    icon: 'maintenance'
  },
  {
    id: 'G',
    number: 7,
    shortLabel: 'Priority',
    title: 'Recommended Priority & Urgency',
    subtitle: 'Select recommended urgency and provide an engineering justification.',
    icon: 'urgent'
  },
  {
    id: 'H',
    number: 8,
    shortLabel: 'Review',
    title: 'Final Review & Submission',
    subtitle: 'Verify all recorded sections and photographs before final submission.',
    icon: 'file-text'
  }
];

/**
 * Exact Section G Recommended Priority colours specified for SRAMS.
 */
export const PRIORITY_OPTIONS = [
  {
    value: 'Immediate',
    title: 'Immediate / Emergency',
    description: 'Hazardous failure requiring urgent intervention to prevent accidents.',
    bg: '#FCE4E4',
    fg: '#B42318',
    icon: 'emergency'
  },
  {
    value: 'High',
    title: 'High / Urgent',
    description: 'Significant structural or safety distress needing early remedial work.',
    bg: '#FCE8D5',
    fg: '#C65A0A',
    icon: 'urgent'
  },
  {
    value: 'Moderate',
    title: 'Moderate / No Urgency',
    description: 'Localized wear that should be scheduled in standard maintenance cycles.',
    bg: '#FFF3C4',
    fg: '#946B00',
    icon: 'info'
  },
  {
    value: 'Low',
    title: 'Low / Routine',
    description: 'Minor or intact condition suitable for routine monitoring only.',
    bg: '#DDF3E4',
    fg: '#16803C',
    icon: 'check'
  }
];

export function getPriorityMeta(value) {
  return PRIORITY_OPTIONS.find((item) => item.value === value) || null;
}

export function createEmptyInspectionForm() {
  return {
    assignment_id: '',
    road_id: '',
    road_name: '',
    road_location: '',
    road_segment_id: '',
    latitude: null,
    longitude: null,
    location_match_status: '',
    location_source: '',
    admin_region_id: '',
    admin_region_name: '',
    match_distance_m: null,
    actual_latitude: null,
    actual_longitude: null,
    actual_gps_accuracy_m: null,
    actual_location_captured_at: '',
    actual_location_source: '',
    additional_location_details: '',
    is_damage_present: null,
    damage_types: [],
    damage_severity: '',
    other_damage_type: '',
    damage_remarks: '',
    safety_condition: '',
    safety_hazards: [],
    other_safety_hazard: '',
    safety_remarks: '',
    proposed_maintenance_action: '',
    other_maintenance_action: '',
    proposed_maintenance_deadline: '',
    maintenance_remarks: '',
    recommended_priority: '',
    priority_justification: ''
  };
}

export function mapInspectionRecordToForm(record) {
  if (!record) return createEmptyInspectionForm();
  return {
    assignment_id: record.assignment_id || '',
    road_id: record.road_id || '',
    road_name: record.road_name || '',
    road_location: record.road_location || '',
    road_segment_id: record.road_segment_id || '',
    latitude: record.latitude ?? null,
    longitude: record.longitude ?? null,
    location_match_status: record.location_match_status || '',
    location_source: record.location_source || '',
    admin_region_id: record.admin_region_id || '',
    admin_region_name: record.admin_region_name || '',
    match_distance_m: record.match_distance_m ?? null,
    actual_latitude: record.actual_latitude ?? null,
    actual_longitude: record.actual_longitude ?? null,
    actual_gps_accuracy_m: record.actual_gps_accuracy_m ?? null,
    actual_location_captured_at: record.actual_location_captured_at || '',
    actual_location_source: record.actual_location_source || '',
    additional_location_details: record.additional_location_details || '',
    is_damage_present:
      typeof record.is_damage_present === 'boolean' ? record.is_damage_present : null,
    damage_types: Array.isArray(record.damage_types) ? record.damage_types : [],
    damage_severity: record.damage_severity || '',
    other_damage_type: record.other_damage_type || '',
    damage_remarks: record.damage_remarks || '',
    safety_condition: record.safety_condition || '',
    safety_hazards: Array.isArray(record.safety_hazards) ? record.safety_hazards : [],
    other_safety_hazard: record.other_safety_hazard || '',
    safety_remarks: record.safety_remarks || '',
    proposed_maintenance_action: record.proposed_maintenance_action || '',
    other_maintenance_action: record.other_maintenance_action || '',
    proposed_maintenance_deadline: record.proposed_maintenance_deadline || '',
    maintenance_remarks: record.maintenance_remarks || '',
    recommended_priority: record.recommended_priority || '',
    priority_justification: record.priority_justification || ''
  };
}

export function validateInspectionStep(stepId, form, photoCount, inspectionDate) {
  const errors = {};

  if (stepId === 'B') {
    const roadId = (form.road_id || '').trim();
    const assignedManualPin = Boolean(form.assignment_id) && form.location_match_status === 'unmatched';
    if (!roadId && !assignedManualPin) {
      errors.road_id = 'Road ID is required.';
    } else if (!/^[A-Za-z0-9][A-Za-z0-9\-_/\s]{0,63}$/.test(roadId)) {
      errors.road_id = 'Enter a valid alphanumeric Road ID.';
    }

    const roadName = (form.road_name || '').trim();
    if (roadName.length > 150) {
      errors.road_name = 'Road Name must not exceed 150 characters.';
    }

    const roadLocation = (form.road_location || '').trim();
    if (!roadLocation) {
      errors.road_location = 'Road Location is required.';
    } else if (roadLocation.length < 3 || roadLocation.length > 255) {
      errors.road_location = 'Road Location must be between 3 and 255 characters.';
    }
    return errors;
  }

  if (stepId === 'C') {
    const uploadedCount = Number(photoCount) || 0;
    if (uploadedCount < MIN_INSPECTION_PHOTOS) {
      const remaining = MIN_INSPECTION_PHOTOS - uploadedCount;
      errors.photographs = `At least ${MIN_INSPECTION_PHOTOS} photographs are required before continuing (${uploadedCount} / ${MIN_INSPECTION_PHOTOS} uploaded — upload ${remaining} more photograph${remaining === 1 ? '' : 's'}).`;
    }
    return errors;
  }

  if (stepId === 'D') {
    if (form.is_damage_present !== true && form.is_damage_present !== false) {
      errors.is_damage_present = 'Please indicate whether road damage is present.';
    } else if (form.is_damage_present === true) {
      if (!form.damage_types || form.damage_types.length === 0) {
        errors.damage_types = 'Select at least one damage type.';
      }
      if (!form.damage_severity) {
        errors.damage_severity = 'Select the overall damage severity.';
      }
      if (form.damage_types?.includes('Other') && !(form.other_damage_type || '').trim()) {
        errors.other_damage_type = 'Please specify the other damage type.';
      }
    }
    return errors;
  }

  if (stepId === 'E') {
    if (!form.safety_condition) {
      errors.safety_condition = 'Select Safe or Unsafe for road safety condition.';
    } else if (form.safety_condition === 'Unsafe') {
      if (!form.safety_hazards || form.safety_hazards.length === 0) {
        errors.safety_hazards = 'Select at least one safety hazard.';
      }
      if (form.safety_hazards?.includes('Other') && !(form.other_safety_hazard || '').trim()) {
        errors.other_safety_hazard = 'Please specify the other safety hazard.';
      }
      if (!(form.safety_remarks || '').trim()) {
        errors.safety_remarks = 'Safety remarks are required when the road is marked Unsafe.';
      }
    }
    return errors;
  }

  if (stepId === 'F') {
    if (!form.proposed_maintenance_action) {
      errors.proposed_maintenance_action = 'Proposed Maintenance Action is required.';
    } else {
      if (
        form.proposed_maintenance_action === 'Other (Specify)' &&
        !(form.other_maintenance_action || '').trim()
      ) {
        errors.other_maintenance_action = 'Please specify the proposed maintenance action.';
      }
      if (form.proposed_maintenance_action !== 'No Maintenance Required') {
        if (!form.proposed_maintenance_deadline) {
          errors.proposed_maintenance_deadline = 'Proposed Maintenance Deadline is required.';
        } else if (inspectionDate && form.proposed_maintenance_deadline < inspectionDate) {
          errors.proposed_maintenance_deadline =
            'Proposed Maintenance Deadline cannot be earlier than the inspection date.';
        }
      }
    }
    return errors;
  }

  if (stepId === 'G') {
    if (!form.recommended_priority) {
      errors.recommended_priority = 'Recommended Priority is required.';
    }
    const justification = (form.priority_justification || '').trim();
    if (!justification) {
      errors.priority_justification = 'Priority Justification is required.';
    } else if (justification.length < 5) {
      errors.priority_justification =
        'Please provide a clear justification for the selected priority.';
    }
    return errors;
  }

  return errors;
}

export function validateInspectionForm(form, photoCount, inspectionDate) {
  const errors = {
    ...validateInspectionStep('B', form, photoCount, inspectionDate),
    ...validateInspectionStep('D', form, photoCount, inspectionDate),
    ...validateInspectionStep('E', form, photoCount, inspectionDate),
    ...validateInspectionStep('F', form, photoCount, inspectionDate),
    ...validateInspectionStep('G', form, photoCount, inspectionDate)
  };

  if (photoCount < MIN_INSPECTION_PHOTOS) {
    errors.photographs = `At least ${MIN_INSPECTION_PHOTOS} road photographs are required for submission (${photoCount}/${MIN_INSPECTION_PHOTOS} uploaded).`;
  }

  return errors;
}

export function formatPhotoFileSize(bytes) {
  if (!bytes || bytes < 1024) return `${bytes || 0} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function validateSelectedImageFiles(fileList, currentCount) {
  const files = Array.from(fileList || []);
  if (files.length === 0) {
    return { validFiles: [], error: '' };
  }
  if (currentCount + files.length > MAX_INSPECTION_PHOTOS) {
    return {
      validFiles: [],
      error: `Maximum ${MAX_INSPECTION_PHOTOS} photographs can be attached to an inspection.`
    };
  }
  for (const file of files) {
    const lower = (file.name || '').toLowerCase();
    const hasValidExt = ALLOWED_PHOTO_EXTENSIONS.some((ext) => lower.endsWith(ext));
    if (!hasValidExt) {
      return {
        validFiles: [],
        error: 'Only JPG, JPEG, PNG, and WEBP photographs are supported.'
      };
    }
    if (file.size <= 0) {
      return {
        validFiles: [],
        error: 'Selected image file appears empty.'
      };
    }
    if (file.size > MAX_PHOTO_SIZE_BYTES) {
      return {
        validFiles: [],
        error: 'Each photograph must be 5 MB or smaller.'
      };
    }
  }
  return { validFiles: files, error: '' };
}
