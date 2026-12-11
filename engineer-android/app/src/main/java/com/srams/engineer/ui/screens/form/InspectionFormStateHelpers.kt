package com.srams.engineer.ui.screens.form

import com.srams.engineer.data.mock.InspectionFormState

fun toggleItem(list: List<String>, item: String): List<String> =
    if (list.contains(item)) list.filterNot { it == item } else list + item

fun InspectionFormState.withDamagePresent(present: Boolean): InspectionFormState = copy(
    isDamagePresent = present,
    damageTypes = if (present) damageTypes else emptyList(),
    damageSeverity = if (present) damageSeverity else "",
    otherDamageType = if (present) otherDamageType else "",
    fieldErrors = fieldErrors - setOf("is_damage_present", "damage_types", "damage_severity", "other_damage_type")
)

fun InspectionFormState.withToggledDamageType(type: String): InspectionFormState {
    val updated = toggleItem(damageTypes, type)
    return copy(
        damageTypes = updated,
        otherDamageType = if (updated.contains("Other")) otherDamageType else "",
        fieldErrors = fieldErrors - setOf("damage_types", "other_damage_type")
    )
}

fun InspectionFormState.withSafetyCondition(cond: String): InspectionFormState = copy(
    safetyCondition = cond,
    safetyHazards = if (cond == "Unsafe") safetyHazards else emptyList(),
    otherSafetyHazard = if (cond == "Unsafe") otherSafetyHazard else "",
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
        fieldErrors = fieldErrors - setOf("safety_hazards", "other_safety_hazard")
    )
}

fun InspectionFormState.withMaintenanceAction(action: String): InspectionFormState = copy(
    proposedMaintenanceAction = action,
    otherMaintenanceAction = if (action == "Other (Specify)") otherMaintenanceAction else "",
    proposedMaintenanceDeadline = if (action == "No Maintenance Required") "" else proposedMaintenanceDeadline,
    fieldErrors = fieldErrors - setOf("proposed_maintenance_action", "other_maintenance_action", "proposed_maintenance_deadline")
)
