package com.srams.app.engineer.data.mock

data class InspectionDetailPhoto(
    val photoId: String,
    val originalFilename: String,
    val width: Int,
    val height: Int,
    val fileSizeLabel: String,
    val uploadedAt: String
)

data class InspectionDetailRecord(
    val inspectionId: String,
    val assignmentId: String?,
    val status: String,
    val inspectionDate: String,
    val inspectionTime: String,
    val submittedAt: String?,
    val engineerName: String,
    val engineerId: String,
    val departmentName: String,
    val departmentId: String,
    val roadId: String,
    val roadName: String?,
    val roadLocation: String,
    val additionalLocationDetails: String?,
    val photographs: List<InspectionDetailPhoto>,
    val isDamagePresent: Boolean,
    val damageTypes: List<String>,
    val otherDamageType: String?,
    val damageSeverity: String?,
    val damageRemarks: String?,
    val safetyCondition: String,
    val safetyHazards: List<String>,
    val otherSafetyHazard: String?,
    val safetyRemarks: String?,
    val proposedMaintenanceAction: String,
    val otherMaintenanceAction: String?,
    val proposedMaintenanceDeadline: String?,
    val maintenanceRemarks: String?,
    val recommendedPriority: String,
    val priorityJustification: String
)

object MockInspectionDetails {
    fun findById(inspectionId: String): InspectionDetailRecord? {
        val summary = MockEngineerData.inspections.find { it.inspectionId == inspectionId } ?: return null
        val profile = MockEngineerData.profile
        val photos = (1..summary.photoCount).map { idx ->
            InspectionDetailPhoto(
                photoId = "PH-$idx",
                originalFilename = "${summary.roadId}_photo_$idx.jpg",
                width = 1600,
                height = 1200,
                fileSizeLabel = "1.4 MB",
                uploadedAt = "${summary.inspectionDate} ${summary.inspectionTime} IST"
            )
        }
        return InspectionDetailRecord(
            inspectionId = summary.inspectionId,
            assignmentId = summary.assignmentId,
            status = summary.status,
            inspectionDate = summary.inspectionDate,
            inspectionTime = summary.inspectionTime,
            submittedAt = if (summary.status == "SUBMITTED") "${summary.inspectionDate} ${summary.inspectionTime} IST" else null,
            engineerName = profile.fullName,
            engineerId = profile.engineerId,
            departmentName = profile.departmentName,
            departmentId = profile.departmentId,
            roadId = summary.roadId,
            roadName = summary.roadName,
            roadLocation = summary.roadLocation,
            additionalLocationDetails = "Carriageway eastbound approach",
            photographs = photos,
            isDamagePresent = true,
            damageTypes = listOf("Potholes", "Cracks"),
            otherDamageType = null,
            damageSeverity = if (summary.recommendedPriority == "Immediate") "Severe" else "Moderate",
            damageRemarks = "Surface distress observed along wheel path.",
            safetyCondition = if (summary.recommendedPriority == "Immediate") "Unsafe" else "Safe",
            safetyHazards = if (summary.recommendedPriority == "Immediate") listOf("Dangerous Road Edges") else emptyList(),
            otherSafetyHazard = null,
            safetyRemarks = if (summary.recommendedPriority == "Immediate") "Warning cones recommended until repair." else null,
            proposedMaintenanceAction = "Pothole Patching",
            otherMaintenanceAction = null,
            proposedMaintenanceDeadline = "2026-12-20",
            maintenanceRemarks = "Cold-mix patching followed by seal coat.",
            recommendedPriority = summary.recommendedPriority ?: "Moderate",
            priorityJustification = "High commuter volume along municipal arterial road."
        )
    }
}
