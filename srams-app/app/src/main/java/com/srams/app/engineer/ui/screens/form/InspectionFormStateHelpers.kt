package com.srams.app.engineer.ui.screens.form

import com.srams.app.engineer.data.api.InspectionDetailRecordDto
import com.srams.app.engineer.data.mock.InspectionFormState
import com.srams.app.engineer.data.mock.InspectionOptions
import com.srams.app.engineer.data.mock.InspectionPhotoItem

fun toggleItem(list: List<String>, item: String): List<String> =
    if (list.contains(item)) list.filterNot { it == item } else list + item

fun InspectionFormState.withDamagePresent(present: Boolean): InspectionFormState = copy(
    isDamagePresent = present,
    damageTypes = if (present) damageTypes else emptyList(),
    damageSeverity = if (present) damageSeverity else "",
    otherDamageType = if (present) otherDamageType else "",
    editedFields = editedFields + setOf("is_damage_present", "damage_types", "damage_severity", "other_damage_type"),
    fieldErrors = fieldErrors - setOf("is_damage_present", "damage_types", "damage_severity", "other_damage_type")
)

fun InspectionFormState.withToggledDamageType(type: String): InspectionFormState {
    val updated = toggleItem(damageTypes, type)
    return copy(
        damageTypes = updated,
        otherDamageType = if (updated.contains("Other")) otherDamageType else "",
        editedFields = editedFields + setOf("damage_types", "other_damage_type"),
        fieldErrors = fieldErrors - setOf("damage_types", "other_damage_type")
    )
}

fun InspectionFormState.withSafetyCondition(cond: String): InspectionFormState = copy(
    safetyCondition = cond,
    safetyHazards = if (cond == "Unsafe") safetyHazards else emptyList(),
    otherSafetyHazard = if (cond == "Unsafe") otherSafetyHazard else "",
    editedFields = editedFields + setOf("safety_condition", "safety_hazards", "other_safety_hazard"),
    fieldErrors = if (cond == "Safe") {
        fieldErrors - setOf("safety_condition", "safety_hazards", "other_safety_hazard", "safety_remarks")
    } else {
        fieldErrors - "safety_condition"
    }
)

fun InspectionFormState.withToggledSafetyHazard(hazard: String): InspectionFormState {
    val updated = toggleItem(safetyHazards, hazard)
    return copy(
        safetyHazards = updated,
        otherSafetyHazard = if (updated.contains("Other")) otherSafetyHazard else "",
        editedFields = editedFields + setOf("safety_hazards", "other_safety_hazard"),
        fieldErrors = fieldErrors - setOf("safety_hazards", "other_safety_hazard")
    )
}

fun InspectionFormState.withMaintenanceAction(action: String): InspectionFormState = copy(
    proposedMaintenanceAction = action,
    otherMaintenanceAction = if (action == "Other (Specify)") otherMaintenanceAction else "",
    proposedMaintenanceDeadline = if (action == "No Maintenance Required") "" else proposedMaintenanceDeadline,
    editedFields = editedFields + setOf("proposed_maintenance_action", "other_maintenance_action", "proposed_maintenance_deadline"),
    fieldErrors = fieldErrors - setOf("proposed_maintenance_action", "other_maintenance_action", "proposed_maintenance_deadline")
)

