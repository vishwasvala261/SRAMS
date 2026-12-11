package com.srams.app.engineer.data.api

import com.srams.app.engineer.data.mock.InspectionFormState
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class InspectionDraftRequest(
    @SerialName("inspection_id") val inspectionId: String? = null,
    @SerialName("assignment_id") val assignmentId: String? = null,
    @SerialName("road_id") val roadId: String? = null,
    @SerialName("road_name") val roadName: String? = null,
    @SerialName("road_location") val roadLocation: String? = null,
    @SerialName("additional_location_details") val additionalLocationDetails: String? = null,
    @SerialName("is_damage_present") val isDamagePresent: Boolean? = null,
    @SerialName("damage_types") val damageTypes: List<String> = emptyList(),
    @SerialName("damage_severity") val damageSeverity: String? = null,
    @SerialName("other_damage_type") val otherDamageType: String? = null,
    @SerialName("damage_remarks") val damageRemarks: String? = null,
    @SerialName("safety_condition") val safetyCondition: String? = null,
    @SerialName("safety_hazards") val safetyHazards: List<String> = emptyList(),
    @SerialName("other_safety_hazard") val otherSafetyHazard: String? = null,
    @SerialName("safety_remarks") val safetyRemarks: String? = null,
    @SerialName("proposed_maintenance_action") val proposedMaintenanceAction: String? = null,
    @SerialName("other_maintenance_action") val otherMaintenanceAction: String? = null,
    @SerialName("proposed_maintenance_deadline") val proposedMaintenanceDeadline: String? = null,
    @SerialName("maintenance_remarks") val maintenanceRemarks: String? = null,
    @SerialName("recommended_priority") val recommendedPriority: String? = null,
    @SerialName("priority_justification") val priorityJustification: String? = null
)

@Serializable
data class InspectionPhotoDto(
    @SerialName("photo_id") val photoId: String = "",
    @SerialName("original_filename") val originalFilename: String = "",
    @SerialName("file_size_bytes") val fileSizeBytes: Long = 0L,
    @SerialName("display_order") val displayOrder: Int = 0
)

@Serializable
data class InspectionDetailRecordDto(
    @SerialName("inspection_id") val inspectionId: String = "",
    @SerialName("assignment_id") val assignmentId: String? = null,
    val status: String = "",
    @SerialName("inspection_date") val inspectionDate: String = "",
    @SerialName("inspection_time") val inspectionTime: String = "",
    @SerialName("engineer_id") val engineerId: String = "",
    @SerialName("engineer_name") val engineerName: String = "",
    @SerialName("department_name") val departmentName: String = "",
    @SerialName("road_id") val roadId: String = "",
    @SerialName("road_name") val roadName: String = "",
    @SerialName("road_location") val roadLocation: String = "",
    @SerialName("additional_location_details") val additionalLocationDetails: String = "",
    @SerialName("is_damage_present") val isDamagePresent: Boolean? = null,
    @SerialName("damage_types") val damageTypes: List<String> = emptyList(),
    @SerialName("damage_severity") val damageSeverity: String = "",
    @SerialName("other_damage_type") val otherDamageType: String = "",
    @SerialName("damage_remarks") val damageRemarks: String = "",
    @SerialName("safety_condition") val safetyCondition: String = "",
    @SerialName("safety_hazards") val safetyHazards: List<String> = emptyList(),
    @SerialName("other_safety_hazard") val otherSafetyHazard: String = "",
    @SerialName("safety_remarks") val safetyRemarks: String = "",
    @SerialName("proposed_maintenance_action") val proposedMaintenanceAction: String = "",
    @SerialName("other_maintenance_action") val otherMaintenanceAction: String = "",
    @SerialName("proposed_maintenance_deadline") val proposedMaintenanceDeadline: String = "",
    @SerialName("maintenance_remarks") val maintenanceRemarks: String = "",
    @SerialName("recommended_priority") val recommendedPriority: String = "",
    @SerialName("priority_justification") val priorityJustification: String = "",
    val photographs: List<InspectionPhotoDto> = emptyList(),
    @SerialName("photo_count") val photoCount: Int = 0
)

@Serializable
data class InspectionDetailApiResponse(
    val success: Boolean = false,
    val inspection: InspectionDetailRecordDto? = null
)

@Serializable
data class EngineerAssignmentDetailResponse(
    val success: Boolean = false,
    val assignment: EngineerAssignmentDto? = null
)

fun InspectionFormState.toDraftRequest(): InspectionDraftRequest = InspectionDraftRequest(
    inspectionId = inspectionId.trim().ifBlank { null },
    assignmentId = assignmentId?.trim()?.ifBlank { null },
    roadId = roadId.trim().ifBlank { null },
    roadName = roadName.trim().ifBlank { null },
    roadLocation = roadLocation.trim().ifBlank { null },
    additionalLocationDetails = additionalLocationDetails.trim().ifBlank { null },
    isDamagePresent = isDamagePresent,
    damageTypes = damageTypes,
    damageSeverity = damageSeverity.trim().ifBlank { null },
    otherDamageType = otherDamageType.trim().ifBlank { null },
    damageRemarks = damageRemarks.trim().ifBlank { null },
    safetyCondition = safetyCondition.trim().ifBlank { null },
    safetyHazards = safetyHazards,
    otherSafetyHazard = otherSafetyHazard.trim().ifBlank { null },
    safetyRemarks = safetyRemarks.trim().ifBlank { null },
    proposedMaintenanceAction = proposedMaintenanceAction.trim().ifBlank { null },
    otherMaintenanceAction = otherMaintenanceAction.trim().ifBlank { null },
    proposedMaintenanceDeadline = proposedMaintenanceDeadline.trim().ifBlank { null },
    maintenanceRemarks = maintenanceRemarks.trim().ifBlank { null },
    recommendedPriority = recommendedPriority.trim().ifBlank { null },
    priorityJustification = priorityJustification.trim().ifBlank { null }
)
