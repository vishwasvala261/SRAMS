package com.srams.app.engineer.ui.screens.form

import com.srams.app.engineer.data.mock.InspectionFormState
import com.srams.app.engineer.data.mock.InspectionOptions

// Website source: src/components/engineer/inspections/inspectionOptions.js lines 200-321
object InspectionFormValidator {
    private val ROAD_ID_PATTERN = Regex("^[A-Za-z0-9][A-Za-z0-9\\-_/\\s]{0,63}$")

    fun validateStep(stepId: String, form: InspectionFormState): Map<String, String> {
        val errors = mutableMapOf<String, String>()
        when (stepId) {
            "B" -> validateStepB(form, errors)
            "C" -> validateStepC(form, errors)
            "D" -> validateStepD(form, errors)
            "E" -> validateStepE(form, errors)
            "F" -> validateStepF(form, errors)
            "G" -> validateStepG(form, errors)
        }
        return errors
    }

    fun validateAll(form: InspectionFormState): Map<String, String> {
        val errors = mutableMapOf<String, String>()
        listOf("B", "D", "E", "F", "G").forEach { errors.putAll(validateStep(it, form)) }
        if (form.photographs.size < InspectionOptions.MIN_INSPECTION_PHOTOS) {
            errors["photographs"] =
                "At least ${InspectionOptions.MIN_INSPECTION_PHOTOS} road photographs are required for submission (${form.photographs.size}/${InspectionOptions.MIN_INSPECTION_PHOTOS} uploaded)."
        }
        return errors
    }

    private fun validateStepB(form: InspectionFormState, errors: MutableMap<String, String>) {
        val roadId = form.roadId.trim()
        if (roadId.isEmpty()) errors["road_id"] = "Road ID is required."
        else if (!ROAD_ID_PATTERN.matches(roadId)) errors["road_id"] = "Enter a valid alphanumeric Road ID."
        if (form.roadName.trim().length > 150) errors["road_name"] = "Road Name must not exceed 150 characters."
        val loc = form.roadLocation.trim()
        if (loc.isEmpty()) errors["road_location"] = "Road Location is required."
        else if (loc.length < 3 || loc.length > 255) errors["road_location"] = "Road Location must be between 3 and 255 characters."
    }

    private fun validateStepC(form: InspectionFormState, errors: MutableMap<String, String>) {
        val count = form.photographs.size
        if (count < InspectionOptions.MIN_INSPECTION_PHOTOS) {
            val rem = InspectionOptions.MIN_INSPECTION_PHOTOS - count
            val suffix = if (rem == 1) "" else "s"
            errors["photographs"] =
                "At least ${InspectionOptions.MIN_INSPECTION_PHOTOS} photographs are required before continuing ($count / ${InspectionOptions.MIN_INSPECTION_PHOTOS} uploaded — upload $rem more photograph$suffix)."
        }
    }

    private fun validateStepD(form: InspectionFormState, errors: MutableMap<String, String>) {
        if (form.isDamagePresent == null) {
            errors["is_damage_present"] = "Please indicate whether road damage is present."
        } else if (form.isDamagePresent) {
            if (form.damageTypes.isEmpty()) errors["damage_types"] = "Select at least one damage type."
            if (form.damageSeverity.isBlank()) errors["damage_severity"] = "Select the overall damage severity."
            if (form.damageTypes.contains("Other") && form.otherDamageType.trim().isEmpty()) {
                errors["other_damage_type"] = "Please specify the other damage type."
            }
        }
    }

    private fun validateStepE(form: InspectionFormState, errors: MutableMap<String, String>) {
        if (form.safetyCondition.isBlank()) {
            errors["safety_condition"] = "Select Safe or Unsafe for road safety condition."
        } else if (form.safetyCondition == "Unsafe") {
            if (form.safetyHazards.isEmpty()) errors["safety_hazards"] = "Select at least one safety hazard."
            if (form.safetyHazards.contains("Other") && form.otherSafetyHazard.trim().isEmpty()) {
                errors["other_safety_hazard"] = "Please specify the other safety hazard."
            }
            if (form.safetyRemarks.trim().isEmpty()) {
                errors["safety_remarks"] = "Safety remarks are required when the road is marked Unsafe."
            }
        }
    }

    private fun validateStepF(form: InspectionFormState, errors: MutableMap<String, String>) {
        val action = form.proposedMaintenanceAction
        if (action.isBlank()) {
            errors["proposed_maintenance_action"] = "Proposed Maintenance Action is required."
        } else {
            if (action == "Other (Specify)" && form.otherMaintenanceAction.trim().isEmpty()) {
                errors["other_maintenance_action"] = "Please specify the proposed maintenance action."
            }
            if (action != "No Maintenance Required") {
                if (form.proposedMaintenanceDeadline.isBlank()) {
                    errors["proposed_maintenance_deadline"] = "Proposed Maintenance Deadline is required."
                } else if (form.inspectionDate.isNotBlank() && form.proposedMaintenanceDeadline < form.inspectionDate) {
                    errors["proposed_maintenance_deadline"] =
                        "Proposed Maintenance Deadline cannot be earlier than the inspection date."
                }
            }
        }
    }

    private fun validateStepG(form: InspectionFormState, errors: MutableMap<String, String>) {
        if (form.recommendedPriority.isBlank()) errors["recommended_priority"] = "Recommended Priority is required."
        val just = form.priorityJustification.trim()
        if (just.isEmpty()) errors["priority_justification"] = "Priority Justification is required."
        else if (just.length < 5) errors["priority_justification"] = "Please provide a clear justification for the selected priority."
    }
}
