package com.srams.app.engineer.data.mock

data class WizardStepMeta(
    val id: String,
    val number: Int,
    val shortLabel: String,
    val title: String,
    val subtitle: String
)

data class InspectionPhotoItem(
    val photoId: String,
    val fileName: String,
    val fileSizeLabel: String,
    val localPath: String? = null,
    val isUploaded: Boolean = false
)

data class InspectionFormState(
    val inspectionId: String = "",
    val assignmentId: String? = null,
    val isAssignedMode: Boolean = false,
    val deadlineDisplay: String = "",
    val inspectionDate: String = "",
    val inspectionTime: String = "",
    val engineerName: String = "",
    val engineerId: String = "",
    val departmentName: String = "",
    val roadId: String = "",
    val roadName: String = "",
    val roadLocation: String = "",
    val additionalLocationDetails: String = "",
    val photographs: List<InspectionPhotoItem> = emptyList(),
    val isDamagePresent: Boolean? = null,
    val damageTypes: List<String> = emptyList(),
    val damageSeverity: String = "",
    val otherDamageType: String = "",
    val damageRemarks: String = "",
    val safetyCondition: String = "",
    val safetyHazards: List<String> = emptyList(),
    val otherSafetyHazard: String = "",
    val safetyRemarks: String = "",
    val proposedMaintenanceAction: String = "",
    val otherMaintenanceAction: String = "",
    val proposedMaintenanceDeadline: String = "",
    val maintenanceRemarks: String = "",
    val recommendedPriority: String = "",
    val priorityJustification: String = "",
    val currentStepIndex: Int = 0,
    val maxReachedStepIndex: Int = 0,
    val fieldErrors: Map<String, String> = emptyMap(),
    val bannerMessage: String? = null,
    val bannerIsError: Boolean = false,
    val isSavingDraft: Boolean = false,
    val isUploadingPhotos: Boolean = false,
    val isSubmitting: Boolean = false,
    val backendPhotoCount: Int = 0,
    val editedFields: Set<String> = emptySet(),
    val showSubmitConfirm: Boolean = false,
    val submittedInspectionId: String? = null
)

data class PriorityOptionMeta(
    val value: String,
    val title: String,
    val description: String,
    val bgHex: Long,
    val fgHex: Long
)

// Website source: src/components/engineer/inspections/inspectionOptions.js lines 1-4, 41-106
object InspectionOptions {
    const val MIN_INSPECTION_PHOTOS = 5
    const val MAX_INSPECTION_PHOTOS = 20
    const val MAX_PHOTO_SIZE_MB = 5
    val ALLOWED_PHOTO_EXTENSIONS = listOf(".jpg", ".jpeg", ".png", ".webp")

    val WIZARD_STEPS = listOf(
        WizardStepMeta("A", 1, "Inspection", "Inspection Information", "System-recorded timestamp and your authenticated department assignment."),
        WizardStepMeta("B", 2, "Road", "Road Information", "Enter the Road ID, stretch location, and landmark reference details."),
        WizardStepMeta("C", 3, "Photos", "Photographic Evidence", "Upload clear road photographs documenting surface and surrounding conditions."),
        WizardStepMeta("D", 4, "Damage", "Damage Assessment", "Indicate whether damage exists and specify distress types and overall severity."),
        WizardStepMeta("E", 5, "Safety", "Safety Assessment", "Evaluate active road safety hazards independently from maintenance urgency."),
        WizardStepMeta("F", 6, "Maintenance", "Maintenance Planning", "Propose one engineering maintenance action and a recommended completion deadline."),
        WizardStepMeta("G", 7, "Priority", "Recommended Priority & Urgency", "Select recommended urgency and provide an engineering justification."),
        WizardStepMeta("H", 8, "Review", "Final Review & Submission", "Verify all recorded sections and photographs before final submission.")
    )

    val DAMAGE_TYPE_OPTIONS = listOf(
        "Potholes", "Cracks", "Surface Deterioration", "Edge Damage", "Rutting", "Uneven Surface", "Other"
    )
    val DAMAGE_SEVERITY_OPTIONS = listOf("Minor", "Moderate", "Severe", "Critical")
    val SAFETY_CONDITION_OPTIONS = listOf("Safe", "Unsafe")
    val SAFETY_HAZARD_OPTIONS = listOf(
        "Poor Visibility", "Waterlogging", "Open Drainage", "Exposed Manholes",
        "Dangerous Road Edges", "Loose Debris", "Other"
    )
    val MAINTENANCE_ACTION_OPTIONS = listOf(
        "Pothole Patching", "Crack Sealing", "Surface Resurfacing", "Road Reconstruction",
        "Drainage Repair", "Immediate Safety Measures", "Other (Specify)", "No Maintenance Required"
    )
    val PRIORITY_OPTIONS = listOf(
        PriorityOptionMeta("Immediate", "Immediate / Emergency", "Hazardous failure requiring urgent intervention to prevent accidents.", 0xFFFCE4E4, 0xFFB42318),
        PriorityOptionMeta("High", "High / Urgent", "Significant structural or safety distress needing early remedial work.", 0xFFFCE8D5, 0xFFC65A0A),
        PriorityOptionMeta("Moderate", "Moderate / No Urgency", "Localized wear that should be scheduled in standard maintenance cycles.", 0xFFFFF3C4, 0xFF946B00),
        PriorityOptionMeta("Low", "Low / Routine", "Minor or intact condition suitable for routine monitoring only.", 0xFFDDF3E4, 0xFF16803C)
    )
}