fun InspectionFormState.applyDraftRecord(record: InspectionDetailRecordDto): InspectionFormState {
    val serverPhotos = record.photographs
        .sortedBy { it.displayOrder }
        .map {
            val kb = (it.fileSizeBytes / 1024L).coerceAtLeast(1L)
            val label = if (kb >= 1024L) String.format("%.1f MB", kb / 1024.0) else "$kb KB"
            InspectionPhotoItem(
                photoId = it.photoId,
                fileName = it.originalFilename,
                fileSizeLabel = label,
                localPath = null,
                isUploaded = true
            )
        }
    val pendingLocal = photographs.filter { !it.isUploaded && it.localPath != null }
    return copy(
        inspectionId = record.inspectionId,
        assignmentId = record.assignmentId ?: assignmentId,
        isAssignedMode = isAssignedMode || !record.assignmentId.isNullOrBlank(),
        inspectionDate = record.inspectionDate.ifBlank { inspectionDate },
        inspectionTime = record.inspectionTime.ifBlank { inspectionTime },
        engineerName = record.engineerName.ifBlank { engineerName },
        engineerId = record.engineerId.ifBlank { engineerId },
        departmentName = record.departmentName.ifBlank { departmentName },
        roadId = if ("road_id" in editedFields) roadId else record.roadId,
        roadName = if ("road_name" in editedFields) roadName else record.roadName,
        roadLocation = if ("road_location" in editedFields) roadLocation else record.roadLocation,
        additionalLocationDetails = if ("additional_location_details" in editedFields) {
            additionalLocationDetails
        } else {
            record.additionalLocationDetails
        },
        isDamagePresent = if ("is_damage_present" in editedFields) isDamagePresent else record.isDamagePresent,
        damageTypes = if ("damage_types" in editedFields) damageTypes else record.damageTypes,
        damageSeverity = if ("damage_severity" in editedFields) damageSeverity else record.damageSeverity,
        otherDamageType = if ("other_damage_type" in editedFields) otherDamageType else record.otherDamageType,
        damageRemarks = if ("damage_remarks" in editedFields) damageRemarks else record.damageRemarks,
        safetyCondition = if ("safety_condition" in editedFields) safetyCondition else record.safetyCondition,
        safetyHazards = if ("safety_hazards" in editedFields) safetyHazards else record.safetyHazards,
        otherSafetyHazard = if ("other_safety_hazard" in editedFields) otherSafetyHazard else record.otherSafetyHazard,
        safetyRemarks = if ("safety_remarks" in editedFields) safetyRemarks else record.safetyRemarks,
        proposedMaintenanceAction = if ("proposed_maintenance_action" in editedFields) {
            proposedMaintenanceAction
        } else {
            record.proposedMaintenanceAction
        },
        otherMaintenanceAction = if ("other_maintenance_action" in editedFields) {
            otherMaintenanceAction
        } else {
            record.otherMaintenanceAction
        },
        proposedMaintenanceDeadline = if ("proposed_maintenance_deadline" in editedFields) {
            proposedMaintenanceDeadline
        } else {
            record.proposedMaintenanceDeadline
        },
        maintenanceRemarks = if ("maintenance_remarks" in editedFields) maintenanceRemarks else record.maintenanceRemarks,
        recommendedPriority = if ("recommended_priority" in editedFields) recommendedPriority else record.recommendedPriority,
        priorityJustification = if ("priority_justification" in editedFields) {
            priorityJustification
        } else {
            record.priorityJustification
        },
        photographs = serverPhotos + pendingLocal,
        backendPhotoCount = record.photoCount
    )
}

fun InspectionFormState.withNextStep(): InspectionFormState {
    val step = InspectionOptions.WIZARD_STEPS[currentStepIndex]
    val errors = InspectionFormValidator.validateStep(step.id, this)
    if (errors.isNotEmpty()) {
        return copy(
            fieldErrors = fieldErrors + errors,
            bannerMessage = errors["photographs"] ?: "Please complete the required fields in this section before continuing.",
            bannerIsError = true
        )
    }
    val nextIdx = (currentStepIndex + 1).coerceAtMost(InspectionOptions.WIZARD_STEPS.lastIndex)
    return copy(
        currentStepIndex = nextIdx,
        maxReachedStepIndex = maxOf(maxReachedStepIndex, nextIdx),
        fieldErrors = emptyMap(),
        bannerMessage = null,
        bannerIsError = false
    )
}

fun InspectionFormState.withJumpToStep(targetIndex: Int): InspectionFormState {
    if (targetIndex == currentStepIndex) return this
    if (targetIndex < currentStepIndex) {
        return copy(currentStepIndex = targetIndex, fieldErrors = emptyMap(), bannerMessage = null)
    }
    for (idx in currentStepIndex until targetIndex) {
        val stepId = InspectionOptions.WIZARD_STEPS[idx].id
        val errs = InspectionFormValidator.validateStep(stepId, this)
        if (errs.isNotEmpty()) {
            return copy(
                currentStepIndex = idx,
                fieldErrors = errs,
                bannerMessage = "Please complete Section $stepId before moving ahead.",
                bannerIsError = true
            )
        }
    }
    return copy(
        currentStepIndex = targetIndex,
        maxReachedStepIndex = maxOf(maxReachedStepIndex, targetIndex),
        fieldErrors = emptyMap(),
        bannerMessage = null
    )
}
